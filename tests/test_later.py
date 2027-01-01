"""A second look is told beside the run it follows, never in place of it."""

from test_quittance import grown, quiet
from test_trace import people, thinking

from quittance import checks, later
from quittance.agents import Auditor
from quittance.lead_page import lead_page
from quittance.report import report
from quittance.run import investigate, left_open, second_look


class Names:
    """Finds the one later name there is."""

    def like(self, name, department, after, most):
        return [{"recipient": "Newname Corp", "recipient_key": "bn:107572687", "score": 0.6, "departments": ["dept-a"], "programs": ["Program A"],
                 "first_start": "2024-01-01", "last_start": "2024-01-01"}]


def one_run(db, meko, model, run, leads, read):
    investigator, sealer = people(db, meko, model)
    investigator.run = sealer.run = run
    investigator.later = Names()
    for agent in ("auditor-1", "investigator", "auditor-2"):
        if agent == "investigator":
            investigate(read, investigator, sealer, meko, run)
            continue
        for lead in leads:
            Auditor(agent, db, meko, run, model).decide(lead)
    return report(meko, run, db)


def test_what_a_second_look_explains_is_kept_apart_from_the_first_run(db, fill, meko):
    fill(*quiet(), *grown("R1", "Big Co", "9000000", program="Program Alpha", end="2029-12-31"))
    model = thinking(other={"other_names": []}, same={"difference": "None", "same_organization": True, "reason": "It took a new name."})
    leads = [x for name in ("grew_by_amendment", "went_quiet") for x in checks.run(db, name)]
    grew, stopped = leads
    first = one_run(db, meko, model, "one", leads, [grew])
    still_open, read_before = left_open(meko, "one")
    assert still_open == {stopped.id} and read_before == {grew.id}

    again = second_look([stopped], read_before, db, None)
    second = one_run(db, meko, model, "two", [stopped], again)
    both = later.add(first, second, "names")
    assert second["figures"]["replayed_the_same"] == 1 and (both["looks"][0]["read"], both["looks"][0]["explained"]) == (1, 1)
    assert [r["raised_shared"] for r in both["leads"]] == [False, False] and [r["raised_shared"] for r in first["leads"]] == [False, True]
    assert later.told(both["looks"][0]) == "Reading 1 leads that nobody had opened explained 1."
    assert both["figures"] == first["figures"] and len(both["quittances"]) == 2

    lead = next(r for r in both["leads"] if r["lead"] == stopped.id)
    assert lead["raised_first"] and [t["agent"] for t in lead["later"]] == ["investigator", "auditor-2"]
    html = lead_page(lead, both["quittances"], both["refused"], [], {})
    assert html.index("The second auditor</h3>") < html.index("The investigator, in a second look</h3>") < html.index(
        "The sealer</h3>") < html.index("The second auditor, in a second look</h3>")


def test_a_lead_two_looks_have_explained_is_counted_once():
    def run(raised):
        return {"run": "r", "diary": [], "figures": {}, "quittances": {}, "refused": {}, "leads": [
            {"lead": i, "raised_shared": r, "quittance": None if r else "q", "why": "", "investigated": False, "traces": []} for i, r in raised.items()]}
    both = later.add(later.add(run({"a": True, "b": True}), run({"a": False, "b": True}), "names"), run({"a": False, "b": False}), "register")
    assert [look["explained"] for look in both["looks"]] == [1, 1] and not any(r["raised_shared"] for r in both["leads"])
