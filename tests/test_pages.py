from quittance.site import lead_page, money, says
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
