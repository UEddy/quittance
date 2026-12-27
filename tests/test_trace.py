"""The run, the report and the replay all work from what the agents kept in shared memory."""
import json

import pytest
from conftest import row
from test_quittance import grown

from quittance import checks
from quittance.agents import Auditor, Decision, Reviewer
from quittance.report import load, report, save
from quittance.run import named, recall, review
from quittance.trace import quittances_in, replay

REASON = {"check": "grew_by_amendment", "reason": "program_design", "program": "Program A", "max_yearly_times": 2,
          "because": "The program renews by extending.", "decided_by": "test reviewer", "evidence": ["a source"]}


@pytest.fixture
def audited(db, fill, meko):
    """Two leads in one program. The reviewer reads the larger one, and its reason also covers the other."""
    fill(*grown("R1", "Big Co", "9000000", end="2029-12-31"), *grown("R2", "Small Co", "8000000", end="2028-12-31"),
         *grown("R3", "Other Co", "7000000", program="Program B"))
    leads = checks.run(db, "grew_by_amendment")
    for agent in ("auditor-1", "auditor-2"):
        if agent == "auditor-2":
            read = [lead.subject for lead in leads if lead.facts["recipient"] in ("Big Co", "Other Co")]
            review(leads, [named(REASON, "2026-01-01")], read, meko, "run", db)
        for lead in leads:
            Auditor(agent, db, meko, "run").decide(lead)
    return report(meko, "run", db), leads


def lead_of(data, name):
    return next(r for r in data["leads"] if r["facts"]["recipient"] == name)


def test_a_decision_can_be_followed_back_through_every_agent(audited):
    data, _ = audited
    small = lead_of(data, "Small Co")
    assert small["raised_alone"] and not small["raised_shared"] and not small["reviewed"]
    second = small["traces"][1]
    assert [s["kind"] for s in second["steps"]] == ["query", "keep", "search", "test", "withdrawn"]
    sealed = data["quittances"][small["quittance"]]["trace"]
    assert sealed["agent"] == "reviewer" and [s["kind"] for s in sealed["steps"]] == ["write", "seal"]
    assert sealed["memory"] == second["steps"][2]["found"][0]["memory"]
    assert sealed["handed_over_in"] == lead_of(data, "Big Co")["traces"][0]["case"]


def test_every_step_says_how_long_it_took(audited):
    data, _ = audited
    assert all(s["ms"] >= 0 for r in data["leads"] for t in r["traces"] for s in t["steps"])


def test_the_report_counts_only_what_the_traces_say(audited):
    data, _ = audited
    assert data["figures"]["replayed"] == data["figures"]["replayed_the_same"] == 3
    assert data["figures"]["records_unchanged"] == 3 and data["figures"]["place_of_used_reason"] == {1: 2}
    assert data["figures"]["fitting_reasons_the_search_missed"] == []
    assert data["read_and_left_open"] == 1


def test_a_replay_notices_a_changed_answer(db, audited, meko):
    case = next(c for c in meko.cases("run") if c["agent_id"] == "auditor-2")
    (turn,) = meko.turns(case["id"], "auditor-2")
    packet = meko.file(None, None, next(s["file"] for s in turn["metadata"]["steps"] if s["kind"] == "keep"))
    known = quittances_in(f.text for f in meko.shared)
    assert replay(turn, packet, known, db)[0]
    changed = json.loads(json.dumps(turn))
    changed["metadata"]["quittance"] = None if turn["metadata"]["quittance"] else "other"
    assert not replay(changed, packet, known, db)[0]
    assert not replay(turn, {**packet, "row_ids": []}, known, db)[0]


def test_a_reviewer_that_stopped_does_not_write_a_reason_twice(db, audited, meko):
    _, leads = audited
    before = len(meko.shared), len(meko.opened)
    review(leads, [named(REASON, "2026-01-01")], [lead.subject for lead in leads], meko, "run", db)
    assert (len(meko.shared), len(meko.opened)) == (before[0], before[1] + 1)   # only the lead it hadn't read


def test_withdrawing_a_reason_reopens_only_what_rested_on_it(db, audited, meko):
    data, _ = audited
    (wrong,) = data["quittances"]
    redone = recall(meko, "run", wrong, "The source was about another program.", db)
    assert {(agent, d.lead.facts["recipient"], d.raised) for agent, d in redone} == {
        ("auditor-2", "Big Co", True), ("auditor-2", "Small Co", True)}
    after = report(meko, "run", db)
    assert all(r["raised_shared"] for r in after["leads"]) and after["figures"]["replayed_the_same"] == 3


def test_results_survive_being_saved(audited, tmp_path):
    data, _ = audited
    save(data, tmp_path / "r.json")
    assert load(tmp_path / "r.json") == json.loads(json.dumps(data))
