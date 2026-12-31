"""Taking up what an earlier run left open: found in shared memory, read once, and explained by what was sealed since."""
from conftest import row
from test_quittance import grown, quiet
from test_trace import people, run_all, thinking

from quittance import checks
from quittance.agents import Auditor
from quittance.reasons import read
from quittance.run import investigate, left_open, second_look


def test_an_earlier_run_says_what_it_left_open_and_what_it_read(db, fill, meko):
    data, leads = run_all(db, fill, meko, thinking())
    ids = {x.facts["recipient"]: x.id for x in leads}
    still_open, read_before = left_open(meko, "run")
    assert still_open == {ids["Other Co"]}      # Small Co was explained by the reason written for Big Co
    assert read_before == {ids["Big Co"], ids["Other Co"]}


def test_only_what_nobody_read_is_read_and_each_program_once(db, fill):
    fill(*quiet(), *grown("R1", "Big Co", "9000000", program="Program Alpha", end="2029-12-31"),
         *grown("R2", "Small Co", "8000000", program="Program Alpha", end="2028-12-31"),
         *grown("R3", "Other Co", "7000000", program="Program Beta", end="2028-12-31"),
         *grown("R4", "Next Co", "6000000", program="Program Beta", end="2028-12-31"),
         *grown("R5", "Fast Co", "6000000", program="Program Gamma", end="2021-12-31"))
    leads = [x for name in ("grew_by_amendment", "went_quiet") for x in checks.run(db, name)]
    ids = {x.facts["recipient"]: x.id for x in leads}
    # Alpha's notes were read for Big Co. Fast Co pays far more each year, which no longer agreement explains.
    picked = second_look(leads, {ids["Big Co"]}, db, None)
    assert [x.facts["recipient"] for x in picked] == ["Oldname Ltd", "Other Co"]
    assert second_look(leads, set(ids.values()), db, None) == []


def test_a_later_run_uses_the_reasons_an_earlier_one_sealed(db, fill, meko):
    run_all(db, fill, meko, thinking())
    fill(row("R9", "Late Co", "1000000", "2020-01-01", program="Program Alpha", end="2020-12-31"),
         row("R9", "Late Co", "6500000", "2020-01-01", amendment=1, program="Program Alpha", end="2027-12-31"))
    lead, = (x for x in checks.run(db, "grew_by_amendment") if x.facts["recipient"] == "Late Co")
    assert not Auditor("auditor-1", db, meko, "later", thinking()).decide(lead).raised
    sealed = len(read(f.text for f in meko.shared))
    investigate([lead], *people(db, meko, thinking()), meko, "later")
    assert len(read(f.text for f in meko.shared)) == sealed      # covered already, so no second reason was written
