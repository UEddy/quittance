"""What a lead costs is added up from the traces and nothing else."""
from pathlib import Path

from quittance import cost
from quittance.report import load

RESULTS = Path(__file__).parent.parent / "results"


def turn(agent, *asked, **kept):
    steps = [{"kind": "think", "read": r, "wrote": w, "model_ms": ms} for r, w, ms in asked]
    return {"agent": agent, "steps": [{"kind": "query"}, *steps, {"kind": "think", "failed": "no answer"}], "quittance": None, **kept}


def test_a_lead_covered_by_a_kept_reason_was_not_worked_out():
    alone, spared = turn("investigator", (900, 100, 60_000), (100, 0, 20_000)), turn("investigator", covered_by="q1")
    assert cost.worked_out([alone, spared]) == [alone]
    assert cost.average([alone]) == {"tokens": 1100, "seconds": 80.0}
    assert cost.spent([alone, spared]) == {"questions": 2, "tokens_read": 1000, "tokens_written": 100, "minutes": 1.3}


def test_a_reason_that_was_tried_and_not_used_still_counts():
    used, tried = turn("auditor-2", (300, 100, 20_000), quittance="q1"), turn("auditor-2", (300, 100, 20_000))
    assert cost.reused([used, tried]) == [used]
    assert cost.average([used, tried], 1) == {"tokens": 800, "seconds": 40.0}


def test_the_kept_traces_give_the_published_figures():
    for name in ("2026-12-27", "us-2026-12-29"):
        data = load(RESULTS / f"{name}.json")
        table, figures = cost.table(data), data["figures"]
        assert f"{figures['per_investigation']['tokens']:,}" in table and f"{figures['per_reuse']['tokens']:,}" in table
