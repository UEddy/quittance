"""The second Canadian shelf: charities that changed name, and a lead that only their number can settle."""
import pytest
from conftest import FakeLibrary, row
from test_trace import thinking

from quittance import checks, register
from quittance.agents import Auditor, Sealer
from quittance.country import CANADA_REGISTER
from quittance.investigate import Investigator
from quittance.lead_page import proof
from quittance.names import LaterNames
from quittance.run import second_look

LISTS = {2010: [["119130383", "Oldname Relief"], ["107572687", "Steady Fund"]], 2021: [["119130383", "Tearaway Canada"], ["107572687", "STEADY  FUND"]],
         2024: [["119130383", "Tearaway Canada"], ["107572687", "Steady Fund"]]}
SAID = {"difference": "One is the older name.", "same_organization": True, "reason": "Both are names of one registered charity."}


def test_only_charities_that_changed_name_are_kept():
    charity, = register.renamed(LISTS)
    assert charity == {"number": "119130383", "date_received": "2024-12-31", "names": [["Oldname Relief", [2010]], ["Tearaway Canada", [2021, 2024]]]}
    assert register.lines(charity) == ["In the list for 2010: Oldname Relief.", "In the lists for 2021 and 2024: Tearaway Canada."]


@pytest.fixture
def stopped(fill, db, monkeypatch):
    monkeypatch.setenv("QUITTANCE_COUNTRY", CANADA_REGISTER.key)
    fill(*(row(f"Q{y}", "Oldname Relief", "3000000", f"{y}-01-01") for y in (2010, 2011, 2012)),
         row("N1", "Tearaway Canada", "100", "2024-01-01", bn="119130383"), row("N2", "Tearaway Sports", "100", "2024-01-01", bn="107572687"))
    lead, = checks.run(db, "went_quiet")
    return lead


def look(db, meko, lead, *charities, **says):
    notes = {register.key(c): c for c in charities}
    library, model = FakeLibrary(**{k: register.text(c) for k, c in notes.items()}), thinking(same=SAID, **says)
    investigator = Investigator("investigator", db, meko, "look", model, library, notes, LaterNames(db, lead.facts["cutoff"]))
    written, case = investigator.investigate(lead)
    return written, written and Sealer("sealer", meko, "look", model, library).judge(lead, written, case), model


def test_a_name_nobody_could_guess_is_found_by_the_charitys_number(db, meko, stopped):
    charity, = register.renamed(LISTS)
    assert second_look([stopped], set(), db, [charity]) == [stopped] and second_look([stopped], set(), db, []) == []
    written, sealed, model = look(db, meko, stopped, charity)
    assert sealed and written.continues_as == "bn:119130383" and "one number, 119130383" in written.evidence[-1]
    assert not any("Tearaway Sports" in q for q in model.questions)      # it sounds alike and has another number
    assert not Auditor("auditor-2", db, meko, "look", model).decide(stopped).raised
    assert 'href="https://open.canada.ca/' in proof(list(written.evidence))


def test_a_name_two_charities_have_had_settles_nothing(db, meko, stopped):
    one, = register.renamed(LISTS)
    other = {**one, "number": "106842545", "names": [["Oldname Relief", [2010]], ["Tearaway Sports", [2024]]]}
    written, _, _ = look(db, meko, stopped, one, other)
    assert written is None
