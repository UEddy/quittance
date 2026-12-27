import pytest

from quittance.people import is_person, withhold


@pytest.mark.parametrize("name, kind, owner, person", [
    ("Doe, Jane", "P", "nserc-crsng", True),
    ("Doe, Jane", "S", "nserc-crsng", True),
    ("University Health Network, .", "P", "cihr-irsc", False),
    ("Hospital for Sick Children, The", "S", "cihr-irsc", False),
    ("ALUS CANADA", "P", "nrcan-rncan", False),
    ("Take a Hike, Youth at Risk Foundation", "N", "esdc-edsc", False),
])
def test_researchers_are_told_apart_from_organizations(name, kind, owner, person):
    assert is_person(name, kind, owner) is person


def test_a_withheld_name_is_gone_from_the_whole_lead():
    lead = {"subject": "agreement:nserc-crsng/110_1/name:doe jane", "lead": "a1",
            "facts": {"recipient": "Doe, Jane", "recipient_key": "name:doe jane", "program": "Alliance"}}
    said = str(withhold(lead)).lower()
    assert "doe" not in said and "jane" not in said and "110_1" in said
