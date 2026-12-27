"""Run one audit twice, with nothing shared and with what a reviewer sealed, and count what changes.

  python -m quittance.compare review/2026-12-25.json out/compare.json
"""
import argparse
import json
import os
import queue
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

from . import checks
from .agents import Auditor, Reviewer
from .memory import Meko, NoSharedMemory
from .people import is_person, withhold
from .reasons import Quittance

CHECKS = ("grew_by_amendment", "went_quiet")


def seal_all(reviewer: Reviewer, records: list[dict]) -> dict:
    """Write each reviewed reason and seal it. Returns where each one is kept."""
    kept = {}
    for record in records:
        q = Quittance(**{**record, "evidence": tuple(record["evidence"])})
        case = reviewer.memory.open_case(reviewer.name, f"Review: {q.subject or q.program or q.department}"[:120])
        reviewer.memory.approve(case, reviewer.name, reviewer.memory.propose(
            case, reviewer.name, q.text(), {"kind": "quittance-record", "quittance_id": q.id}))
        kept[q.id] = {**record, "id": q.id, "case": case, "decided_on": q.decided_on}
    return kept


def audit(leads: list, memory, agent: str, dsn: str, workers: int = 12) -> list:
    """One auditor's pass over every lead, on a few connections at once."""
    connections = queue.Queue()
    for _ in range(workers):
        connections.put(psycopg.connect(dsn, autocommit=True))

    def one(lead):
        db = connections.get()
        try:
            return Auditor(agent, db, memory).decide(lead)
        finally:
            connections.put(db)
    try:
        with ThreadPoolExecutor(workers) as pool:
            return list(pool.map(one, leads))
    finally:
        while not connections.empty():
            connections.get().close()


def main():
    p = argparse.ArgumentParser(prog="quittance.compare", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("review", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    dsn, review = os.environ["DATABASE_URL"], json.loads(a.review.read_text())
    with psycopg.connect(dsn, autocommit=True) as db:
        leads = [lead for name in CHECKS for lead in checks.run(db, name)]
    meko = Meko()
    kept = seal_all(Reviewer("reviewer", meko), review["quittances"])
    alone = audit(leads, NoSharedMemory(), "auditor-2", dsn)
    shared = audit(leads, meko, "auditor-2", dsn)

    reviewed = set(review["reviewed"])
    rows = [{"lead": on.lead.id, "check": on.lead.check, "subject": on.lead.subject, "facts": on.lead.facts,
             "row_ids": on.lead.row_ids, "reviewed": on.lead.subject in reviewed, "raised_alone": off.raised,
             "raised_shared": on.raised, "why": on.why, "quittance": on.quittance, "case": on.case}
            for off, on in zip(alone, shared)]
    with psycopg.connect(dsn, autocommit=True) as db:
        people = {i for i, *who in db.execute(
            "select row_id, recipient, recipient_type, owner_org from grants.rows where row_id = any(%s)",
            (sorted({i for r in rows for i in r["row_ids"]}),)) if is_person(*who)}
    rows = [withhold(r) if people & set(r["row_ids"]) else r for r in rows]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"quittances": kept, "leads": rows}, indent=1, ensure_ascii=False))
    for name in CHECKS:
        for seen in (True, False):
            some = [r for r in rows if r["check"] == name and r["reviewed"] == seen]
            print(f"{name:20}{'reviewed' if seen else 'never reviewed':16}{len(some):5} leads"
                  f"{sum(r['raised_alone'] for r in some):6} raised alone{sum(r['raised_shared'] for r in some):6} raised with memory")


if __name__ == "__main__":
    main()
