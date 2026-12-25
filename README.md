![Quittance](web/share.png)

Quittance runs fixed SQL checks over Canada's published grants and raises leads for an auditor. When a reviewer
explains one, the reason is sealed in [Meko](https://github.com/yugabyte/meko). The next auditor finds it, tests it
against the records, and leaves the lead alone only if the reason still fits.

A lead is something to look into. It is never a claim of wrongdoing.

![The front page: every lead is a tally stick, whole if explained and split if still open](brand/front-page.png)

## What shared memory changed

A stand-in reviewer read 67 leads and sealed 22 reasons. A second auditor then ran the same two checks over the whole
file, 1,383,317 records, once with nothing shared and once with those reasons.

| | Leads | Raised alone | Raised with shared reasons |
|---|---:|---:|---:|
| Leads the reviewer read | 67 | 67 | 39 |
| Leads the reviewer never saw | 821 | 821 | 734 |
| All | 888 | 888 | 773 |

The 87 leads in the middle row are the point. Nobody had looked at them, and a reason written about a different lead
explained them.

Every dropped lead was checked by hand. On the first run six of them were wrong: a reason about youth employment
agreements from 2025 had also cleared older ones its source says nothing about. A reason can now be limited to the years
its source covers, and the table above is the second run. Each lead, reason and decision is in
[`results/2026-12-25.json`](results/2026-12-25.json).

This measures leads that a public source explains. It doesn't show that the 773 left are problems.

## How a reason is tested

A sealed reason never silences a lead by itself. The auditor has to see it hold in the records:

- **The organization carries on under another name.** The other name must still be getting money.
- **The department changed how it writes names.** The newer spelling must appear in the same department, recently.
- **The program renews by extending agreements.** The end date must have moved, with about the same amount per year. An
  agreement that pays much more per year is still raised.
- **One case has a documented explanation.** It covers that case and no other.

If a reason turns out to be wrong it can be revoked, and the leads come back.

## Where Meko does the work

| Step | Meko |
|---|---|
| An auditor opens a case and keeps the lead with its rows and query | conversation and artifact |
| Each decision, with what was asked, found and tested | conversation messages |
| A reviewer writes a reason that nobody acts on yet | memory |
| The reviewer seals it | promoted to the shared knowledge base |
| Any auditor looks for a reason that fits | knowledge base search, sealed reasons only |

There is no second store. Take Meko away and every auditor starts from nothing, which is the left column above.

## Run it

You need Python 3.11, Postgres and Meko, on your machine or in the cloud.

    pip install -e .
    export DATABASE_URL=postgresql://localhost/grants
    python -m quittance.fetch data/grants.csv       # about ten minutes
    python -m quittance.load data/grants.csv --db "$DATABASE_URL"

    export MEKO_TOKEN=$(meko token) MEKO_DATAPACK_ID=...
    quittance checks
    quittance audit went_quiet --as auditor-1
    quittance write some-reason.json
    quittance seal CASE MEMORY
    quittance audit went_quiet --as auditor-2

To repeat the comparison and build the pages:

    python -m quittance.compare review/2026-12-25.json out/compare.json
    python -m quittance.site out/compare.json site

## What the records need before they can be trusted

- `agreement_value` restates the total on every amendment, so rows are never summed.
- Some departments publish each amendment under a new reference number. Those are joined by the ending of the number and
  the start date. A few older records still can't be joined and may count twice.
- 19,701 rows carry a business number that fails its own check digit, such as 999999999. Those are ignored.
- The same name with and without a number is treated as one organization when asking who went quiet.

## What it won't answer

Whether a contract was competed, whether organizations share directors, whether money came back around, and whether a
project delivered. The file holds nothing that could settle these, so Quittance refuses them.

## Whose decisions these are

The reasons in [`review/`](review/2026-12-25.json) were written for this entry from public sources. No real auditor made them.

## The name

A quittance is an old word for a release from a debt, and for the receipt that proves it. The medieval Exchequer cut each payment
across a hazel stick and split it down its length. When the two halves met and the notches ran true, the account was settled.
The sticks here are cut to the lead's real value on the Exchequer's scale of widths.

## Tests

    pip install -e '.[test]'
    TEST_DATABASE_URL=postgresql://localhost/a_scratch_database pytest

The tests drop and recreate a schema named `grants` in that database. Their rows are made up.

## Licences

The type is
[Junicode](https://github.com/psb1558/Junicode-font) by Peter Baker, under the Open Font License.
