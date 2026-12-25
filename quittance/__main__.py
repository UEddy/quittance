"""Agents audit public grants, and remember what a reviewer has already explained.

  quittance checks                                 what can be asked, and what can't
  quittance audit went_quiet --as auditor-1        raise leads, or say why not
  quittance write decisions/some-reason.json       write down why a lead is explained (nobody acts on it yet)
  quittance seal CASE MEMORY                       a reviewer's yes: every auditor can now use it
  quittance revoke CASE QUITTANCE --because "..."
  quittance rerun LEAD_FILE                        run a lead's own query again

DATABASE_URL points at Postgres. MEKO_TOKEN, MEKO_URL and MEKO_DATAPACK_ID point at Meko.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import psycopg

from . import agents, checks
from .reasons import Quittance
from .memory import Meko, NoSharedMemory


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
    clear = sub.add_parser("write")
    clear.add_argument("decision", type=Path)
    approve = sub.add_parser("seal")
    approve.add_argument("case")
    approve.add_argument("memory")
    withdraw = sub.add_parser("revoke")
    withdraw.add_argument("case")
    withdraw.add_argument("quittance")
    withdraw.add_argument("--because", required=True)
    rerun = sub.add_parser("rerun")
    rerun.add_argument("lead", type=Path)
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
            auditor = agents.Auditor(a.agent, db, NoSharedMemory() if a.alone else Meko())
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
    reviewer = agents.Reviewer("reviewer", Meko())
    if a.do == "write":
        record = json.loads(a.decision.read_text())
        quittance = Quittance(**{**record, "evidence": tuple(record["evidence"])})
        case = reviewer.memory.open_case(reviewer.name, f"Review: {quittance.subject or quittance.program or quittance.department}"[:120])
        memory_id = reviewer.memory.propose(case, reviewer.name, quittance.text(),
                                            {"kind": "quittance-record", "quittance_id": quittance.id})
        print(f"Written, not sealed. Quittance {quittance.id}\nquittance seal {case} {memory_id}")
    elif a.do == "seal":
        reviewer.memory.approve(a.case, reviewer.name, a.memory)
        print("Sealed. Every auditor on this datapack can use it.")
    else:
        reviewer.withdraw(a.case, a.quittance, a.because)
        print("Revoked.")


if __name__ == "__main__":
    main()
