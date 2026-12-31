import re
from pathlib import Path

from quittance.lead_page import lead_page, says
from quittance.page import money
from quittance.site import USE, WHO
from quittance.tally import cuts, tally

LEAD = {"lead": "abc", "check": "grew_by_amendment", "investigated": False, "raised_shared": True, "quittance": None,
        "why": "Nothing approved in shared memory explains it.", "traces": [],
        "facts": {"recipient": "<b>Acme</b>", "department": "dept-a", "program": None, "first_value": 1_000_000,
                  "current_value": 5_000_000, "times_larger": 5, "amendments": 1}}


def test_notches_add_up_to_the_value():
    assert cuts(1_234_000_000) == [74, 34, 34, 17, 17, 17, 8, 8, 8, 8]
    assert cuts(200_000) == [3]


def test_a_whole_tally_has_its_halves_together():
    assert 'class="foil" transform="translate(0 0)"' in tally(5e6, "x", True)
    assert 'class="foil" transform="translate(0 0)"' not in tally(5e6, "x", False)


def test_names_from_the_file_are_never_markup():
    html = lead_page(LEAD, {}, {}, [], {})
    assert "<b>Acme</b>" not in html and "&lt;b&gt;Acme&lt;/b&gt;" in html


def test_a_lead_reads_as_a_sentence():
    assert says(LEAD) == "This agreement was first published at $1 million. After 1 amendment it stands at $5 million, 5 times as much."
    assert money(1_894_363_000) == "$1.89 billion"


def test_the_front_page_and_the_readme_give_the_same_instructions():
    readme = " ".join((Path(__file__).parent.parent / "README.md").read_text().replace("**", "").split())
    for block in re.findall(r"<code>(.+?)</code>", USE, re.S):
        assert " ".join(block.split()) in readme
    for who in re.findall(r"<li>(.+?)</li>", WHO, re.S):
        assert " ".join(re.sub("<[^>]+>", "", who).split()) in readme


def test_working_alone_nothing_is_called_explained_or_open():
    page = (Path(__file__).parent.parent / "site" / "index.html").read_text()
    wall = page[page.index('id="wall"'):page.index('class="sheet"')]
    alone, shared = re.findall('data-alone="([^"]+)"', wall), re.findall('data-shared="([^"]+)"', wall)
    assert len(alone) == len(shared) == 3 and all(s in re.sub("<[^>]+>", "", wall) for s in shared)
    assert not any(re.search(r"\d explained|are explained|still open", a) for a in alone)
