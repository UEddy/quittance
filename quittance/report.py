"""Read a finished run back out of Meko and write down what happened.

  python -m quittance.report dec-25 results/2026-12-25.json

Only Meko is asked what was decided. Postgres is used afterwards, to replay each decision and to see whether the records
behind it still say the same.
"""
import argparse
import json
import os
import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

import psycopg

from .memory import Meko
from .people import is_person, withhold
from .reasons import fits
from .trace import quittances_in, records_unchanged, replay, same_lead


def collect(memory, run: str) -> list[dict]:
    """Every case of the run with its one turn, and the lead each auditor kept."""
    def one(case):
        turn = memory.turns(case["id"], case["agent_id"])[-1]
        steps = turn["metadata"].get("steps", [])
        kept = next((s["file"] for s in steps if s["kind"] == "keep"), None)
        return {"case": case["id"], "agent": case["agent_id"], "turn": turn,
                "packet": memory.file(case["id"], case["agent_id"], kept) if kept else None}
    with ThreadPoolExecutor(12) as pool:
        return list(pool.map(one, [c for c in memory.cases(run) if c["agent_id"] != "runner"]))


def diary(memory, run: str) -> list[dict]:
    return [{"at": t["created_at"], "what": t["output"], **{k: v for k, v in t["metadata"].items() if k != "kind"}}
            for c in memory.cases(run) if c["agent_id"] == "runner" for t in memory.turns(c["id"], "runner")]


def trace_of(case: dict) -> dict:
    turn = case["turn"]
    return {"case": case["case"], "agent": case["agent"], "at": turn["created_at"], "asked": turn["input"],
            "answered": turn["output"], "why": turn["reasoning"], **{
                k: v for k, v in turn["metadata"].items() if k in ("handed_over_in", "covered_by", "lead", "quittance", "memory", "steps")}}


def figures(first: list, second: list, reviews: list, quittances: dict, db) -> dict:
    """What the traces say about the run as a whole."""
    used = [c for c in second if c["turn"]["metadata"]["quittance"]]
    places = Counter()
    for c in used:
        meta = c["turn"]["metadata"]
        found = next(s["found"] for s in meta["steps"] if s["kind"] == "search")
        places[1 + [f["quittance"] for f in found].index(meta["quittance"])] += 1
    missed = [c["packet"]["lead"] for c in second if not c["turn"]["metadata"]["quittance"]
              and any(fits(q, same_lead(c["packet"]), db)[0] for q in quittances.values())]
    steps = Counter()
    for c in first + second + reviews:
        steps.update(s["tool"] for s in c["turn"]["metadata"]["steps"])
    took = [sum(s["ms"] for s in c["turn"]["metadata"]["steps"] if s["kind"] != "query") for c in second]
    tests = [s for c in second for s in c["turn"]["metadata"]["steps"] if s["kind"] == "test"]
    return {"turns": len(first) + len(second) + len(reviews), "steps": dict(steps),
            "place_of_used_reason": dict(sorted(places.items())), "fitting_reasons_the_search_missed": missed,
            "tests": len(tests), "tests_held": sum(s["held"] for s in tests),
            "ms_per_decision": {"median": round(statistics.median(took)), "longest": round(max(took))},
            "began": min(c["turn"]["created_at"] for c in first), "ended": max(c["turn"]["created_at"] for c in second)}


def report(memory, run: str, db) -> dict:
    cases = [c for c in collect(memory, run) if c["turn"]["metadata"]["kind"] != "withdrawal"]
    by = {agent: [c for c in cases if c["agent"] == agent] for agent in ("auditor-1", "reviewer", "auditor-2")}
    quittances = quittances_in(c["turn"]["output"] for c in by["reviewer"])
    alone = {c["packet"]["lead"]: c for c in by["auditor-1"]}
    read = {c["turn"]["metadata"]["lead"] for c in by["reviewer"]}
    looked = {}
    for c in sorted(by["reviewer"], key=lambda c: c["turn"]["created_at"]):
        looked.setdefault(c["turn"]["metadata"]["lead"], []).append(c)
    wrote = {c["turn"]["metadata"]["quittance"]: c for c in by["reviewer"] if c["turn"]["metadata"]["quittance"]}
    unchanged = records_unchanged([c["packet"] for c in by["auditor-2"]], db)
    leads, replays = [], []
    for c in by["auditor-2"]:
        packet, meta = c["packet"], c["turn"]["metadata"]
        ok, said = replay(c["turn"], packet, quittances, db)
        replays.append((packet["lead"], ok, said))
        leads.append({"lead": packet["lead"], "check": packet["check"], "subject": packet["subject"], "facts": packet["facts"],
                      "row_ids": packet["row_ids"], "reviewed": packet["lead"] in read,
                      "raised_alone": alone[packet["lead"]]["turn"]["metadata"]["raised"], "raised_shared": meta["raised"],
                      "why": c["turn"]["reasoning"], "quittance": meta["quittance"],
                      "traces": [trace_of(x) for x in (alone[packet["lead"]], *looked.get(packet["lead"], ()), c)]})
    order = {name: i for i, name in enumerate(("grew_by_amendment", "went_quiet"))}
    leads.sort(key=lambda r: (order[r["check"]], -r["facts"]["current_value"], r["lead"]))
    people = {i for i, *who in db.execute(
        "select row_id, recipient, recipient_type, owner_org from grants.rows where row_id = any(%s)",
        (sorted({i for r in leads for i in r["row_ids"]}),)) if is_person(*who)}
    return {"run": run, "diary": diary(memory, run), "figures": {**figures(by["auditor-1"], by["auditor-2"], by["reviewer"], quittances, db),
                                    "replayed": len(replays), "replayed_the_same": sum(ok for _, ok, _ in replays),
                                    "replayed_differently": [(lead, said) for lead, ok, said in replays if not ok],
                                    "records_unchanged": sum(unchanged.values())},
            "quittances": {i: {**{k: v for k, v in asdict(q).items() if v is not None}, "trace": trace_of(wrote[i])}
                           for i, q in quittances.items()},
            "read_and_left_open": sum(not (c["turn"]["metadata"]["quittance"] or c["turn"]["metadata"]["covered_by"])
                                       for c in by["reviewer"]),
            "leads": [withhold(r) if people & set(r["row_ids"]) else r for r in leads]}


def save(data: dict, out: Path):
    """The results in one file a person can open, and every trace on a line of its own in a second one."""
    traces = {t["case"]: t for r in data["leads"] for t in r["traces"]} | {
        q["trace"]["case"]: q["trace"] for q in data["quittances"].values()}
    short = {**data, "leads": [{**r, "traces": [t["case"] for t in r["traces"]]} for r in data["leads"]],
             "quittances": {i: {**q, "trace": q["trace"]["case"]} for i, q in data["quittances"].items()}}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(short, indent=1, ensure_ascii=False))
    out.with_suffix(".traces.jsonl").write_text(
        "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in traces.values()))


def load(path: Path) -> dict:
    data = json.loads(path.read_text())
    lines = path.with_suffix(".traces.jsonl").read_text().splitlines()
    traces = {t["case"]: t for t in map(json.loads, lines)}
    for r in data["leads"]:
        r["traces"] = [traces[c] for c in r["traces"]]
    for q in data["quittances"].values():
        q["trace"] = traces[q["trace"]]
    drill = path.with_suffix(".drill.json")
    return data | ({"drill": json.loads(drill.read_text())} if drill.exists() else {})


def main():
    p = argparse.ArgumentParser(prog="quittance.report", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run")
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        data = report(Meko(), a.run, db)
    save(data, a.out)
    for name in ("grew_by_amendment", "went_quiet"):
        for seen in (True, False):
            some = [r for r in data["leads"] if r["check"] == name and r["reviewed"] == seen]
            print(f"{name:20}{'reviewed' if seen else 'never reviewed':16}{len(some):5} leads"
                  f"{sum(r['raised_alone'] for r in some):6} raised alone{sum(r['raised_shared'] for r in some):6} raised with memory")
    print(json.dumps(data["figures"], indent=1))


if __name__ == "__main__":
    main()
