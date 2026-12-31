"""Agents audit public grants, and remember what has already been explained.

  quittance checks                                 what can be asked, and what can't
  quittance audit went_quiet --as auditor-1        raise leads, or say why not
  quittance rerun LEAD_FILE                        run a lead's own query again

After a whole run (python -m quittance.run NAME):

  quittance explain RESULTS LEAD                   tell how one lead was decided, from its traces
  quittance cost RESULTS                           what a lead costs to work out, and what it costs with a sealed reason
  quittance replay RUN LEAD                        follow its recorded steps again and see whether they give the same answer
  quittance recall RUN QUITTANCE --because "..."   withdraw a reason, and redo only the decisions that rested on it

DATABASE_URL points at Postgres. MEKO_TOKEN, MEKO_URL and MEKO_DATAPACK_ID point at Meko. The model is used when
QUITTANCE_MODEL or QUITTANCE_ANSWERS is set.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import psycopg

from . import agents, checks, cost
from .memory import Meko, NoSharedMemory
from .model import Model
from .report import load
from .run import recall
from .telling import AGENT, steps_of
from .trace import quittances_in, replay


def before_and_after(meko: Meko, agent: str, decision) -> dict:
    """One decision as it stood on the withdrawn reason, and as it was made again without it."""
    return {"recipient": decision.lead.facts["recipient"], "agent": agent, "case": decision.case, **{
        when: {"at": t["created_at"], "answer": t["output"], "why": t["reasoning"], "steps": t["metadata"]["steps"]}
        for when, t in zip(("before", "after"), meko.turns(decision.case, agent)[-2:])}}


def thinker() -> Model | None:
    return Model() if os.environ.get("QUITTANCE_MODEL") or os.environ.get("QUITTANCE_ANSWERS") else None


def show(decision: agents.Decision):
    lead, f = decision.lead, decision.lead.facts
    print(f"{'RAISED    ' if decision.raised else 'NOT RAISED'}  {f['recipient']}  ${f['current_value']:,.0f}")
    print(f"            {decision.why}")
    print(f"            lead {lead.id} · case {decision.case} · {lead.subject}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="quittance", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    sub.add_parser("checks")
    look = sub.add_parser("audit")
    look.add_argument("check")
    look.add_argument("--as", dest="agent", required=True)
    look.add_argument("--alone", action="store_true", help="share nothing: no memory is read or written")
    look.add_argument("--top", type=int, default=10)
    look.add_argument("--recipient", default="", help="only recipients whose name contains this")
    look.add_argument("--save", type=Path, help="folder for each lead's packet")
    rerun = sub.add_parser("rerun")
    rerun.add_argument("lead", type=Path)
    explain = sub.add_parser("explain")
    explain.add_argument("results", type=Path)
    explain.add_argument("lead")
    sub.add_parser("cost").add_argument("results", type=Path)
    again = sub.add_parser("replay")
    again.add_argument("run")
    again.add_argument("lead")
    undo = sub.add_parser("recall")
    undo.add_argument("run")
    undo.add_argument("quittance")
    undo.add_argument("--because", required=True)
    undo.add_argument("--save", type=Path, help="write down which decisions were made again")
    a = p.parse_args(argv)

    if a.do == "checks":
        for c in checks.CHECKS.values():
            print(f"{c.name:24}{c.question}")
        for name, why in checks.REFUSED.items():
            print(f"{name:24}Can't be answered. {why}")
        return
    if a.do in ("audit", "rerun"):
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            if a.do == "rerun":
                same = checks.replay(db, json.loads(a.lead.read_text()))
                print("The query gives the same lead." if same else "The records behind this lead have changed.")
                sys.exit(0 if same else 1)
            auditor = agents.Auditor(a.agent, db, NoSharedMemory() if a.alone else Meko(), model=thinker())
            try:
                leads = checks.run(db, a.check)
            except checks.Refused as refused:
                sys.exit(f"Can't be answered from these records. {refused}")
            found = len(leads)
            leads = [x for x in leads if a.recipient.lower() in x.facts["recipient"].lower()]
            print(f"{found} leads from {a.check}; looking at {min(a.top, len(leads))}\n")
            for lead in leads[:a.top]:
                show(auditor.decide(lead))
                if a.save:
                    a.save.mkdir(parents=True, exist_ok=True)
                    (a.save / f"{lead.id}.json").write_text(json.dumps(lead.packet(), indent=1))
        return
    if a.do == "cost":
        print(cost.table(load(a.results)))
        return
    if a.do == "explain":
        data = load(a.results)
        lead = next((r for r in data["leads"] if r["lead"] == a.lead), None) or sys.exit("No such lead in these results.")
        q = data["quittances"].get(lead["quittance"])
        first, *read, last = lead["traces"]
        chain = [first, *(read if read or not q else [q["trace"]]), *([q["seal"]] if q else []), last]
        for trace in chain:
            print(f"\n{AGENT[trace['agent']]}, {trace['at'][:19]} UTC, case {trace['case']}")
            for number, said in enumerate(steps_of(trace), 1):
                print(f"  {number}. {said}")
        return
    if a.do in ("replay", "recall"):
        meko = Meko()
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
            if a.do == "recall":
                redone = recall(meko, a.run, a.quittance, a.because, db, thinker())
                print(f"{len(redone)} decisions rested on it and were made again.\n")
                for _, decision in redone:
                    show(decision)
                if a.save:
                    a.save.write_text(json.dumps({"quittance": a.quittance, "because": a.because, "rested_on_it": len(redone),
                                                  "raised_again": sum(d.raised for _, d in redone),
                                                  "leads": [d.lead.id for _, d in redone],
                                                  "made_again": [before_and_after(meko, *x) for x in redone]}, indent=1, ensure_ascii=False))
                return
            cases = meko.cases(a.run)
            known = quittances_in(meko.turns(c["id"], c["agent_id"])[-1]["output"] for c in cases if c["agent_id"] == "investigator" and c["message_count"])
            for case in (c for c in cases if c["agent_id"].startswith("auditor") and c["metadata"]["key"] == a.lead):
                turn = meko.turns(case["id"], case["agent_id"])[-1]
                kept = next(s["file"] for s in turn["metadata"]["steps"] if s["kind"] == "keep")
                same, why = replay(turn, meko.file(case["id"], case["agent_id"], kept), known, db)
                print(f"{case['agent_id']}: {turn['output']}\n    {why}")
        return


if __name__ == "__main__":
    main()
