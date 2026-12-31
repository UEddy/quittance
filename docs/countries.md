# Two countries, and how to add a third

## Why Canada came first

Canada's file has what the idea needs:

- **It publishes the changes.** An amendment is a row of its own beside the original, so growth and silence can both be seen. 343,171 of
  the 1,383,317 rows are amendments.
- **It is one file.** 51 departments and agencies report into it. It is free, needs no account and has an open licence.
- **The explanations are public too.** Departments publish the notes that brief their ministers, and the investigator reads 7,686 of them.
- **It is as untidy as real records are.** Names change, numbers are reused and some totals are partial. A reason has to survive that.

## The second country

The United States came next, with every grant of one agency: the Health Resources and Services Administration, which pays for clinics,
nurse training and HIV care. [USAspending](https://www.usaspending.gov) has its records from October 2007, and the investigator reads the
agency's own summaries of its notices in the [Federal Register](https://www.federalregister.gov). It doesn't read the full notices, which
can list the grants they cover.

| | Canada | United States |
|---|---|---|
| Records | 1,383,317, from 51 departments | 404,954, from one agency |
| Sources on the shelf | 7,686 notes to ministers | Summaries of 2,504 public notices |
| Leads raised by an auditor alone | 1,274 | 1,382 |
| Leads explained with shared reasons | 34 | **73** |
| of those, never opened by the investigator | 12 | **68** |
| Reasons sealed, and refused | 10 and 3 | 5 and 1 |

One of the five reasons shows how it went. In July 2013 the agency printed that [three sickle cell awards would end on August 31 and be
extended](https://www.federalregister.gov/documents/2013/07/24/2013-17720/sickle-cell-disease-treatment-demonstration-program). The investigator read that while looking at a hospital in Oakland, and
wrote the reason down. The second auditor then met the same question about grants in Newark and Colorado, and used it. The records hold
exactly three grants in that program due to end that day, and all three were kept going for a year.

We compared all five reasons and the 73 leads they explained with the summaries and the records. Three of the 73 are only partly explained: these
clinics' grants were first due to end in June 2016, and the notice covers the money they were given in 2017, not their first extension.

What it took is in [`country.py`](../quittance/country.py) and the four files it names:

| Part | What the United States needed |
|---|---|
| Getting the file | [`usaspending.py`](../quittance/usaspending.py) reads the department's yearly files and keeps one agency's grants as published |
| Reading the records | [`united_states.sql`](../sql/united_states.sql). Each row holds only the money it added, so an award's total is worked out day by day. The end date tells an extension of a year or two from a new round of three to five |
| The check | [The same question](../sql/checks/us/grew_by_amendment.sql) in its own form: which grants were kept going past the day they were due to end, and given at least a fifth more and $250,000 more? |
| The sources | [`notices.py`](../quittance/notices.py) reads the agency's own summaries through the Federal Register's data service |
| The wording | The instructions, what a source may cover, and where a record can be looked up |

The shared memory needed nothing. [`memory.py`](../quittance/memory.py), the model, the traces and the replay are the same files, and so
are the steps from a proposed reason to a sealed one. Two things were added to the investigator for sources like these: it learns
the agency's own name for a program from the titles it finds, and it reads how many grants a notice covers and for how long. The records
then have to agree. A notice about 19 clinics can't speak for a program that kept 200 going, and one whose summary gives neither a number nor a length
of time explains nothing.

Only one of the two checks runs there. An organization that disappears from one agency's list may have moved to another's, so Quittance
refuses to say who went quiet.

## Adding a third

Any country will do if it publishes its grants with their changes. It needs its own version of the five parts above, and its own
database and datapack: a sealed reason names a program, a department or an organization there and means nothing elsewhere.
Two more whose documentation we have read, but whose files we haven't loaded:

| Country | What it publishes | How well it fits |
|---|---|---|
| Australia | GrantConnect records [each variation as a new entry](https://www.anao.gov.au/work/information/australian-government-grants-reporting) linked to the first award | Both checks should apply. Some awards start at a nominal $1.10, a false alarm that one sealed reason might settle |
| United Kingdom | Grants shared in the [360Giving standard](https://standard.threesixtygiving.org/en/latest/technical/reference/) have a recipient, an amount and dates, but no field for earlier versions | Only the check for organizations that went quiet, unless each release is kept and compared with the last |
