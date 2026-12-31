"""The budgets on the Canadian shelf: how a measure is read, and how far in time a reason that rests on one can reach."""
import dataclasses

import pytest
from conftest import row

from quittance import budgets, checks
from quittance.country import CANADA
from quittance.investigate import Investigator
from quittance.library import address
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


def test_a_budget_is_linked_to_its_own_page():
    assert address({"address": "https://x.ca/2024/chap1-en.html"}) == "https://x.ca/2024/chap1-en.html"


@pytest.fixture
def grown(fill, db):
    """One agreement that runs two years longer on the same terms, last amended on the day it is asked for."""
    fill(row("A1", "Acme Sport", 1_000_000, "2020-04-01", end="2022-03-31", number="A1"),
         row("A1", "Acme Sport", 2_100_000, "2020-04-01", amendment=1, end="2024-03-31", number="A1"))
    lead, = checks.run(db, "grew_by_amendment")
    return lambda day: dataclasses.replace(lead, facts={**lead.facts, "last_amended": day})


REASON = Quittance(check="grew_by_amendment", reason="program_design", because="The budget gave the program two more years.", decided_by="a",
                   evidence=("Budget 2022", "“a quote”"), program="Program A", max_yearly_times=1.5, amended_from="2022-04-07", amended_to="2024-04-07")


def test_a_budget_explains_only_what_was_amended_after_it(db, grown):
    assert fits(REASON, grown("2022-06-01"), db)[0]
    held, why = fits(REASON, grown("2022-04-06"), db)
    assert not held and "last amended on 2022-04-06" in why
    assert not fits(REASON, grown("2025-01-01"), db)[0]


def test_the_investigator_isnt_shown_a_budget_from_another_time(grown):
    notes = {"budget": {"date_received": "2022-04-07", "reach": {"amended_from": "2022-04-07", "amended_to": "2024-04-07"}},
             "note": {"date_received": "2015-01-01"}}
    reader = Investigator.__new__(Investigator)
    reader.notes, reader.place = notes, CANADA
    assert reader.near("budget", grown("2023-01-01")) and not reader.near("budget", grown("2021-01-01"))
    assert reader.near("note", grown("2021-01-01"))
