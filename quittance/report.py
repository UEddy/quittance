"""Read a finished run back out of Meko and write down what happened.

  python -m quittance.report dec-27 results/2026-12-27.json

What was decided, and why, comes from Meko and nowhere else. Postgres is used afterwards, to replay each decision, to see
whether the records behind it still say the same, and to find people whose names shouldn't be repeated.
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
from .people import compared_with, is_person, withhold, without_people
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
                k: v for k, v in turn["metadata"].items() if k in ("handed_over_in", "covered_by", "lead", "quittance", "memory", "steps", "written_in", "sealed")}}


def thinking(cases: list) -> dict:
    """What it cost to think: how many questions, how many words of input and output, and how long."""
    asked = [s for c in cases for s in c["turn"]["metadata"]["steps"] if s["kind"] == "think" and "read" in s]  # one with no usable answer has no cost
    return {"questions": len(asked), "tokens_read": sum(s["read"] for s in asked), "tokens_written": sum(s["wrote"] for s in asked),
            "minutes": round(sum(s["model_ms"] for s in asked) / 60000, 1)}


def figures(by: dict, quittances: dict, db) -> dict:
    """What the traces say about the run as a whole."""
    first, second = by["auditor-1"], by["auditor-2"]
    used = [c for c in second if c["turn"]["metadata"]["quittance"]]
    places = Counter()
    for c in used:
        meta = c["turn"]["metadata"]
        found = next(s["found"] for s in meta["steps"] if s["kind"] == "search")
        places[1 + [f["quittance"] for f in found].index(meta["quittance"])] += 1
    missed = [c["packet"]["lead"] for c in second if not c["turn"]["metadata"]["quittance"]
              and any(fits(q, same_lead(c["packet"]), db)[0] for q in quittances.values()
                      if not any(s["kind"] == "test" and s["quittance"] == q.id for s in c["turn"]["metadata"]["steps"]))]
    steps, everyone = Counter(), [c for cases in by.values() for c in cases]
    for c in everyone:
        steps.update(s["tool"] for s in c["turn"]["metadata"]["steps"])
    tests = [s for c in second for s in c["turn"]["metadata"]["steps"] if s["kind"] == "test"]
    close = [s for s in tests if s["held"] or not s["found"].startswith("It ")]
    judged = [s for c in second for s in c["turn"]["metadata"]["steps"] if s["kind"] == "think"]
    alone = [c for c in by["investigator"] if not c["turn"]["metadata"].get("covered_by")]
    each = thinking(alone)
    return {"turns": len(everyone), "steps": dict(steps), "place_of_used_reason": dict(sorted(places.items())),
            "fitting_reasons_the_search_missed": missed, "tests": len(tests), "tests_held": sum(s["held"] for s in tests),
            "tests_on_the_records": len(close),
            "thinking": {agent: thinking(cases) for agent, cases in by.items() if agent != "auditor-1"},
            "per_investigation": {"tokens": round((each["tokens_read"] + each["tokens_written"]) / max(len(alone), 1)),
                                  "seconds": round(each["minutes"] * 60 / max(len(alone), 1))},
            "per_reuse": {"tokens": round(sum(s["read"] + s["wrote"] for s in judged) / max(len(used), 1)),
                          "seconds": round(sum(s["model_ms"] for s in judged) / 1000 / max(len(used), 1), 1)},
            "passed_the_records_and_judged_wrong": sum(not s["said"]["explains_this_lead"] for s in judged),
            "quotes_checked": sum(s["kind"] == "check" for c in by["investigator"] for s in c["turn"]["metadata"]["steps"]),
            "quotes_not_in_the_source": sum(s["kind"] == "check" and not s["held"] for c in by["investigator"]
                                            for s in c["turn"]["metadata"]["steps"]),
            "began": min(c["turn"]["created_at"] for c in first), "ended": max(c["turn"]["created_at"] for c in second)}


AGENTS = ("auditor-1", "investigator", "sealer", "auditor-2")


def report(memory, run: str, db) -> dict:
    cases = [c for c in collect(memory, run) if c["turn"]["metadata"]["kind"] != "withdrawal"]
    by = {agent: sorted((c for c in cases if c["agent"] == agent), key=lambda c: c["turn"]["created_at"]) for agent in AGENTS}
    written = quittances_in(c["turn"]["output"] for c in by["investigator"])
    wrote, judged = {}, {c["turn"]["metadata"]["quittance"]: c for c in by["sealer"]}
    for c in by["investigator"]:
        if c["turn"]["metadata"]["quittance"]:
            wrote.setdefault(c["turn"]["metadata"]["quittance"], c)
    quittances = {i: q.sealed("sealer") for i, q in written.items() if i in judged and judged[i]["turn"]["metadata"]["sealed"]}
    alone = {c["packet"]["lead"]: c for c in by["auditor-1"]}
    looked = {c["turn"]["metadata"]["lead"]: c for c in by["investigator"]}
    unchanged = records_unchanged([c["packet"] for c in by["auditor-2"]], db)
    leads, replays = [], []
    for c in by["auditor-2"]:
        packet, meta = c["packet"], c["turn"]["metadata"]
        ok, said = replay(c["turn"], packet, quittances, db)
        replays.append((packet["lead"], ok, said))
        read = [looked[packet["lead"]]] if packet["lead"] in looked else []
        leads.append({"lead": packet["lead"], "check": packet["check"], "subject": packet["subject"], "facts": packet["facts"],
                      "row_ids": packet["row_ids"], "investigated": bool(read),
                      "raised_alone": alone[packet["lead"]]["turn"]["metadata"]["raised"], "raised_shared": meta["raised"],
                      "why": c["turn"]["reasoning"], "quittance": meta["quittance"],
                      "traces": [trace_of(x) for x in (alone[packet["lead"]], *read, c)]})
    order = {name: i for i, name in enumerate(("grew_by_amendment", "went_quiet"))}
    leads.sort(key=lambda r: (order[r["check"]], -r["facts"]["current_value"], r["lead"]))
    people = {i for i, *who in db.execute(
        "select row_id, recipient, recipient_type, owner_org from grants.rows where row_id = any(%s)",
        (sorted({i for r in leads for i in r["row_ids"]}),)) if is_person(*who)}

    def told(i, q):
        return {**{k: v for k, v in asdict(q).items() if v is not None}, "trace": trace_of(wrote[i]), "seal": trace_of(judged[i])}
    met = set().union(*(compared_with(c["turn"]["metadata"]["steps"]) for c in by["investigator"]))
    return without_people({"run": run, "diary": diary(memory, run), "figures": {**figures(by, quittances, db),
                                    "replayed": len(replays), "replayed_the_same": sum(ok for _, ok, _ in replays),
                                    "replayed_differently": [(lead, said) for lead, ok, said in replays if not ok],
                                    "records_unchanged": sum(unchanged.values())},
            "quittances": {i: told(i, q) for i, q in quittances.items()},
            "refused": {i: told(i, q) for i, q in written.items() if i in judged and i not in quittances},
            "leads": [withhold(r) if people & set(r["row_ids"]) else r for r in leads]}, met, db)


def save(data: dict, out: Path):
    """The results in one file a person can open, and every trace on a line of its own in a second one."""
    reasons = [*data["quittances"].values(), *data["refused"].values()]
    traces = {t["case"]: t for r in data["leads"] for t in r["traces"]} | {
        t["case"]: t for q in reasons for t in (q["trace"], q["seal"])}

    def short_of(some):
        return {i: {**q, "trace": q["trace"]["case"], "seal": q["seal"]["case"]} for i, q in some.items()}
    short = {**data, "leads": [{**r, "traces": [t["case"] for t in r["traces"]]} for r in data["leads"]],
             "quittances": short_of(data["quittances"]), "refused": short_of(data["refused"])}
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
    for q in (*data["quittances"].values(), *data["refused"].values()):
        q["trace"], q["seal"] = traces[q["trace"]], traces[q["seal"]]
    beside = {kind: path.with_suffix(f".{kind}.json") for kind in ("drill", "repeat")}
    return data | {kind: json.loads(p.read_text()) for kind, p in beside.items() if p.exists()}


def main():
    p = argparse.ArgumentParser(prog="quittance.report", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run")
    p.add_argument("out", type=Path)
    p.add_argument("--short", action="store_true", help="print only what changed")
    a = p.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        data = report(Meko(), a.run, db)
    save(data, a.out)
    for name in ("grew_by_amendment", "went_quiet"):
        for seen in (True, False):
            some = [r for r in data["leads"] if r["check"] == name and r["investigated"] == seen]
            print(f"{name:20}{'investigated' if seen else 'never read':16}{len(some):5} leads"
                  f"{sum(r['raised_alone'] for r in some):6} raised alone{sum(r['raised_shared'] for r in some):6} raised with memory")
    if not a.short:
        print(json.dumps(data["figures"], indent=1))
    for q in data["quittances"].values():
        print(f"\nSealed: {q['because']}\n  {q['evidence'][-1]}")


if __name__ == "__main__":
    main()
