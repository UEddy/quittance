"""One audit by three agents. The first auditor raises leads, a reviewer explains some, the second auditor starts again.

  python -m quittance.run dec-25 review/2026-12-25.json

Everything the agents do goes into Meko as it happens, and nothing is kept here. Stop it at any point and run the same
line again: it reads what is already decided under that name and carries on with the rest.
"""
import argparse
import datetime as dt
import json
import os
import queue
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

from . import checks
from .agents import Auditor, Decision, Reviewer
from .memory import Meko
from .reasons import Quittance, fits
from .trace import same_lead

CHECKS = ("grew_by_amendment", "went_quiet")


def named(record: dict, on: str) -> Quittance:
    """A written reason, numbered by what it says so that writing it twice makes one."""
    record = {**record, "decided_on": on, "evidence": tuple(record["evidence"])}
    return Quittance(**{**record, "id": checks.digest(record)[:12]})


def audit(leads: list, memory, agent: str, run: str, dsn: str, workers: int = 12) -> int:
    """One auditor's pass over the leads it hasn't decided yet. Says how many were already done."""
    done = {c["metadata"].get("key") for c in memory.cases(run) if c["agent_id"] == agent and c["message_count"]}
    connections = queue.Queue()
    for _ in range(workers):
        connections.put(psycopg.connect(dsn, autocommit=True))

    def one(lead):
        db = connections.get()
        try:
            Auditor(agent, db, memory, run).decide(lead)
        finally:
            connections.put(db)
    try:
        with ThreadPoolExecutor(workers) as pool:
            for _ in pool.map(one, [lead for lead in leads if lead.id not in done]):
                pass
    finally:
        while not connections.empty():
            connections.get().close()
    return len(done & {lead.id for lead in leads})


def review(leads: list, written: list[Quittance], read: list[str], memory, run: str, db) -> int:
    """Hand the reviewer each lead it read, in the case where the first auditor raised it."""
    cases = memory.cases(run)
    raised_in = {c["metadata"]["key"]: c["id"] for c in cases if c["agent_id"] == "auditor-1"}
    done = {c["metadata"]["key"] for c in cases if c["agent_id"] == "reviewer" and c["message_count"]}
    todo = {lead.subject: Decision(lead, True, "", None, raised_in[lead.id]) for lead in leads if lead.subject in read}
    reviewer, covered, wrote_on = Reviewer("reviewer", memory, run), {}, set()
    for quittance in written:
        fitting = [d for d in todo.values() if fits(quittance, d.lead, db)[0]]
        # A reason about a program can be written while reading a lead in it that the reason turns out not to fit.
        first = max(fitting or [d for d in todo.values() if quittance.program == d.lead.facts.get("program")],
                    key=lambda d: d.lead.facts["current_value"])
        covered |= {d.lead.subject: quittance.id for d in fitting}
        if fitting:
            wrote_on.add(first.lead.subject)
        if quittance.id not in done:
            reviewer.review(first, quittance)
    for subject, decision in todo.items():
        if subject not in wrote_on and decision.lead.id not in done:
            reviewer.review(decision, None, covered.get(subject))
    return len(done)


def recall(memory, run: str, quittance_id: str, because: str, db) -> list[tuple[str, Decision]]:
    """Withdraw a reason, then use the traces to find every decision that rested on it and make only those again."""
    reviewer = Reviewer("reviewer", memory, run)
    case = memory.open_case(reviewer.name, f"Withdraw quittance {quittance_id}", run, {"key": f"withdraw-{quittance_id}"})
    reviewer.withdraw(case, quittance_id, because)
    redone = []
    for c in memory.cases(run):
        if not c["agent_id"].startswith("auditor"):
            continue
        last = memory.turns(c["id"], c["agent_id"])[-1]["metadata"]
        if last["quittance"] == quittance_id:
            kept = next(s["file"] for s in last["steps"] if s["kind"] == "keep")
            lead = same_lead(memory.file(c["id"], c["agent_id"], kept))
            redone.append((c["agent_id"], Auditor(c["agent_id"], db, memory, run).decide(lead, again=quittance_id)))
    return redone


def note(memory, run: str, what: str, **kept):
    """The run's own diary: when each part started and how much of it was already done."""
    case = memory.open_case("runner", f"Run {run}", run, {"key": "diary"})
    now = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    memory.record(case, "runner", f"What happened at {now}?", what, "", [], {"kind": f"note {now}", **kept})


def main():
    p = argparse.ArgumentParser(prog="quittance.run", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run", help="a name for this run")
    p.add_argument("review", type=Path)
    a = p.parse_args()
    dsn, given, meko = os.environ["DATABASE_URL"], json.loads(a.review.read_text()), Meko()
    if not meko.datapack:
        sys.exit("Set MEKO_DATAPACK_ID, so this run is kept in a datapack of its own.")
    with psycopg.connect(dsn, autocommit=True) as db:
        leads = [lead for name in CHECKS for lead in checks.run(db, name)]
        print(f"{len(leads)} leads", flush=True)
        done = sum(bool(c["message_count"]) for c in meko.cases(a.run) if c["agent_id"] != "runner")
        note(meko, a.run, "Carried on after a stop" if done else "Started", leads=len(leads), cases_done=done)
        for agent in ("auditor-1", "reviewer", "auditor-2"):
            if agent == "reviewer":
                before = review(leads, [named(q, given["written_on"]) for q in given["quittances"]], given["reviewed"], meko, a.run, db)
            else:
                before = audit(leads, meko, agent, a.run, dsn)
            note(meko, a.run, f"{agent} finished")
            print(f"{agent}: finished{f', {before} of them done before this start' if before else ''}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
