"""The second country. Made-up rows again: they only have the shape of the real ones."""
import csv

import pytest

from quittance import checks, notices
from quittance.checks import Refused
from quittance.country import CANADA, UNITED_STATES, here
from quittance.grew import says_who
from quittance.load import load
from quittance.people import is_person
from quittance.reasons import Quittance, fits
from quittance.usaspending import COLUMNS


@pytest.fixture(autouse=True)
def us(monkeypatch):
    monkeypatch.setenv("QUITTANCE_COUNTRY", "us")


def paid(award, on, money, ends, kind="B1", mod="0", starts="2010-07-01", who="Acme Clinic", what="CLINIC PROGRAM", uei="U1", listing="93.1"):
    return dict.fromkeys(COLUMNS, "") | dict(
        assistance_transaction_unique_key=f"{award}-{on}-{mod}", assistance_award_unique_key=f"ASST_NON_{award}_075", award_id_fain=award,
        modification_number=mod, federal_action_obligation=money, action_date=on, period_of_performance_start_date=starts,
        period_of_performance_current_end_date=ends, awarding_sub_agency_code="7526", awarding_sub_agency_name="An agency",
        recipient_uei=uei, recipient_name=who, cfda_number=listing, cfda_title="A LISTING", action_type_code=kind, business_types_code="M",
        prime_award_base_transaction_description=what)


@pytest.fixture
def fill_us(db, tmp_path):
    def _fill(*rows, only="one agency"):
        path = tmp_path / f"{abs(hash(str(rows)))}.csv"
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        return load(db, path, only)
    return _fill


THREE_YEARS = (paid("T731", "2010-07-01", 500_000, "2013-06-30", "A1"), paid("T731", "2011-07-01", 500_000, "2013-06-30"),
               paid("T731", "2012-07-01", 500_000, "2013-06-30"))


def test_a_grant_paid_year_by_year_as_planned_is_not_a_lead(db, fill_us):
    fill_us(*THREE_YEARS)
    assert checks.run(db, "grew_by_amendment") == []


def test_an_extra_year_with_money_is(db, fill_us):
    fill_us(*THREE_YEARS, paid("T731", "2013-06-01", 500_000, "2014-06-30", "EX", "1"))
    lead, = checks.run(db, "grew_by_amendment")
    f = lead.facts
    assert (f["first_value"], f["current_value"], f["first_end"], f["last_end"]) == (1_500_000, 2_000_000, "2013-06-30", "2014-06-30")
    assert f["program"] == "CLINIC PROGRAM (T73)" and f["listing"] == "A LISTING" and len(lead.row_ids) == 2


def test_a_new_round_is_not_an_extension(db, fill_us):
    fill_us(*THREE_YEARS, paid("T731", "2013-06-01", 600_000, "2016-06-30"), paid("T731", "2014-06-01", 600_000, "2016-06-30"),
            paid("T731", "2015-06-01", 600_000, "2016-06-30"))
    assert checks.run(db, "grew_by_amendment") == []


def test_an_older_award_is_followed_from_its_next_round(db, fill_us):
    old = dict(starts="2002-07-01")
    fill_us(paid("H801", "2008-06-01", 500_000, "2009-06-30", **old), paid("H801", "2009-06-01", 500_000, "2012-06-30", **old),
            paid("H801", "2010-06-01", 500_000, "2012-06-30", **old), paid("H801", "2011-06-01", 500_000, "2012-06-30", **old),
            paid("H801", "2012-06-01", 500_000, "2013-06-30", **old))
    lead, = checks.run(db, "grew_by_amendment")
    assert lead.facts["starts_on"] == "2009-07-01" and lead.facts["first_value"] == 1_500_000


def test_one_notice_reaches_only_the_grants_due_to_end_around_then(db, fill_us):
    fill_us(*THREE_YEARS, paid("T731", "2013-06-01", 500_000, "2014-06-30", "EX", "1"))
    lead, = checks.run(db, "grew_by_amendment")

    def reason(printed):
        return Quittance(check="grew_by_amendment", reason="program_design", because="It was extended.", decided_by="a", evidence=("x",),
                         program="CLINIC PROGRAM (T73)", max_yearly_times=1.5, **UNITED_STATES.spans(printed))
    assert fits(reason("2013-04-12"), lead, db)[0]
    assert not fits(reason("2010-04-12"), lead, db)[0] and not fits(reason("2016-04-12"), lead, db)[0]


def test_one_agencys_file_cant_show_that_someone_went_quiet(db, fill_us):
    fill_us(*THREE_YEARS)
    with pytest.raises(Refused):
        checks.run(db, "went_quiet")
    assert "went_quiet" not in here().checks


def test_a_private_person_is_not_named():
    assert is_person("JANE DOE", "P", "7526") and not is_person("Acme Clinic", "N", "7526")


def test_each_country_speaks_of_its_own_records():
    assert "Canad" not in UNITED_STATES.searching + UNITED_STATES.reading + UNITED_STATES.grants + UNITED_STATES.naming
    assert CANADA.sources is not UNITED_STATES.sources is notices


def test_a_notice_keeps_the_agencys_own_words():
    notice = {"number": "2013-1", "title_en": "A title", "date_received": "2013-05-01", "summary": "It was extended.", "dates": "", "address": "https://x"}
    assert notices.key(notice) == "2013-1_2013-05-01" and notices.text(notice).endswith("It was extended.") and notices.worth_reading(notice)


def test_a_recipient_is_named_by_its_name_and_not_by_loose_words():
    text = "BCHN will be extended. Bronx Community Health Network runs a center for health services."
    assert says_who(text, "BRONX COMMUNITY HEALTH NETWORK, INC.") and not says_who(text, "HEALTH SERVICES CENTER, INC.")
    assert says_who("HRSA will fund the National Institute for Children's Health Quality.", "NATIONAL INSTITUTE FOR CHILDRENS HEALTH QUALITY, INC.")


def test_what_will_be_done_cant_explain_what_was_done_long_before():
    assert UNITED_STATES.spans("2025-08-07", 12, True)["due_from"] == "2025-06-07"
    assert UNITED_STATES.spans("2025-08-07", 12, False)["due_from"] == "2024-08-06"


def test_a_notice_with_no_number_and_no_length_explains_nothing():
    from types import SimpleNamespace as Some
    from quittance.grew import DONE
    from quittance.investigate import Investigator
    import contextlib
    def reads(recipients, months, kept=70):
        agent = Investigator.__new__(Investigator)
        agent.place, agent.role = UNITED_STATES, ""
        agent.think = lambda *a, **k: {"recipients": recipients, "months_added": months, "when": DONE}
        agent.db = Some(execute=lambda *a: Some(fetchone=lambda: [kept]))
        trace = Some(step=lambda *a, **k: contextlib.nullcontext({}))
        lead = Some(facts={"program": "HEALTH CENTER CLUSTER (H80)"})
        return agent.how_far(lead, {"date_received": "2018-03-15"}, {"text": "", "note": ""}, trace)[0]
    assert not reads(0, 0) and reads(0, 12) and not reads(4, 12) and reads(37, 0, 40)
