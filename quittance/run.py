"""One audit by four agents, thinking with a language model that runs on this machine.

  python -m quittance.run dec-27

The first auditor raises leads. The investigator looks for an ordinary explanation of the largest ones, and the sealer
decides which of its reasons other agents may rely on. The second auditor starts again from the records, with those reasons.
Everything they do goes into Meko as it happens, and nothing is kept here. Stop it at any point and run the same line again:
it reads what is already decided under that name and carries on with the rest.

  python -m quittance.run dec-27-names --after dec-27

takes up only what an earlier run left open. It finds those leads in Meko, with every reason that was sealed then, and reads the ones the
investigator had no time for. With another shelf (QUITTANCE_COUNTRY=canada-budgets) it reads those the new sources could be about.
"""
import argparse
import datetime as dt
import os
import queue
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

from . import checks
from .agents import Auditor, Decision, Sealer
from .country import here
from .grew import could_be_longer
from .investigate import Investigator
from .memory import Meko
from .model import Model
from .names import LaterNames
from .people import is_person
from .reasons import read
from .trace import same_lead

LARGEST = 40
SECOND_LOOK = ("Of the leads the first run left open: every organization that stopped appearing and hadn't been looked for, and the largest "
               "lead of every program whose notes nobody had read. Leads about a grant to one named person were left out.")


def explainable(leads: list, db) -> list:
    """The leads an extension or a new name could explain, the largest first. A grant to one named person is nobody's to look into."""
    people = {i for i, *who in db.execute(
        "select row_id, recipient, recipient_type, owner_org from grants.rows where row_id = any(%s)",
        (sorted({i for lead in leads for i in lead.row_ids}),)) if is_person(*who)}
    return sorted((x for x in leads if not people & set(x.row_ids) and could_be_longer(x)), key=lambda x: -x.facts["current_value"])


def chosen(leads: list, db) -> list:
    """What the investigator reads. The rule is fixed, so nobody picks leads that happen to work."""
    leads, place = explainable(leads, db), here()
    raised = Counter((x.check, place.group(x.facts)) for x in leads if x.check == "grew_by_amendment")
    picked, seen = [], Counter()
    for lead in leads:
        program = (lead.check, place.group(lead.facts))
        first = not seen[program] and raised[program] >= place.busy
        seen[program] += 1
        seen[lead.check] += 1
        if seen[lead.check] <= LARGEST or first:
            picked.append(lead)
    return picked


def left_open(memory, run: str) -> tuple[set[str], set[str]]:
    """What an earlier run couldn't explain, and which leads its investigator read, going by what it kept in Meko."""
    second = [c for c in memory.cases(run) if c["agent_id"] == "auditor-2" and c["message_count"]]
    with ThreadPoolExecutor(12) as pool:
        last = list(pool.map(lambda c: memory.turns(c["id"], "auditor-2")[-1]["metadata"], second))
    return {t["lead"] for t in last if t["raised"]}, finished(memory, run, "investigator")


def second_look(leads: list, read_before: set[str], db, sources: list) -> list:
    """What is read of the leads an earlier run left open: with new sources, every lead one of them could be about. With the same ones,
    every name nobody looked for, and one lead of every program whose notes nobody read."""
    place, able = here(), explainable(leads, db)
    if place.suits:
        return [x for x in able if x.facts.get("program") and any(place.suits(s, x.facts) for s in sources)]
    seen = {place.group(x.facts) for x in able if x.check == "grew_by_amendment" and x.id in read_before}
    picked = [x for x in able if x.check != "grew_by_amendment" and x.id not in read_before]
    for lead in able:
        if lead.check == "grew_by_amendment" and lead.facts.get("program") and (group := place.group(lead.facts)) not in seen:
            seen.add(group)
            picked.append(lead)
    return picked


def finished(memory, run: str, agent: str) -> set[str]:
    return {c["metadata"].get("key") for c in memory.cases(run) if c["agent_id"] == agent and c["message_count"]}


def audit(leads: list, memory, agent: str, run: str, dsn: str, model=None, workers: int = 12) -> int:
    """One auditor's pass over the leads it hasn't decided yet. Says how many were already done."""
    done = finished(memory, run, agent)
    connections = queue.Queue()
    for _ in range(workers):
        connections.put(psycopg.connect(dsn, autocommit=True))

    def one(lead):
        db = connections.get()
        try:
            Auditor(agent, db, memory, run, model).decide(lead)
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


def investigate(leads: list, investigator, sealer, memory, run: str, say=lambda *_: None) -> int:
    """Each lead in turn. A reason that is sealed is in shared memory before the next lead is opened, so it can save work there."""
    raised_in = {c["metadata"]["key"]: c["id"] for c in memory.cases(run) if c["agent_id"] == "auditor-1"}
    done, judged = finished(memory, run, investigator.name), finished(memory, run, sealer.name)
    cases = {c["metadata"]["key"]: c["id"] for c in memory.cases(run) if c["agent_id"] == investigator.name}
    for n, lead in enumerate(leads, 1):
        if lead.id in done:
            turn = memory.turns(cases[lead.id], investigator.name)[-1]
            written, case = next(iter(read([turn["output"]])), None), cases[lead.id]
        else:
            written, case = investigator.investigate(lead, raised_in.get(lead.id, ""))
        sealed = None
        if written and written.id not in judged:
            sealed = sealer.judge(lead, written, case)
            judged.add(written.id)
        say(n, lead, written, sealed)
    return len(done & {lead.id for lead in leads})


def recall(memory, run: str, quittance_id: str, because: str, db, model=None) -> list[tuple[str, Decision]]:
    """Withdraw a reason, then use the traces to find every decision that rested on it and make only those again."""
    sealer = Sealer("sealer", memory, run)
    case = memory.open_case(sealer.name, f"Withdraw quittance {quittance_id}", run, {"key": f"withdraw-{quittance_id}"})
    sealer.withdraw(case, quittance_id, because)
    redone = []
    for c in memory.cases(run):
        if not c["agent_id"].startswith("auditor"):
            continue
        last = memory.turns(c["id"], c["agent_id"])[-1]["metadata"]
        if last["quittance"] == quittance_id:
            kept = next(s["file"] for s in last["steps"] if s["kind"] == "keep")
            lead = same_lead(memory.file(c["id"], c["agent_id"], kept))
            redone.append((c["agent_id"], Auditor(c["agent_id"], db, memory, run, model).decide(lead, again=quittance_id)))
    return redone


def note(memory, run: str, what: str, **kept):
    """The run's own diary: when each part started and how much of it was already done."""
    case = memory.open_case("runner", f"Run {run}", run, {"key": "diary"})
    now = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    memory.record(case, "runner", f"What happened at {now}?", what, "", [], {"kind": f"note {now}", **kept})


def main():
    p = argparse.ArgumentParser(prog="quittance.run", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run", help="a name for this run")
    p.add_argument("--notes", type=Path, default=Path("data/notes"), help="where python -m quittance.library put the notes")
    p.add_argument("--without-model", action="store_true", help="show what is left when nothing thinks")
    p.add_argument("--keep-answers", type=Path, help="write every answer of the model to this file, to repeat the run without it")
    p.add_argument("--after", metavar="RUN", help="take up what this earlier run, in the same datapack, left open")
    p.add_argument("--read", type=int, help="stop the investigator after this many leads")
    a = p.parse_args()
    dsn, meko, place = os.environ["DATABASE_URL"], Meko(), here()
    if not meko.datapack:
        sys.exit("Set MEKO_DATAPACK_ID, so this run is kept in a datapack of its own.")
    model = None if a.without_model else Model(keep=a.keep_answers)
    with psycopg.connect(dsn, autocommit=True) as db:
        leads = [lead for name in place.checks for lead in checks.run(db, name)]
        how, sources = place.how_chosen, None if a.without_model else place.sources.fetch(a.notes)
        if a.after:
            still_open, read_before = left_open(meko, a.after)
            leads = [x for x in leads if x.id in still_open]
            read_these = second_look(leads, read_before, db, sources)[:a.read]
            how = how if place.suits else SECOND_LOOK
        else:
            read_these = chosen(leads, db)[:a.read]
        print(f"{len(leads)} leads, {len(read_these)} to investigate", flush=True)
        done = sum(bool(c["message_count"]) for c in meko.cases(a.run) if c["agent_id"] != "runner")
        note(meko, a.run, "Carried on after a stop" if done else "Started", leads=len(leads), cases_done=done,
             how_chosen=how.format(largest=LARGEST), **({"after": a.after} if a.after else {}), model=model and model.about())

        def finish(agent, before):
            note(meko, a.run, f"{agent} finished")
            print(f"{agent}: finished{f', {before} of them done before this start' if before else ''}", flush=True)

        finish("auditor-1", audit(leads, meko, "auditor-1", a.run, dsn))
        if model:
            shelf = Meko(datapack=os.environ["MEKO_LIBRARY_ID"])
            notes = {place.sources.key(n): n for n in sources}
            quiet = next((x for x in leads if x.check == "went_quiet"), None)
            later = quiet and LaterNames(db, quiet.facts["cutoff"])
            investigator = Investigator("investigator", db, meko, a.run, model, shelf, notes, later)
            sealer = Sealer("sealer", meko, a.run, model, shelf)

            def say(n, lead, written, sealed):
                print(f"{n:3} {lead.facts['recipient'][:50]:50} "
                      f"{'sealed' if sealed else 'refused' if sealed is False else 'written before' if written else '-'}", flush=True)
            finish("investigator", investigate(read_these, investigator, sealer, meko, a.run, say))
        # The model answers one question at a time, so more workers would only wait for it.
        finish("auditor-2", audit(leads, meko, "auditor-2", a.run, dsn, model, 1 if model else 12))


if __name__ == "__main__":
    sys.exit(main())
