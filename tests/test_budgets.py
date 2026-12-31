"""The budgets on the second Canadian shelf: how a measure is read, and which agreements a reason that rests on one can reach."""
import dataclasses

import pytest
from conftest import row

from quittance import budgets, checks
from quittance.country import CANADA, CANADA_BUDGETS
from quittance.investigate import Investigator
from quittance.programs import in_full
from quittance.reasons import Quittance, fits


PAGE = """<nav><a href="chap2-en.html">Next</a></nav><main><h2>On this page</h2><ul><li><a href="#a">Sport for everyone</a></li></ul>
<h3>Sport for <b>everyone</b></h3><p>The government will help clubs.</p><ul><li>$16&nbsp;million over two years for the Sport Program, to do more.</li></ul>
<table><tr><td>Sport $16 million</td></tr></table><h3>A plan</h3><p>There is no money in this part of the budget.</p></main>"""


def test_a_measure_is_a_heading_and_what_stands_under_it_if_it_gives_money():
    assert budgets.measures(PAGE) == [
        ("Sport for everyone", "The government will help clubs.\n\n$16 million over two years for the Sport Program, to do more.")]


def test_only_the_chapters_are_read():
    contents = '<a href="chap1-en.html#s1">1</a> <a href="chap1-en.html">1</a> <a href="anx1-en.html">A</a> <a href="p2-en.html">2</a>'
    assert budgets.chapters(contents, "https://x.ca/2024/toc-tdm-en.html") == ["https://x.ca/2024/chap1-en.html", "https://x.ca/2024/p2-en.html"]


@pytest.mark.parametrize("sentence, years", [
    ("We propose $5 million over five years, starting in 2024-25, for the Sport Program.", ("2024-04-01", "2029-03-31")),
    ("The government will provide $41 million over two years.", ("2022-04-01", "2024-03-31")),
    ("An additional $9 million in 2023-24 for the Sport Program.", ("2023-04-01", "2024-03-31")),
    ("We propose $5 million over 3 years, beginning in 2022-23, and $1 million ongoing.", ("2022-04-01", "2100-03-31")),
    ("We propose $5 million for the Sport Program.", None)])
def test_a_sentence_says_for_which_years_the_money_is(sentence, years):
    assert budgets.funded_years(sentence, "2022-04-07") == years


def test_a_short_name_has_to_stand_there_in_full():
    assert in_full("Settlement Program", "More money for the Settlement Program.") and not in_full("Settlement Program", "The settlement of claims.")
    assert not in_full("Women's Program", "Helping women start firms.") and not in_full("Settlement", "The settlement of claims.")
    assert in_full("(FNIPP) First Nations and Inuit Policing Program", "The First Nations and Inuit Policing Program gets more.")
    assert not in_full("First Nations and Inuit Policing Program", "First Nations health. Inuit housing. Policing in cities.")


@pytest.fixture
def grown(fill, db):
    """One agreement that runs two years longer on the same terms, last amended on the day it is asked for."""
    fill(row("A1", "Acme Sport", 1_000_000, "2020-04-01", end="2022-03-31", number="A1"),
         row("A1", "Acme Sport", 2_100_000, "2020-04-01", amendment=1, end="2024-03-31", number="A1"))
    lead, = checks.run(db, "grew_by_amendment")
    return lambda day: dataclasses.replace(lead, facts={**lead.facts, "last_amended": day})


REASON = Quittance(check="grew_by_amendment", reason="program_design", because="The budget gave the program two more years.", decided_by="a",
                   evidence=("Budget 2022", "“a quote”"), program="Program A", max_yearly_times=1.5,
                   **budgets.pays_for("$9 million over two years for Program A.", "2022-04-07"))


def test_a_budget_explains_only_what_was_amended_after_it(db, grown):
    assert fits(REASON, grown("2022-06-01"), db)[0]
    held, why = fits(REASON, grown("2022-04-06"), db)
    assert not held and "last amended on 2022-04-06" in why
    assert not fits(REASON, grown("2025-01-01"), db)[0]


def test_and_only_where_it_paid_for_the_time_that_was_added(db, grown):
    lead = grown("2022-06-01")
    longer = dataclasses.replace(lead, facts={**lead.facts, "last_end": "2024-04-01"})
    held, why = fits(REASON, longer, db)
    assert not held and "kept going from 2022-03-31 to 2024-04-01" in why
    sooner = dataclasses.replace(lead, facts={**lead.facts, "first_end": "2022-03-30"})
    assert not fits(REASON, sooner, db)[0]


def test_the_investigator_isnt_shown_a_budget_that_cant_be_about_the_lead(grown):
    def measure(said):
        return {"title_en": "Budget 2022: Sport", "date_received": "2022-04-07", "response_en": said}
    reader = Investigator.__new__(Investigator)
    reader.place = CANADA_BUDGETS
    reader.notes = {"it": measure("$9 million over two years for Program Alpha."), "other": measure("$9 million over two years for Program Beta."),
                    "no years": measure("$9 million for Program Alpha."), "one year": measure("$9 million over one year for Program Alpha.")}
    lead = grown("2023-01-01")
    lead = dataclasses.replace(lead, facts={**lead.facts, "program": "Program Alpha"})
    assert [k for k in reader.notes if reader.near(k, lead)] == ["it"]
    reader.place, reader.notes = CANADA, {"note": {"date_received": "2015-01-01"}}
    assert reader.near("note", lead)
