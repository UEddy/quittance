"""What an agent did on one case, step by step, kept in Meko and read back from there.

A turn holds the question, the answer and why. Its steps hold every query, search and test behind them, with how long each
took. The pages, the audit report and a replay are all built from this and from nothing else.

  Trace.step             times one action and keeps what it found, or how it failed
  replay                 follows a decision's recorded steps again and repeats every test on the records
  records_unchanged      runs each check again and says which kept leads still come out the same

A replay fails if the kept lead was changed, if a test now gives another result, or if the steps lead to another answer.
"""
import json
import time
from contextlib import contextmanager

from . import checks
from .checks import Lead, digest
from .reasons import Quittance, fits, read


class Trace:
    """The steps of one turn, in the order they happened."""

    def __init__(self):
        self.steps, self.thoughts = [], []

    @contextmanager
    def step(self, kind: str, tool: str, **detail):
        """Times the block. What it finds out goes into the dict it is given."""
        entry = {"kind": kind, "tool": tool, **detail}
        began = time.perf_counter()
        try:
            yield entry
        except Exception as error:
            entry["failed"] = str(error)[:200]
            raise
        finally:
            entry["ms"] = round((time.perf_counter() - began) * 1000, 1)
            self.steps.append(entry)


def same_lead(packet: dict) -> Lead:
    """The lead as the agent saw it, from the file it kept."""
    return Lead(packet["check"], packet["subject"], packet["facts"], packet["row_ids"], packet["rerun"]["sql"],
                packet["rerun"]["params"], tuple(packet["could_be_explained_by"]))


def replay(turn: dict, packet: dict, quittances: dict[str, Quittance], db) -> tuple[bool, str]:
    """Decide again from the kept lead and its steps: the same reasons, in the same order, tested on the records again.

    Shared memory isn't asked, and what the model said is taken from the trace. So this shows whether the recorded steps
    really lead to the recorded answer.
    """
    was = turn["metadata"]
    if digest([packet["facts"], packet["row_ids"]]) != was["fingerprint"]:
        return False, "The kept file isn't the one this decision was made on."
    lead = same_lead(packet)
    gone = {s["quittance"] for s in was["steps"] if s["kind"] == "withdrawn" and s["found"]} | {
        s["quittance"] for s in was["steps"] if s["kind"] == "think" and not s["said"]["explains_this_lead"]}
    used = None
    for step in was["steps"]:
        if step["kind"] != "test":
            continue
        ok, why = fits(quittances[step["quittance"]], lead, db)
        if (ok, why) != (step["held"], step["found"]):
            return False, f"Reason {step['quittance']} was recorded as {step['held']} and now gives {ok}. {why}"
        if ok and step["quittance"] not in gone:
            used = step["quittance"]
            break
    if used != was["quittance"]:
        return False, "The steps lead to a different answer than the one recorded."
    return True, "The same steps gave the same answer."


def records_unchanged(packets: list[dict], db) -> dict[str, bool]:
    """Run each check once more on the records and say which kept leads still come out exactly the same."""
    now = {}
    for name, params in {(p["check"], json.dumps(p["rerun"]["params"], sort_keys=True)) for p in packets}:
        for lead in checks.run(db, name, **json.loads(params)):
            now[lead.id] = lead.fingerprint
    return {p["lead"]: now.get(p["lead"]) == p["fingerprint"] for p in packets}


def quittances_in(texts) -> dict[str, Quittance]:
    return {q.id: q for q in read(texts)}
