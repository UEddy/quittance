"""What shared memory saves: the tokens and seconds of working out a lead, against those of using a reason that is already sealed.

  quittance cost results/2026-12-27.json

Every question an agent puts to the model is a step in its trace, with the tokens it read and wrote and how long it took. This adds
them up from the kept traces, so it needs no database, no Meko and no model. The audit report uses the same functions.
"""
import statistics


def questions(turn: dict) -> list[dict]:
    """The questions one turn put to the model. One that got no usable answer has no cost on record."""
    return [s for s in turn["steps"] if s["kind"] == "think" and "read" in s]


def spent(turns: list[dict]) -> dict:
    asked = [s for t in turns for s in questions(t)]
    return {"questions": len(asked), "tokens_read": sum(s["read"] for s in asked), "tokens_written": sum(s["wrote"] for s in asked),
            "minutes": round(sum(s["model_ms"] for s in asked) / 60000, 1)}


def each(turns: list[dict]) -> list[dict]:
    """What the model spent on each turn alone."""
    return [{"tokens": sum(s["read"] + s["wrote"] for s in questions(t)), "ms": sum(s["model_ms"] for s in questions(t))} for t in turns]


def worked_out(investigations: list[dict]) -> list[dict]:
    """The leads the investigator had to think about itself, whether or not it found a reason."""
    return [t for t in investigations if not t.get("covered_by")]


def reused(decisions: list[dict]) -> list[dict]:
    """The second auditor's leads that a sealed reason explained."""
    return [t for t in decisions if t["quittance"]]


def average(turns: list[dict], out_of: int | None = None) -> dict:
    """The mean for one lead. `out_of` counts fewer leads than turns: a reason that was tried and not used still cost its question."""
    costs, n = each(turns), max(out_of or len(turns), 1)
    return {"tokens": round(sum(c["tokens"] for c in costs) / n), "seconds": round(sum(c["ms"] for c in costs) / 1000 / n, 1)}


def table(data: dict) -> str:
    """The two costs side by side, from a results file and its traces."""
    turns = {t["case"]: t for r in data["leads"] for t in r["traces"]}.values()
    looked = [t for t in turns if t["agent"] == "investigator"]
    second = [t for t in turns if t["agent"] == "auditor-2"]
    alone, again, judged = worked_out(looked), reused(second), [t for t in second if questions(t)]
    out = [f"{'':34}{'leads':>7}{'tokens':>10}{'seconds':>10}{'middle half, seconds':>24}"]
    for name, some, asked in (("Working out a lead", alone, alone), ("Using a sealed reason", again, judged)):
        mean = average(asked, len(some))
        low, _, high = statistics.quantiles([c["ms"] / 1000 for c in each(some)], n=4) if len(some) > 1 else (mean["seconds"],) * 3
        out.append(f"{name:34}{len(some):7,}{mean['tokens']:10,}{mean['seconds']:10,}{f'{low:.0f} to {high:.0f}':>24}")
    saved = [t for t in looked if t.get("covered_by")]
    unread = {r["lead"] for r in data["leads"] if not r["investigated"]}
    out += ["", f"{len(saved)} of the investigator's own {len(looked)} leads were settled by a reason it had already written.",
            f"{sum(t['lead'] in unread for t in again)} leads it never opened were settled by one afterwards."]
    return "\n".join(out)
