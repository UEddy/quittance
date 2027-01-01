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

## What it found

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

Three of the 73 are only partly explained. [What it took to add a country](docs/countries.md) says which and why.

### A second look

Meko holds every lead an audit left open, so the agents can come back to them. On 1 January 2027 they took up the 1,240 open leads in Canada
where the first audit had stopped, with every sealed reason already on the shelf.

| What they tried | Leads read | Explained |
|---|---|---|
| Reading leads that nobody had opened | 228 | 19 |
| A new source, the government's lists of charities | 6 | 2 |

The Canadian Association for Community Living seems to disappear from the records. The lists of charities show that its number now belongs to
Inclusion Canada, which is still funded. No search of the grant records had found that.

216 organizations seemed to disappear. 37 of them never did, and they hold 45% of the money in question.

That makes **55 of the 1,274 leads**. Everywhere else, a figure of 34 is the first audit's, and so are the figures in the demo video. Federal
budgets were tried as a source too. They explained none of the 44 leads they could have been about, so they aren't used.

### What sharing saves

These are the figures for Canada's first audit.

| | Each auditor alone | With shared reasons |
|---|---|---|
| Leads raised | 1,274 | 1,240 |
| Leads explained | 0 | 34 |
| of the 102 the investigator read | 0 | 22 |
| of the 1,172 it never opened | 0 | **12** |
| Model time to explain one lead | 81 seconds | 22 seconds |
| Model tokens to explain one lead | 2,286 | 379 |

Both costs are added up from the kept traces, and anyone can do it again:

    quittance cost results/2026-12-27.json

How the leads were chosen, and every check made on the result, is in [How it was measured](docs/measurements.md).

## Who it's for, and the business behind it

- **Audit offices and internal auditors**, who have to show why a flagged payment was dropped, not only that it was.
- **Departments and foundations that give grants**, who want to know what an auditor will ask before the auditor asks it.
- **Journalists and watchdog groups**, who work from the same public files with far fewer people.

It isn't for deciding that somebody did wrong. It clears what a published source can explain, and leaves the rest to a person.

**What an office would pay for is the investigation it doesn't have to repeat.** Working out one lead took the model 81 seconds. Using a reason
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
their own rules and sources. Reasons explain 55 of 1,274 leads in Canada and 73 of 1,382 in the United States, about 4% and 5%.
Raising that share is the first job. Most of what is left are agreements that grew, and no source tried so far says why.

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
half a minute here. To audit all 1,383,317 rows, see [Run all of it](docs/running.md).

## How it works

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

### The learning loop

Meko calls its context self-learning. Here each run teaches the next one, and every turn of the loop is a call to Meko:

1. **Remember.** Every case, search, test and thought is kept as a decision trace.
2. **Learn.** The investigator turns one worked-out lead into a short rule with its source, and proposes it with `memory_add`. It is
   private to the investigator for now.
3. **Check.** The sealer opens the source and looks for what is wrong. It refused 3 of 13.
4. **Share.** What survives is promoted with `memory_promote` into the datapack's knowledge, where every agent's search finds it.
5. **Use.** The next agent tests the rule on its own lead. The 10 sealed reasons saved the investigator 10 of its own investigations in
   the same run, and explained 12 leads it never opened.
6. **Come back.** A later run finds the leads still open in Meko, and which of them nobody has read. The second look explained 21 more.
7. **Unlearn.** A reason that turns out to be wrong is withdrawn the same way it was shared, and the traces find what rested on it.

### How Postgres and Meko work together

Postgres holds what was published. Meko holds what the agents asked, decided and learned. No decision uses only one of them:

1. The check runs in Postgres and returns a lead. Its rows and the query that found them go into the lead's case in Meko.
2. The agent searches Meko for a sealed reason. What comes back is text to read and a rule to test, and it isn't believed yet.
3. The rule is tested on this lead's own records from Postgres. A reason that fails there can't be used, however well it matched.
4. The result goes back into the case, as a step with its time, so the same test can be repeated from the trace.

In the final run the agents tested a reason on the records 2,920 times and searched shared memory 2,650 times.
The two meet in [`agents.py`](quittance/agents.py).

### Where each thing is kept in Meko

| What happens | Part of Meko | The call |
|---|---|---|
| The sources are put on the shelf, in a datapack of their own | Knowledge base documents | `knowledgebase_upload_file` |
| An agent opens a case. The same run and lead always open the same one, so a stopped run can carry on | Conversation, with its run and session | `conversation_create` |
| It keeps the lead, its rows and its query. The investigator also keeps every question it put to the model, word for word | Artifact | `artifact_put` |
| It answers, and keeps its plan, its reasoning and every search, test and thought with its time | Decision trace, on the conversation's turn | `conversation_add_message` |
| The investigator writes a reason, and only it can see it | Memory, marked as proposed | `memory_add` |
| The sealer seals it, and every agent can find it | Memory promoted to shared knowledge | `memory_promote` |
| Any agent looks for a reason that might fit | Knowledge base search. Only sealed reasons count | `knowledgebase_search` |

The calls are in [`memory.py`](quittance/memory.py), and [`library.py`](quittance/library.py) fills the shelf.

### What the language model does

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

### A sealed reason is never taken on trust

Each time a reason is used, it has to hold in the records:

- **The organization carries on under another name.** The other name must have been funded since.
- **The department changed how it writes names.** The newer spelling must appear in the same department, recently.
- **The program extends agreements it already has.** The end date must have moved, with about the same amount per year. An
  agreement that pays more than one and a half times as much per year is still raised, whatever a note says.

Then the model is asked whether the reason makes sense for this lead. If a reason turns out to be wrong it is withdrawn, and the
traces say which decisions rested on it, so only those are made again.

### Explain it, replay it, resume it, take it back

| To | Run | What happened here |
|---|---|---|
| Read how one decision was made | `quittance explain results/2026-12-27.json d7ee13cc7e1a` | Needs no database, no Meko and no model |
| Follow its recorded steps again | `quittance replay dec-27 d7ee13cc7e1a` | 1,274 of 1,274 decisions came out the same |
| Carry on after a stop | The same line that started the run | Stopped on purpose, it read 1,347 finished cases back from their traces and decided nothing twice |
| Withdraw a wrong reason | `quittance recall dec-27 QUITTANCE --because "..."` | In a separate copy, the 9 decisions that rested on it were made again, and all 9 came back as open leads |

Each of the 9, before and after, is in [`results/2026-12-27.drill.json`](results/2026-12-27.drill.json).

## Other countries

Any country will do if it publishes its grants with their changes. Canada came first because its file is free, holds every amendment beside the
original, and comes with public notes that explain its programs. The United States came second. It needed its own loader, reading of the
records, check, sources and wording. The shared memory, the model, the traces and the replay stayed the same files.

[Two countries, and how to add a third](docs/countries.md) has the whole list, with Australia and the United Kingdom looked at next.

## Where to look in the code

About 3,800 lines of Python and 400 of SQL. Each file opens with what it is for.

| To see | Read |
|---|---|
| One audit from start to finish, and how a stopped one carries on | [`run.py`](quittance/run.py) |
| The auditors and the sealer | [`agents.py`](quittance/agents.py) |
| The investigator | [`investigate.py`](quittance/investigate.py) |
| How it looks into an agreement that grew, and a name that stopped | [`grew.py`](quittance/grew.py), [`moved.py`](quittance/moved.py) |
| How a second look adds to the audit before it | [`later.py`](quittance/later.py), [`register.py`](quittance/register.py) |
| What a reason is, and how it is tested on the records | [`reasons.py`](quittance/reasons.py) |
| Everything that talks to Meko | [`memory.py`](quittance/memory.py) |
| What is kept of each decision, and how it is replayed | [`trace.py`](quittance/trace.py) |
| What a lead costs with and without a sealed reason | [`cost.py`](quittance/cost.py) |
| The fixed checks | [`checks.py`](quittance/checks.py), [`sql/`](sql) |
| What belongs to one country | [`country.py`](quittance/country.py) and the files it names |
| The audit report and the website | [`report.py`](quittance/report.py), [`site.py`](quittance/site.py) |

    pip install -e '.[test]'
    TEST_DATABASE_URL=postgresql://localhost/a_scratch_database pytest      # needs Postgres. The model and Meko have stand-ins

The same tests run on every push. They drop and recreate a schema named `grants` in that database, and their rows are made up.

## What it can't tell you

Whether a contract was competed, whether organizations share directors, whether money came back around, and whether a
project delivered. The file holds nothing that could settle these, so Quittance refuses them.

AI agents wrote and sealed every reason here. No real auditor has checked them. The reasons in
[`review/`](review/2026-12-25.json) were written two days earlier by another AI model with a web browser. They are kept only as
something to compare the agents with, and the agents never see them.

## The name

A quittance is an old word for a release from a debt, and for the receipt that proves it. The medieval Exchequer cut each payment
across a hazel stick and split it down its length. When the two halves met and the notches ran true, the account was settled.
The sticks here are cut to the lead's real value on the Exchequer's scale of widths.

## Licence

The code is under [Apache 2.0](LICENSE). The grant records and the typeface keep their own licences, listed in [NOTICE.md](NOTICE.md).
