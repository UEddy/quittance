![Quittance](web/share.png)

Quittance runs fixed SQL checks over Canada's published grants and raises leads for an auditor. When a reviewer
explains one, the reason is sealed in [Meko](https://github.com/yugabyte/meko). The next auditor finds it, tests it
against the records, and leaves the lead alone only if the reason still fits.

A lead is something to look into. It is never a claim of wrongdoing.

**[Follow one decision from start to finish](https://quittance-liard.vercel.app/follow.html)** · [All the leads](https://quittance-liard.vercel.app/) ·
[The audit report](https://quittance-liard.vercel.app/report.html)

![The front page: every lead is a tally stick, whole if explained and split if still open](brand/front-page.png)

## What shared memory changed

One auditor ran two checks over the whole file, 1,383,317 records, with nothing in shared memory. A reviewer read 79 of its leads
and sealed 22 reasons. A second auditor then started again with those reasons to hand.

| | Leads | Raised alone | Raised with shared reasons |
|---|---:|---:|---:|
| Leads the reviewer read | 79 | 79 | 52 |
| Leads the reviewer never saw | 1,195 | 1,195 | 1,106 |
| All | 1,274 | 1,274 | 1,158 |

The 89 leads in the middle row are the point. Nobody had looked at them, and a reason written about a different lead
explained them.

This measures leads that a public source explains. It doesn't show that the 1,158 left are problems.

## How it fits together

```mermaid
flowchart LR
  file[Canada's grants file] --> pg[(Postgres)]
  pg -->|fixed checks| a1[First auditor]
  a1 -->|raises leads| meko[(Meko)]
  meko -->|79 leads| rev[Reviewer]
  rev -->|22 sealed reasons| meko
  pg -->|the same checks| a2[Second auditor]
  meko -->|reasons that might fit| a2
  a2 -->|tests each one on the rows| pg
  a2 -->|raises or leaves alone| meko
  meko -->|traces| pages[Pages, report and replay]
```

| What happens | Where Meko keeps it |
|---|---|
| An agent opens a case. The same run and lead always open the same one, so a stopped run can carry on | conversation, with its run and session |
| It keeps the lead, its rows and its query | artifact |
| It answers, and keeps every query, search and test behind the answer with its time | a turn, with its plan, reasoning and steps |
| The reviewer writes a reason that nobody acts on yet | memory, private to the reviewer |
| The reviewer seals it | memory promoted to the shared knowledge base |
| Any auditor looks for a reason that might fit | knowledge base search, sealed reasons only |
| The pages, the report and a replay are made | read back from the traces, and from nowhere else |

Take Meko away and every auditor starts from nothing, which is the middle column above.

## A sealed reason is never taken on trust

The auditor has to see it hold in the records:

- **The organization carries on under another name.** The other name must still be getting money.
- **The department changed how it writes names.** The newer spelling must appear in the same department, recently.
- **The program renews by extending agreements.** The end date must have moved, with about the same amount per year. An
  agreement that pays much more per year is still raised.
- **One case has a documented explanation.** It covers that case and no other.

If a reason turns out to be wrong it is withdrawn, and the traces say which decisions rested on it. In a drill on a separate
copy of the audit, withdrawing one reason named 10 of the 2,548 decisions. Only those were made again, and all 10 leads came
back ([`results/2026-12-27.drill.json`](results/2026-12-27.drill.json)).

## How well it was measured

All of this is counted from the traces, in [`results/2026-12-27.json`](results/2026-12-27.json) and
[`results/2026-12-27.traces.jsonl`](results/2026-12-27.traces.jsonl), one case to a line.

- **The search finds the right reason.** For the 116 explained leads, the reason that held was the first result 107 times
  and never lower than fifth.
- **The search misses nothing.** Every open lead was tested afterwards against all 22 reasons, and none fitted.
- **Tests do the deciding.** 116 of 8,508 tests held. The rest failed.
- **The traces are complete.** All 1,274 decisions, made again from their traces alone, came out the same.
- **There are no model tokens to count.** The auditors use SQL and Meko's search. No language model decides anything.

Two mistakes were found and fixed on the way here:

- A reason about youth employment agreements from 2025 had also cleared six older ones its source says nothing about. A reason
  can now be limited to the years its source covers.
- Some agreements were counted more than once, because departments republish the same agreement under new reference numbers.
  They are now joined by their own number. A separate recount of the raw file, written without this code, found no lead whose
  total is too high.

## Run it

You need Python 3.11, Postgres 16 and Meko, on your machine or in the cloud. The grants file is about 2 GB.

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

To repeat the whole audit, read it back and build the pages:

    python -m quittance.run dec-27 review/2026-12-25.json       # stop it at any point and run it again
    python -m quittance.report dec-27 results/2026-12-27.json
    python -m quittance.site results/2026-12-27.json site

To look into one decision:

    quittance explain results/2026-12-27.json d7ee13cc7e1a      # needs neither Meko nor Postgres
    quittance replay dec-27 d7ee13cc7e1a
    quittance recall dec-27 QUITTANCE --because "..."

## What the records need before they can be trusted

- `agreement_value` restates the total on every amendment, so rows are never summed.
- Many departments publish each amendment under a new reference number. Rows are joined by the department's own agreement
  number, and by the ending of the reference where that number is missing.
- Older records are numbered only by their line in one quarter's list. They can't be joined to later amendments, so they are
  shown on a lead's page but left out of its total.
- Four departments publish the change on each amendment instead of the new total. Their largest single amount is used, so
  their totals are a minimum, and they are left out of the growth check.
- 19,701 rows carry a business number that fails its own check digit, such as 999999999. Those are ignored.
- A row with no business number takes the one published with exactly the same name, if there is only one. Each lead's page
  says how many of its agreements rest on a name match.

## What it won't answer

Whether a contract was competed, whether organizations share directors, whether money came back around, and whether a
project delivered. The file holds nothing that could settle these, so Quittance refuses them.

## Whose decisions these are

The reasons in [`review/`](review/2026-12-25.json) were written for this entry from public sources, by an AI model standing in
for a reviewer. No real auditor made them.

## The name

A quittance is an old word for a release from a debt, and for the receipt that proves it. The medieval Exchequer cut each payment
across a hazel stick and split it down its length. When the two halves met and the notches ran true, the account was settled.
The sticks here are cut to the lead's real value on the Exchequer's scale of widths.

## Tests

    pip install -e '.[test]'
    TEST_DATABASE_URL=postgresql://localhost/a_scratch_database pytest

The tests drop and recreate a schema named `grants` in that database. Their rows are made up.

## Licences

The grants file is
published by the Government of Canada and contains information licensed under the
[Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). The type is
[Junicode](https://github.com/psb1558/Junicode-font) by Peter Baker, under the Open Font License.
