import pytest
from conftest import row

from quittance import checks
from quittance.agents import Auditor, Sealer
from quittance.reasons import Quittance, read
from quittance.memory import NoSharedMemory


def grown(ref="R1", name="Acme Inc.", now="5000000", program="Program A", end="2024-12-31"):
    return (row(ref, name, "1000000", "2020-01-01", program=program, end="2020-12-31"),
            row(ref, name, now, "2020-01-01", amendment=2, program=program, end=end))


def quiet():
    old = [row(f"Q{y}", "Oldname Ltd", "3000000", f"{y}-01-01", bn="119130383") for y in (2010, 2011, 2012)]
    return *old, row("N1", "Newname Corp", "100", "2024-01-01", bn="107572687")


def clear(meko, decision, **kw):
    c = Quittance(**dict(check=decision.lead.check, reason="explained_once", because="It is documented.",
                         decided_by="investigator", evidence=("a source",), subject=decision.lead.subject) | kw).sealed("sealer")
    sealer = Sealer("sealer", meko)
    return sealer, sealer.propose(decision.case, c), c


def test_amended_totals_are_not_summed(db, fill):
    fill(*grown())
    (lead,) = checks.run(db, "grew_by_amendment")
    assert (lead.facts["first_value"], lead.facts["current_value"]) == (1_000_000, 5_000_000)


def test_an_amendment_published_under_a_new_number_is_the_same_agreement(db, fill):
    fill(row("094-2019-2020-Q4-S213924003", "Acme", "1000000", "2020-04-01"),
         row("094-2022-2023-Q4-S213924003", "Acme", "9000000", "2020-04-01", amendment=4),
         row("141-2019-2020-Q1-00012", "Acme", "5", "2020-04-01"),
         row("141-2022-2023-Q1-00012", "Acme", "7", "2020-04-01"))
    assert db.execute("select count(*) from grants.latest_version").fetchone()[0] == 3
    assert len(checks.run(db, "grew_by_amendment")) == 1


def test_reused_reference_numbers_stay_apart(db, fill):
    fill(row("R1", "Small Co", "1000", "2020-01-01"),
         row("R1", "Big Co", "9000000", "2020-01-01", amendment=1))
    assert checks.run(db, "grew_by_amendment") == []


def test_placeholder_business_numbers_do_not_join_strangers(db, fill):
    fill(row("A", "One Co", "1", "2020-01-01", bn="000000000"), row("B", "Two Co", "1", "2020-01-01", bn="-"))
    assert db.execute("select count(distinct recipient_key) from grants.rows").fetchone()[0] == 2


def test_numbers_that_fail_the_check_digit_are_not_business_numbers(db, fill):
    fill(row("A", "World Bank", "1", "2020-01-01", bn="320000000"), row("B", "Red Cross", "1", "2020-01-01", bn="320000000"),
         row("C", "YMCA", "1", "2020-01-01", bn="107572687RR0001"))
    keys = {r[0] for r in db.execute("select recipient_key from grants.rows")}
    assert keys == {"name:world bank", "name:red cross", "bn:107572687"}


def test_one_agreement_number_is_one_agreement_whatever_the_reference_says(db, fill):
    """The Kitchener-Waterloo YMCA case: three quarters, three references, two start dates, one agreement."""
    fill(row("094-2016-Q1-S143924003", "Y of KW", "8305500", "2016-03-31", number="S143924003"),
         row("Q2 - S143924003", "Y of KW", "8415584", "2016-07-28", number="S143924003"),
         row("Q4 - S143924003", "Y of KW", "8584451", "2017-01-23", number="S143924003"))
    assert db.execute("select value, starts_on::text, versions from grants.latest_version").fetchall() == [(8584451, "2016-03-31", 3)]


def test_a_renumbered_agreement_with_the_same_reference_is_counted_once(db, fill):
    fill(row("GC-2016-Q4-0080", "IFC", "19700000", "2016-03-24", number="7062364D000772001"),
         row("GC-2016-Q4-0080", "IFC", "19700000", "2016-03-24", number="5007062364P000715001"))
    assert db.execute("select count(*) from grants.latest_version").fetchone()[0] == 1


def test_two_agreements_that_share_a_reference_stay_two(db, fill):
    fill(row("003-2019-2020-Q3-00007", "Space Agency", "2895934", "2020-01-01", number="2017/1(AWS)"),
         row("003-2019-2020-Q3-00007", "Space Agency", "4489874", "2020-01-01", amendment=1, number="2017/1(ALT)"))
    assert db.execute("select count(*) from grants.latest_version").fetchone()[0] == 2


def test_a_reference_can_end_with_the_agreement_number(db, fill):
    fill(row("180-2021-2022-Q2-CO1-R3-08", "Terra", "1500000", "2021-09-23", number="CO1-R3-08"),
         row("180-2022-2023-Q3-CO1-R3-08", "Terra", "3000000", "2021-09-22", amendment=2))
    assert db.execute("select value from grants.latest_version").fetchall() == [(3_000_000,)]


def test_a_number_shared_by_many_recipients_is_a_program(db, fill):
    fill(*[row(f"R{i}", f"Town {i}", "10", "2020-01-01", number="GCXE-2020") for i in range(7)])
    assert db.execute("select count(distinct agreement) from grants.latest_version").fetchone()[0] == 7


def test_rows_without_a_number_join_the_one_number_published_with_that_name(db, fill):
    fill(row("A", "Y of KW", "1", "2020-01-01", bn="107572687"), row("B", "Y of KW", "1", "2016-01-01"),
         row("C", "First Church", "1", "2020-01-01", bn="119130383"), row("D", "First Church", "1", "2020-01-01", bn="119307098"),
         row("E", "First Church", "1", "2016-01-01"))
    found = {r[0]: r[1:] for r in db.execute("select ref_number, recipient_key, matched_by_name, name_numbers from grants.rows")}
    assert found["B"] == ("bn:107572687", True, 1)
    assert found["E"] == ("name:first church", True, 2), "two organizations share the name, so nobody can say which one this is"


def test_a_department_that_publishes_changes_never_looks_like_growth(db, fill):
    fill(row("1910-1", "Health Centre", "100000", "2018-04-01", number="1819-SK-000045", org="isc-sac"),
         row("1910-2", "Health Centre", "5000000", "2018-04-01", amendment=2, number="1819-SK-000045", org="isc-sac"),
         row("1910-3", "Health Centre", "-9783", "2018-04-01", amendment=3, number="1819-SK-000045", org="isc-sac"))
    assert db.execute("select value, value_is_floor from grants.latest_version").fetchall() == [(5000000, True)]
    assert checks.run(db, "grew_by_amendment") == []


def test_old_records_that_cannot_be_joined_stay_out_of_the_total(db, fill):
    fill(*quiet(), row("094-2009-Q1-1788", "Oldname Ltd", "4000000", "2009-01-01", bn="119130383"))
    (lead,) = checks.run(db, "went_quiet")
    assert (lead.facts["current_value"], lead.facts["unjoined"], lead.facts["unjoined_value"]) == (9_000_000, 1, 4_000_000)


def test_an_agreement_carried_on_under_another_name_did_not_go_quiet(db, fill):
    fill(*quiet(), row("Q2012", "Quite Another Name", "5", "2023-06-01", bn="119307098", number="AG-77001"),
         row("Q2012b", "Oldname Ltd", "5", "2012-01-01", bn="119130383", number="AG-77001"))
    assert checks.run(db, "went_quiet") == []


def test_same_file_loads_once(db, fill):
    assert fill(*grown()) == 2
    assert fill(*grown()) == 0


def test_a_lead_can_be_rerun_and_notices_a_change(db, fill):
    fill(*grown())
    packet = checks.run(db, "grew_by_amendment")[0].packet()
    assert checks.replay(db, packet)
    fill(row("R1", "Acme Inc.", "7000000", "2020-01-01", amendment=3))
    assert not checks.replay(db, packet)


@pytest.mark.parametrize("name", checks.REFUSED)
def test_refuses_what_the_file_cannot_show(db, name):
    with pytest.raises(checks.Refused):
        checks.run(db, name)


def test_refuses_to_compare_across_a_part_of_the_file(db, fill):
    fill(*quiet(), only="one department")
    with pytest.raises(checks.Refused, match="one department"):
        checks.run(db, "went_quiet")


def test_an_amendment_is_a_sign_of_life(db, fill):
    fill(*quiet(), row("Q2012", "Oldname Ltd", "3000000", "2012-01-01", bn="119130383", amendment=1) | {
        "amendment_date": "2023-06-01"})
    assert checks.run(db, "went_quiet") == []


def test_an_organization_funded_later_under_a_second_number_did_not_go_quiet(db, fill):
    fill(*quiet(), row("N2", "OLDNAME LIMITED", "5", "2023-01-01", bn="119307098"))
    assert checks.run(db, "went_quiet") == []


def test_second_agent_does_not_raise_what_was_cleared(db, fill, meko):
    fill(*grown())
    (first,) = Auditor("auditor-1", db, meko).look("grew_by_amendment")
    assert first.raised
    sealer, memory_id, c = clear(meko, first)

    (before,) = Auditor("auditor-2", db, meko).look("grew_by_amendment")
    assert before.raised, "a reason nobody approved must not clear anything"

    meko.approve(first.case, "sealer", memory_id)
    (after,) = Auditor("auditor-2", db, meko).look("grew_by_amendment")
    assert not after.raised and after.quittance == c.id
    (alone,) = Auditor("auditor-2", db, NoSharedMemory()).look("grew_by_amendment")
    assert alone.raised


def test_program_reason_covers_the_program_and_nothing_else(db, fill, meko):
    fill(*grown("R1", "Acme"), *grown("R2", "Bolt"), *grown("R3", "Cog", program="Program B"))
    first = Auditor("auditor-1", db, meko).look("grew_by_amendment")[0]
    sealer, memory_id, _ = clear(meko, first, reason="program_design", program="Program A", subject=None,
                                   max_yearly_times=1.5)
    meko.approve(first.case, "sealer", memory_id)
    raised = [d.lead.facts["recipient"] for d in Auditor("auditor-2", db, meko).look("grew_by_amendment") if d.raised]
    assert raised == ["Cog"]


def test_a_program_reason_covers_more_years_but_not_more_money_per_year(db, fill, meko):
    fill(*grown("R1", "Longer"), *grown("R2", "Richer", end="2020-12-31"), *grown("R3", "Undated", end="2019-01-01"))
    first = Auditor("auditor-1", db, meko).look("grew_by_amendment")[0]
    sealer, memory_id, _ = clear(meko, first, reason="program_design", program="Program A", subject=None,
                                   max_yearly_times=1.5)
    meko.approve(first.case, "sealer", memory_id)
    seen = {d.lead.facts["recipient"]: d for d in Auditor("auditor-2", db, meko).look("grew_by_amendment")}
    assert [n for n, d in seen.items() if not d.raised] == ["Longer"]
    assert "2020-12-31 to 2024-12-31" in seen["Longer"].why


def test_a_reason_covers_only_the_period_its_source_covers(db, fill, meko):
    fill(*grown())
    (first,) = Auditor("auditor-1", db, meko).look("grew_by_amendment")
    for span, raised in (({"started_from": "2025-01-01"}, True), ({"started_to": "2019-12-31"}, True), ({"started_from": "2020-01-01"}, False)):
        sealer, memory_id, _ = clear(meko, first, reason="program_design", program="Program A", subject=None,
                                       max_yearly_times=1.5, **span)
        meko.approve(first.case, "sealer", memory_id)
        assert Auditor("auditor-2", db, meko).look("grew_by_amendment")[0].raised == raised


def test_a_cleared_lead_comes_back_when_the_money_grows_past_the_reason(db, fill, meko):
    fill(*grown())
    (first,) = Auditor("auditor-1", db, meko).look("grew_by_amendment")
    sealer, memory_id, _ = clear(meko, first, max_value=5_000_000)
    meko.approve(first.case, "sealer", memory_id)
    fill(row("R1", "Acme Inc.", "9000000", "2020-01-01", amendment=3))
    (later,) = Auditor("auditor-2", db, meko).look("grew_by_amendment")
    assert later.raised and "5,000,000" in later.why


def test_a_rename_is_checked_against_the_records(db, fill, meko):
    fill(*quiet())
    (first,) = Auditor("auditor-1", db, meko).look("went_quiet")
    sealer, wrong, _ = clear(meko, first, reason="continues_as", continues_as="bn:999999999")
    meko.approve(first.case, "sealer", wrong)
    assert Auditor("auditor-2", db, meko).look("went_quiet")[0].raised
    sealer, right, _ = clear(meko, first, reason="continues_as", continues_as="bn:107572687")
    meko.approve(first.case, "sealer", right)
    assert not Auditor("auditor-2", db, meko).look("went_quiet")[0].raised


def test_a_withdrawn_reason_stops_working(db, fill, meko):
    fill(*grown())
    (first,) = Auditor("auditor-1", db, meko).look("grew_by_amendment")
    sealer, memory_id, c = clear(meko, first)
    meko.approve(first.case, "sealer", memory_id)
    sealer.withdraw(first.case, c.id, "The source was about another company.")
    assert Auditor("auditor-2", db, meko).look("grew_by_amendment")[0].raised


def test_a_withdrawal_counts_even_when_the_first_search_misses_it(db, fill, meko, monkeypatch):
    fill(*grown())
    (first,) = Auditor("auditor-1", db, meko).look("grew_by_amendment")
    sealer, memory_id, c = clear(meko, first)
    meko.approve(first.case, "sealer", memory_id)
    sealer.withdraw(first.case, c.id, "Wrong company.")
    monkeypatch.setattr(meko, "approved", lambda case, agent, question: [
        t for t in meko.shared if t.text.startswith("Withdrawn") == question.startswith("Withdrawn")])
    (later,) = Auditor("auditor-2", db, meko).look("grew_by_amendment")
    assert later.raised and "withdrawn" in later.why


def test_a_successor_that_went_quiet_too_explains_nothing(db, fill, meko):
    fill(*quiet(), row("O1", "Oldname Holdings", "5", "2013-01-01", bn="119307098"))
    (first,) = Auditor("auditor-1", db, meko).look("went_quiet")
    sealer, memory_id, _ = clear(meko, first, reason="continues_as", continues_as="bn:119307098")
    meko.approve(first.case, "sealer", memory_id)
    assert Auditor("auditor-2", db, meko).look("went_quiet")[0].raised


@pytest.mark.parametrize("rule, old, new", [
    ("drop_before_dash", "BP - Big Press", "Big Press"), ("was_cut_short", "Mission to the Moon", "Mission to the Moon and Back")])
def test_one_reason_about_names_reaches_leads_nobody_investigated(db, fill, meko, rule, old, new):
    def three(ref, name, org="dept-a"):
        return [row(f"{ref}{y}", name, "3000000", f"{y}-01-01", org=org) for y in (2010, 2011, 2012)]
    fill(*three("A", old), *three("B", old.replace("Moon", "Sun").replace("Big", "Old")), *three("C", "XY - Gone Body Entirely"),
         *three("D", old.replace("Moon", "Sea").replace("Big", "New"), org="dept-b"),
         *[row(f"N{i}", n, "5", "2024-01-01") for i, n in enumerate(
             (new, new.replace("Moon", "Sun").replace("Big", "Old"), new.replace("Moon", "Sea").replace("Big", "New")))])
    seen = Auditor("auditor-1", db, meko).look("went_quiet")
    assert len(seen) == 4 and all(d.raised for d in seen)
    first = next(d for d in seen if d.lead.facts["recipient"] == old)
    sealer, memory_id, _ = clear(meko, first, reason="department_renamed", subject=None,
                                   department="dept-a", name_rule=rule)
    meko.approve(first.case, "sealer", memory_id)
    second = Auditor("auditor-2", db, meko).look("went_quiet")
    assert {d.lead.facts["recipient"] for d in second if not d.raised} == {old, old.replace("Moon", "Sun").replace("Big", "Old")}


def test_a_short_name_that_could_be_two_bodies_explains_nothing(db, fill, meko):
    fill(*[row(f"A{y}", "Mission to the Moon", "3000000", f"{y}-01-01", org="dept-a") for y in (2010, 2011, 2012)],
         row("N1", "Mission to the Moon and Back", "5", "2024-01-01"), row("N2", "Mission to the Moon Under Water", "5", "2013-01-01"))
    (first,) = Auditor("auditor-1", db, meko).look("went_quiet")
    sealer, memory_id, _ = clear(meko, first, reason="department_renamed", subject=None, department="dept-a", name_rule="was_cut_short")
    meko.approve(first.case, "sealer", memory_id)
    (second,) = Auditor("auditor-2", db, meko).look("went_quiet")
    assert second.raised


def test_an_unknown_name_rule_is_refused():
    with pytest.raises(ValueError):
        Quittance("went_quiet", "department_renamed", "x", "y", ("z",), department="d", name_rule="lambda n: n")


def test_broken_records_are_ignored():
    assert read(['quittance-record: {"id": "x"}', "quittance-record: {not json}", "plain words"]) == []


def test_a_quittance_needs_a_source():
    with pytest.raises(ValueError):
        Quittance("went_quiet", "explained_once", "Trust me.", "someone", (), subject="s")


def test_the_same_file_gives_the_same_leads_on_any_later_day(db, fill):
    """Agreements that start in the future are in the file. A check that counted from today would move as those days pass."""
    fill(row("R1", "Old Co", "9000000", "2019-01-01"), row("R2", "New Co", "9000000", "2026-06-01"), row("R3", "Next Co", "9000000", "2027-06-01"))
    db.execute("update grants.loads set loaded_at = '2026-12-25'")
    leads = checks.run(db, "went_quiet", total=1, years=1)
    assert [x.facts["recipient"] for x in leads] == ["Old Co"] and leads[0].params["as_of"] == "2026-06-01"
