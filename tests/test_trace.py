"""The run, the report and the replay all work from what the agents kept in shared memory."""
import json

import pytest
from conftest import FakeLibrary, FakeModel
from test_quittance import grown

from quittance import checks
from quittance import investigate as reading
from quittance.agents import Auditor, Sealer
from quittance.investigate import Investigator
from quittance.report import load, report, save
from quittance.run import audit, investigate, recall
from quittance.trace import quittances_in, replay

NOTE = "Budget 2024 extended the agreements of Program Alpha for three more years, to keep its work going."
WHOLE = {"what_the_sentence_says": "The program extended its agreements.", "what_was_extended": reading.AGREEMENTS}
NOTES = {"n1": {"title_en": "Program Alpha", "date_received": "2024-05-01", "owner_org": "dept-a", "reference_number": "QP-1"}}
YES = {"what_the_evidence_shows": "It was extended.", "how_it_could_be_wrong": "", "seal": True, "why": "The note says it."}
FITS = {"what_the_records_show": "", "explains_this_lead": True, "why": "Same program."}


def thinking(**says):
    return FakeModel(**{
        "searches": {"program_name_in_full": "Program Alpha", "searches": ["program alpha extended"]},
        "note": lambda asked: {"program_the_note_is_about": "Program Alpha", "says_it_was_extended": True, "quote": NOTE,
                               "reason": "The program extended its agreements."},
        "scope": WHOLE, "seal": YES, "explains": FITS} | says)


@pytest.fixture
def audited(db, fill, meko):
    return run_all(db, fill, meko, thinking())


def run_all(db, fill, meko, model):
    """Two leads in one program, one in another. The investigator reads the largest of each."""
    fill(*grown("R1", "Big Co", "9000000", program="Program Alpha", end="2029-12-31"),
         *grown("R2", "Small Co", "8000000", program="Program Alpha", end="2028-12-31"),
         *grown("R3", "Other Co", "7000000", program="Program Beta", end="2028-12-31"))
    leads = checks.run(db, "grew_by_amendment")
    for lead in leads:
        Auditor("auditor-1", db, meko, "run").decide(lead)
    investigate([x for x in leads if x.facts["recipient"] != "Small Co"], *people(db, meko, model), meko, "run")
    for lead in leads:
        Auditor("auditor-2", db, meko, "run", model).decide(lead)
    return report(meko, "run", db), leads


def people(db, meko, model):
    library = FakeLibrary(n1=NOTE)
    return Investigator("investigator", db, meko, "run", model, library, NOTES, None), Sealer("sealer", meko, "run", model, library)


def lead_of(data, name):
    return next(r for r in data["leads"] if r["facts"]["recipient"] == name)


def test_a_decision_can_be_followed_back_through_every_agent(audited):
    data, _ = audited
    small = lead_of(data, "Small Co")
    assert small["raised_alone"] and not small["raised_shared"] and not small["investigated"]
    second = small["traces"][1]
    assert [s["kind"] for s in second["steps"]] == ["query", "keep", "search", "test", "withdrawn", "think"]
    q = data["quittances"][small["quittance"]]
    assert (q["decided_by"], q["sealed_by"]) == ("investigator", "sealer")
    assert [s["kind"] for s in q["trace"]["steps"]] == [
        "search", "think", "look_up", "look_up", "look_up", "think", "check", "think", "test", "keep", "write"]
    assert [s["kind"] for s in q["seal"]["steps"]] == ["look_up", "think", "write", "seal"]
    assert q["seal"]["memory"] == second["steps"][2]["found"][0]["memory"] and q["seal"]["written_in"] == q["trace"]["case"]
    assert q["trace"]["handed_over_in"] == lead_of(data, "Big Co")["traces"][0]["case"]


def test_without_the_model_nothing_is_ever_explained(db, fill, meko):
    fill(*grown())
    (lead,) = checks.run(db, "grew_by_amendment")
    assert Auditor("auditor-2", db, meko, "run").decide(lead).raised


def test_a_quote_the_source_does_not_hold_is_dropped(db, fill, meko):
    data, _ = run_all(db, fill, meko, thinking(note={
        "program_the_note_is_about": "Program Alpha", "says_it_was_extended": True, "reason": "Extended.",
        "quote": "Every agreement in the program was extended until 2030."}))
    assert not data["quittances"] and all(r["raised_shared"] for r in data["leads"])


def test_a_note_about_another_program_explains_nothing(audited):
    data, _ = audited
    other = lead_of(data, "Other Co")
    assert other["raised_shared"] and other["investigated"]
    assert "names this program" in other["traces"][1]["why"]


def test_a_reason_the_sealer_refuses_reaches_nobody(db, fill, meko):
    data, _ = run_all(db, fill, meko, thinking(seal={**YES, "seal": False, "why": "The note is about something else."}))
    assert not data["quittances"] and len(data["refused"]) == 1 and all(r["raised_shared"] for r in data["leads"])


def test_a_reason_that_passes_the_records_can_still_be_judged_wrong_for_a_lead(db, fill, meko):
    data, _ = run_all(db, fill, meko, thinking(explains={**FITS, "explains_this_lead": False, "why": "Another cause."}))
    assert len(data["quittances"]) == 1 and lead_of(data, "Small Co")["raised_shared"]
    assert data["figures"]["replayed_the_same"] == 3


def test_an_agent_cannot_seal_its_own_reason(audited, meko):
    data, leads = audited
    (q,) = quittances_in(f.text for f in meko.shared).values()
    with pytest.raises(ValueError):
        q.sealed(q.decided_by)


def test_every_step_says_how_long_it_took(audited):
    data, _ = audited
    assert all(s["ms"] >= 0 for r in data["leads"] for t in r["traces"] for s in t["steps"])


def test_the_report_counts_only_what_the_traces_say(audited):
    data, _ = audited
    assert data["figures"]["replayed"] == data["figures"]["replayed_the_same"] == 3
    assert data["figures"]["records_unchanged"] == 3 and data["figures"]["place_of_used_reason"] == {1: 2}
    assert data["figures"]["fitting_reasons_the_search_missed"] == []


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


def test_an_investigator_that_stopped_does_not_think_twice(db, audited, meko):
    _, leads = audited
    before, model = (len(meko.shared), len(meko.opened)), thinking()
    investigate([x for x in leads if x.facts["recipient"] != "Small Co"], *people(db, meko, model), meko, "run")
    assert (len(meko.shared), len(meko.opened)) == before and not model.questions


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


def test_a_sentence_about_one_agreement_does_not_speak_for_the_others(db, fill, meko):
    one = WHOLE | {"what_was_extended": reading.ONE}
    data, _ = run_all(db, fill, meko, thinking(scope=one))
    assert not data["quittances"] and "a single agreement" in lead_of(data, "Big Co")["traces"][1]["why"]


def test_opening_a_program_to_new_people_explains_no_extra_money(db, fill, meko):
    data, _ = run_all(db, fill, meko, thinking(scope=WHOLE | {"what_was_extended": reading.SERVICE}))
    assert not data["quittances"] and "something else was extended" in lead_of(data, "Big Co")["traces"][1]["why"]


def test_a_note_cannot_explain_an_agreement_that_was_long_over(db, fill, meko, monkeypatch):
    monkeypatch.setitem(NOTES, "n1", NOTES["n1"] | {"date_received": "2031-05-01"})
    data, _ = run_all(db, fill, meko, thinking())
    assert not data["quittances"] and "was over by 2029-12-31" in lead_of(data, "Big Co")["traces"][1]["why"]


def test_a_note_about_one_pilot_does_not_speak_for_the_whole_program(db, fill, meko):
    pilot = {"program_the_note_is_about": "Harbour Skills Pilot", "says_it_was_extended": True, "quote": NOTE, "reason": "The pilot was extended."}
    data, _ = run_all(db, fill, meko, thinking(note=pilot))
    assert not data["quittances"] and "isn't the whole program" in lead_of(data, "Big Co")["traces"][1]["why"]
