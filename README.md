![Quittance](web/share.png)

Quittance audits public money with agents that remember. A fixed check raises a lead in Canada's published grants. An AI
investigator reads government notes and later records to find out whether there is an ordinary explanation. A second agent
tries to fault the reason, and seals it in [Meko](https://github.com/yugabyte/meko) if it can't. Every auditor after that can
use the reason, once it has tested it on its own lead.

A lead is something to look into. It is never a claim of wrongdoing.

**[Follow one decision from start to finish](https://quittance-liard.vercel.app/follow.html)** · [All the leads](https://quittance-liard.vercel.app/) ·
[The audit report](https://quittance-liard.vercel.app/report.html)

Canada is the example here, because it publishes every grant with its amendments. The idea works for any country that publishes its
grants in that much detail. The code isn't ready for another one yet: the loader, the checks and the library of notes are written for
Canada's file, so a new country needs its own loading, adjusted checks and its own sources. The shared memory stays as it is. Agents
propose, seal, reuse and withdraw reasons the same way wherever the records come from.

![The front page: a question and its answer are the two halves of one tally stick](brand/front-page.png)

## What shared memory changed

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
  file[Canada's grants file] --> pg[(Postgres)]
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

## Try it in a few minutes

The sample holds 957 real rows and the notes that go with them. The model's answers are kept in a file, so this needs Postgres and Meko
but no model:

    pip install -e .
    export DATABASE_URL=postgresql://localhost/a_new_database
    export MEKO_TOKEN=$(meko token)
    sh sample/run.sh

It raises the leads, investigates them, seals the reasons, audits again and prints what changed.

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

The run asked the model 519 questions, 146 minutes of thinking on four ordinary processor cores. To repeat it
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
