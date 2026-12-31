![Quittance](web/share.png)

Quittance audits public money with agents that remember. A fixed check raises a lead in a country's published grants. An AI
investigator reads government sources and later records to find out whether there is an ordinary explanation. A second agent
tries to fault the reason, and seals it in [Meko](https://github.com/yugabyte/meko) if it can't. Every auditor after that can
use the reason, once it has tested it on its own lead.

It has audited two countries: all of Canada's published grants, and [the grants of one United States health
agency](https://quittance-liard.vercel.app/us/).

A lead is something to look into. It is never a claim of wrongdoing.

**[Follow one decision from start to finish](https://quittance-liard.vercel.app/follow.html)** · [All the leads](https://quittance-liard.vercel.app/) ·
[The audit report](https://quittance-liard.vercel.app/report.html)

![The front page: a question and its answer are the two halves of one tally stick](brand/front-page.png)

## The core idea

A check on public spending raises the same false alarms every time it runs. An organization that only changed its name looks like one that
vanished. A program that pays by extending its agreements looks like one whose costs ran away. Somebody finds the ordinary explanation,
it stays in their notes, and the next audit starts over.

Quittance keeps the explanation. One agent finds it in a published source, and another tries to fault it before it is sealed. From then
on any agent can use it, as long as it holds on the records of its own lead. What builds up is a shelf of reasons, each with its source,
and a shorter list of leads that still need a person.

## Who it's for, and the business behind it

- **Audit offices and internal auditors**, who have to show why a flagged payment was dropped, not only that it was.
- **Departments and foundations that give grants**, who want to know what an auditor will ask before the auditor asks it.
- **Journalists and watchdog groups**, who work from the same public files with far fewer people.

It isn't for deciding that somebody did wrong. It clears what a published source can explain, and leaves the rest to a person.

**What an office would pay for is the second look it doesn't have to take.** Working out one lead took the model 81 seconds. Using a reason
that was already sealed took 22, and left a record of why the lead was dropped.

| | What they get | Who pays |
|---|---|---|
| Free | The code, the checks and the reasons sealed for public files, to run yourself | Nobody |
| By the year | A hosted service that loads each new release, runs the audit again, keeps the office's own reasons private and hands over the record behind every dropped lead | Audit offices, and departments that give grants |
| Once | Setting up a new country or funder: its loading, rules, checks and sources | Whoever needs it added |

It costs little to run. The model is open and works on an ordinary computer, so no question carries a fee.

**The next market is bank alerts.** Checks for money laundering and sanctions work the same way: fixed rules raise an alert, and a person
has to find out whether it is ordinary and write down why it was closed. In 2017 the banks in one United States survey [reviewed about 16 million
alerts and filed over 640,000 reports of suspicious activity](https://www.banking.senate.gov/imo/media/doc/Baer%20Testimony%206-20-19.pdf).
A bank could run Quittance on its own computers, so its customers' records would never have to leave.

**The edge is a shared reason that has been checked.** It is written once, a second agent tries to fault it, and it is tested again on every
case that uses it. Anyone can open the record behind a closed case. If a reason turns out to be wrong, every decision that rested on it can
be found and made again.

**This is still a plan.** Quittance has no customers, and no price has been tested. It has never been tried on bank alerts, which would need
their own rules and sources. Shared reasons explained 34 of 1,274 leads in Canada and 73 of 1,382 in the United States, about 3% and 5%, and
an office would want far more than that before paying. The agents have one shelf of sources in each country so far, so adding more is the
first thing to try.

## How to use it

**On the website**, with nothing to install:

1. [Follow one decision](https://quittance-liard.vercel.app/follow.html) from the question to the answer another agent had already sealed.
2. [Find an organization or a department](https://quittance-liard.vercel.app/#leads) in the list of leads. Each lead has a page with its
   published rows, every step the agents took and the query that raised it.
3. [Read a sealed reason](https://quittance-liard.vercel.app/reasons.html), with the source it rests on and every lead it explained.
4. [Check the figures](https://quittance-liard.vercel.app/report.html) in the audit report.
5. [See a second country](https://quittance-liard.vercel.app/us/index.html), where the same agents read United States health grants.

**On your own machine**, start with one recorded decision. This needs only Python 3.11 or later:

    git clone https://github.com/UEddy/quittance
    cd quittance
    pip install -e .
    quittance explain results/2026-12-27.json d7ee13cc7e1a

**Then run a small audit.** The sample holds 957 real rows and the notes that go with them. The model's answers are kept in a file, so
it needs an empty Postgres database and [Meko](https://github.com/yugabyte/meko) running, but no model:

    export DATABASE_URL=postgresql://localhost/a_new_database
    export MEKO_TOKEN=$(meko token)
    sh sample/run.sh

It raises 21 leads, writes and seals six reasons, then audits again with them. 10 leads are still open at the end. It took about
half a minute here. To audit all 1,383,317 rows, see [Run all of it](#run-all-of-it).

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

What it took is in [`country.py`](quittance/country.py) and the four files it names:

| Part | What the United States needed |
|---|---|
| Getting the file | [`usaspending.py`](quittance/usaspending.py) reads the department's yearly files and keeps one agency's grants as published |
| Reading the records | [`united_states.sql`](sql/united_states.sql). Each row holds only the money it added, so an award's total is worked out day by day. The end date tells an extension of a year or two from a new round of three to five |
| The check | [The same question](sql/checks/us/grew_by_amendment.sql) in its own form: which grants were kept going past the day they were due to end, and given at least a fifth more and $250,000 more? |
| The sources | [`notices.py`](quittance/notices.py) reads the agency's own summaries through the Federal Register's data service |
| The wording | The instructions, what a source may cover, and where a record can be looked up |

The shared memory needed nothing. [`memory.py`](quittance/memory.py), the model, the traces and the replay are the same files, and so
are the steps from a proposed reason to a sealed one. Two things were added to the investigator for sources like these: it learns
the agency's own name for a program from the titles it finds, and it reads how many grants a notice covers and for how long. The records
then have to agree. A notice about 19 clinics can't speak for a program that kept 200 going, and one whose summary gives neither a number nor a length
of time explains nothing.

Only one of the two checks runs there. An organization that disappears from one agency's list may have moved to another's, so Quittance
refuses to say who went quiet.

### Adding a third

Any country will do if it publishes its grants with their changes. It needs its own version of the five parts above, and its own
database and datapack: a sealed reason names a program, a department or an organization there and means nothing elsewhere.
Two more whose documentation we have read, but whose files we haven't loaded:

| Country | What it publishes | How well it fits |
|---|---|---|
| Australia | GrantConnect records [each variation as a new entry](https://www.anao.gov.au/work/information/australian-government-grants-reporting) linked to the first award | Both checks should apply. Some awards start at a nominal $1.10, a false alarm that one sealed reason might settle |
| United Kingdom | Grants shared in the [360Giving standard](https://standard.threesixtygiving.org/en/latest/technical/reference/) have a recipient, an amount and dates, but no field for earlier versions | Only the check for organizations that went quiet, unless each release is kept and compared with the last |

## What shared memory changed

These are the figures for Canada.

| | Each auditor alone | With shared reasons |
|---|---|---|
| Leads raised | 1,274 | 1,240 |
| Leads explained | 0 | 34 |
| of the 102 the investigator read | 0 | 22 |
| of the 1,172 it never opened | 0 | **12** |
| Model time to explain one lead | 81 seconds | 22 seconds |
| Model tokens to explain one lead | 2,286 | 379 |

The investigator's 102 leads were chosen by a rule fixed before the run: of the leads that an extension or a new name could explain,
the 40 largest from each check and the largest in every program that had three or more. The first cost is the average for one
investigation, whether or not it found a reason. The second is for a lead explained by a reason that was already sealed.

This measures leads that a published source explains. It doesn't show that the rest are problems.

## What the language model does

[Gemma 4 12B](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf) runs on the same machine, through llama.cpp. There is no
key and no account, and nothing leaves the computer. The agents can't work without it:

| Agent | What it asks the model | What the model never decides |
|---|---|---|
| Investigator | What should I search for? Does this note say the program was extended? What else might this organization be called? Is this later name the same one? Did the department write other names this way? | Whether the quote is real, whether the note names the program, whether the new name is in the records |
| Sealer | How could this reason be wrong? | Whether the source holds the sentence. It opens the source itself |
| Second auditor | Does a reason written about another lead make sense for mine? | Whether the reason still holds on the records |

Run with `--without-model`, the same audit raises 1,274 leads and explains none. The checks still work. Nothing reads the notes,
nothing thinks of another name, and no reason is ever written. The figures are in
[`results/2026-12-27.without-model.json`](results/2026-12-27.without-model.json).

Two days earlier another AI model, with a web browser and no part in this build's rules, wrote reasons for 79 of the
largest leads. On the 53 leads both have looked at, both explain 18, only the earlier reasons explain 18, and 17 stay open either way.
The agents miss more because they can read only the notes in their library and the grant records, not the web. The earlier reasons
were not checked by an auditor either.

## How it fits together

```mermaid
flowchart LR
  file[a country's grants file] --> pg[(Postgres)]
  pg -->|fixed checks| a1[First auditor]
  a1 -->|raises leads| meko[(Meko)]
  notes[7,686 government notes] --> library[(Meko, a library of its own)]
  meko -->|leads| inv[Investigator]
  library -->|passages| inv
  pg -->|later names| inv
  inv -->|a reason, private to it| seal[Sealer]
  library -->|the same passage| seal
  seal -->|sealed reasons| meko
  meko -->|sealed reasons| inv
  meko -->|reasons that might fit| a2[Second auditor]
  pg -->|the same checks| a2
  a2 -->|raises or leaves alone| meko
  meko -->|traces| pages[Pages, report and replay]
```

| What happens | Where Meko keeps it |
|---|---|
| 7,686 Question Period notes are put on the shelf | documents in the knowledge base of a separate datapack |
| An agent opens a case. The same run and lead always open the same one, so a stopped run can carry on | conversation, with its run and session |
| It keeps the lead, its rows and its query. The investigator also keeps every question it put to the model, word for word | artifact |
| It answers, and keeps every search, test and thought behind the answer with its time | a turn, with its plan, reasoning and steps |
| The investigator writes a reason | memory of its own, marked as proposed |
| The sealer seals it | memory promoted to the shared knowledge base |
| Any agent looks for a reason that might fit | knowledge base search. Only sealed reasons count, and an agent can't seal its own |

The investigator asks shared memory before it thinks, so a reason sealed for one lead saves the work on the next.

### The learning loop

Meko calls its context self-learning. Here each run teaches the next one, and every turn of the loop is a call to Meko:

1. **Remember.** Every case, search, test and thought is kept as a decision trace.
2. **Learn.** The investigator turns one worked-out lead into a short rule with its source, and proposes it with `memory_add`. It is
   private to the investigator for now.
3. **Check.** The sealer opens the source and looks for what is wrong. It refused 3 of 13.
4. **Share.** What survives is promoted with `memory_promote` into the datapack's knowledge, where every agent's search finds it.
5. **Use.** The next agent tests the rule on its own lead. The 10 sealed reasons saved the investigator 10 of its own investigations in
   the same run, and explained 12 leads it never opened.
6. **Unlearn.** A reason that turns out to be wrong is withdrawn the same way it was shared, and the traces find what rested on it.

### How Postgres and Meko work together

Postgres holds what was published. Meko holds what the agents asked, decided and learned. No decision uses only one of them:

1. The check runs in Postgres and returns a lead. Its rows and the query that found them go into the lead's case in Meko.
2. The agent searches Meko for a sealed reason. What comes back is text to read and a rule to test, and it isn't believed yet.
3. The rule is tested on this lead's own records from Postgres. A reason that fails there can't be used, however well it matched.
4. The result goes back into the case, as a step with its time, so the same test can be repeated from the trace.

In the final run the agents tested a reason on the records 2,920 times and searched shared memory 2,650 times.
The code is short: [`memory.py`](quittance/memory.py) is everything that talks to Meko, and
[`agents.py`](quittance/agents.py) is where the two meet.

## A sealed reason is never taken on trust

Each time a reason is used, it has to hold in the records:

- **The organization carries on under another name.** The other name must have been funded since.
- **The department changed how it writes names.** The newer spelling must appear in the same department, recently.
- **The program extends agreements it already has.** The end date must have moved, with about the same amount per year. An
  agreement that pays more than one and a half times as much per year is still raised, whatever a note says.

Then the model is asked whether the reason makes sense for this lead. If a reason turns out to be wrong it is withdrawn, and the
traces say which decisions rested on it, so only those are made again.

In a separate copy of the audit, the reason that explained the most was withdrawn. The traces named the 9 decisions that rested on it.
Only those were made again, and all 9 came back as open leads. Each one's steps, before and after, are in
[`results/2026-12-27.drill.json`](results/2026-12-27.drill.json).

## How well it was measured

All of this is counted from what the agents kept in Meko, in [`results/2026-12-27.json`](results/2026-12-27.json) and
[`results/2026-12-27.traces.jsonl`](results/2026-12-27.traces.jsonl), one case to a line.

- **Replay.** Each of the second auditor's 1,274 decisions was made again by following its recorded steps, with every test repeated on
  the records. 1,274 came out the same. The model's answers are taken from the trace, not asked again.
- **Search.** The reason that held was the first result for all 34 explained leads. Afterwards every open
  lead was tested against every sealed reason, not only the ones its search returned. It had missed none.
- **Checks on the model.** 14 quotes were looked up in their source and 3 didn't hold up. The sealer refused 3 of 13 reasons. In
  this run the second auditor agreed with the records every time. In an earlier try it kept two leads open that the records alone
  would have let go.
- **Stopped halfway.** The run was stopped on purpose and started again. It read the finished cases back from their traces and
  carried on.
- **Answers used twice.** After each try, every sealed reason was read again by the AI model that helped write this code. It found two
  resting on the wrong source and one short name that could mean two bodies, so three checks were added and the run was repeated.
  Questions already answered word for word were not asked again. Each reused answer is marked `kept` in its trace, and the times given are what it first took.
- **Repeated from the start.** The whole audit was run again in an empty datapack. It explained the same 34 leads. Meko's search doesn't
  order passages in exactly the same way each time, so 18 of its 504 questions were new and went to the model. One program's reason was
  written from a different note, and the sealer refused a fourth reason the first run never wrote. Both lists are in
  [`results/2026-12-27.repeat.json`](results/2026-12-27.repeat.json).

## Run all of it

You need Python 3.11, Postgres 16, Meko and 10 GB of memory. The grants file is about 2 GB, and the model 7 GB.

    pip install -e '.[model]'
    python -m quittance.fetch data/grants.csv                      # about ten minutes
    python -m quittance.load data/grants.csv --db "$DATABASE_URL"
    python -m quittance.library data/notes                         # fetches the notes and prints MEKO_LIBRARY_ID
    curl -L -o gemma.gguf https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf/resolve/29d097773436b69ff9feafd636ab4cf873786537/gemma-4-12b-it-qat-q4_0.gguf
    echo "93567e57a8fe10b23569b9d9ec38cd005deedf71e29477c421a4b83f418a538b  gemma.gguf" | sha256sum -c

    export QUITTANCE_MODEL=gemma.gguf MEKO_DATAPACK_ID=... MEKO_LIBRARY_ID=...
    python -m quittance.run dec-27                                 # stop it at any point and run it again
    python -m quittance.report dec-27 results/2026-12-27.json
    python -m quittance.site results/2026-12-27.json site

The United States audit is the same commands with `QUITTANCE_COUNTRY=us`, a database and a datapack of its own, and two other downloads:

    export QUITTANCE_COUNTRY=us
    python -m quittance.usaspending data/us/grants.csv             # reads 1.8 GB, keeps 340 MB
    python -m quittance.load data/us/grants.csv --db "$DATABASE_URL" --only "one agency"
    python -m quittance.library data/us/notices
    python -m quittance.run us-dec-29 --notes data/us/notices
    python -m quittance.report us-dec-29 results/us-2026-12-29.json
    python -m quittance.site results/us-2026-12-29.json site/us

Canada's run asked the model 519 questions, 146 minutes of thinking on four ordinary processor cores. To repeat it
without the model, set `QUITTANCE_ANSWERS=results/2026-12-27.answers.jsonl` instead of `QUITTANCE_MODEL`. A question that isn't
in that file is never guessed at, and a lead that needs one stays open. Run that way, it explained the same 34.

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

AI agents wrote and sealed every reason here. No real auditor has checked them. The reasons in
[`review/`](review/2026-12-25.json) were written two days earlier by another AI model with a web browser. They are kept only as
something to compare the agents with, and the agents never see them.

## The name

A quittance is an old word for a release from a debt, and for the receipt that proves it. The medieval Exchequer cut each payment
across a hazel stick and split it down its length. When the two halves met and the notches ran true, the account was settled.
The sticks here are cut to the lead's real value on the Exchequer's scale of widths.

## Tests

    pip install -e '.[test]'
    TEST_DATABASE_URL=postgresql://localhost/a_scratch_database pytest

The tests drop and recreate a schema named `grants` in that database. Their rows are made up.

## Licence

The code is under [Apache 2.0](LICENSE). The grant records and the typeface keep their own licences, listed in [NOTICE.md](NOTICE.md).
