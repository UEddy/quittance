# How it was measured

## What shared memory changed

These are the figures for Canada's first audit.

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

## How well it was measured

All of this is counted from what the agents kept in Meko, in [`results/2026-12-27.json`](../results/2026-12-27.json) and
[`results/2026-12-27.traces.jsonl`](../results/2026-12-27.traces.jsonl), one case to a line.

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
  [`results/2026-12-27.repeat.json`](../results/2026-12-27.repeat.json).
- **Compared with earlier reasons.** Two days earlier another AI model, with a web browser and no part in this build's rules, wrote reasons for 79 of the
  largest leads. On the 53 leads both have looked at, both explain 18, only the earlier reasons explain 18, and 17 stay open either way.
  The agents miss more because they can read only the notes in their library and the grant records, not the web. The earlier reasons
  were not checked by an auditor either.

## The second look

On 1 January 2027 the agents came back to the 1,240 leads left open. They read the list of them, and which had been read before, from the
same datapack in Meko. Nothing the first audit decided was changed, and every check on a reason stayed as it was.

| | Reading unopened leads | The lists of charities |
|---|---|---|
| Open leads read | 228 | 6 |
| Explained | 19 | 2 |
| New reasons sealed, and refused | 19 and 4 | 2 and 0 |
| Decisions replayed, and the same | 1,240 of 1,240 | 200 of 200 |

The 228 were chosen by rule before the run: every organization that stopped appearing and hadn't been looked for, and the largest lead of
every program whose notes nobody had read. All 19 explained are organizations. None of the programs was. The 6 are every open lead about an
organization that the lists of charities show under more than one name.

It was tried first on a copy of the datapack, and then run on the audit itself. Both explained the same 21 leads. The results are beside the
first audit's, in [`results/2026-12-27.names.json`](../results/2026-12-27.names.json) and
[`results/2026-12-27.register.json`](../results/2026-12-27.register.json), each with its traces.

Two ideas were tried and dropped:

- **Federal budgets.** 1,707 measures were read. 44 leads fitted one by program and by date. The investigator found that none of them
  explained the lead it was read for, only that the program had been given money.
- **The program ended.** A program that stops would explain why an organization stops appearing. Once later money from any other
  department was counted, this held for no lead at all.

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
