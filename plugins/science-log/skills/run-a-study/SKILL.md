---
name: run-a-study
title: Run a study
description: Use when running an analysis, measurement, simulation or comparison to answer a question, even in a single run. Also use when resuming a study, checking its results, correcting a reading, reconciling conflicts or writing the conclusion. Not needed for browsing files, setting up tools or answering from existing knowledge.
keywords:
- method
- study
- hypotheses
- evidence
- checks
- conflicts
---

# Run a study

The Science log lets the person follow a claim back to the calls that produced it.
Recording the work as it happens shows what you knew when you made each decision.
What matters is what you learned and how far it can be trusted, not the steps it
took to set up the tools.

## The shape of a study

`log_entry` writes an entry. Its description lists the fields and links for each kind:

- **question**: what the person asked, and its scope. A limit they set on what the
  study may spend is its `budget`.
- **hypothesis**: one possible answer, with the result that would show it wrong
  (`refuting_prediction`). Separate hypotheses let the reader weigh alternatives.
  An unsettled assumption the answer depends on is worth testing the same way.
- **check**: something that has to hold for the result to be trusted or accepted,
  written down before the run that decides it (more below).
- **experiment**: how a hypothesis will be tested, and how many runs it needs
  (`sample_size`: the number of independent runs, such as repeats, settings or
  specimens; one run over one specimen is 1, however many slices, rows or files it reads).
- **observation**: one run and what came back, citing the calls that produced it.
- **evidence**: what one or more observations mean for a hypothesis (`supports` or
  `refutes`), and how strong that is.
- **conclusion**: the answer, each claim citing the entries it rests on.

Looking at the inputs can help frame the question. Recording the possible answers,
checks and experiment before the run shows that the results didn't decide what
would count. For work already under way, `query_log` reads the study across branches.
`list_studies` finds earlier studies a new question can link to with `builds_on`.

## Checks

The `role` depends on the question. An `objective` is a target the person asked the
result to reach. An `evidence` check asks whether the result can be trusted, for
example by comparing with a known answer or an independent method. A study without
a target can rely entirely on evidence checks.

`method` says what decides the check and which field of its output holds the verdict.
`basis` says where the criterion and its numbers came from (the person, the approved
plan, a specification, a paper, an instrument's stated precision, a pilot run). A
threshold with no source can't be defended later. When the approved plan has an
acceptance checklist, `plan_item: n` makes line n the check's statement.

The observation's `check` link and `outcome: {call, field}` go together. The log
copies the verdict from the cited output: true or false, `pass`, `fail` or
`inconclusive`. For raw numbers, a calculation can return the verdict alongside
the values. An exit code works only when it answers the check itself.

**Did the result miss the criterion, or did the read stop short?** A measured
miss is a `fail`. A partial read gives no verdict yet. Finishing the read or
checking another source for the same run can supply the missing evidence.
It's still the same run, not a repeat or a conflict. If the assessment itself
finishes but can't decide, its `inconclusive` verdict says that.

Changing the criterion is different from correcting a reading. A new check that
`supersedes` the old one preserves what was agreed before seeing the result.

## Runs and what they show

A record of only the runs that worked overstates the result. Each run, including
a pilot or a failure, gets its own observation. When there's no verdict yet, the
observation can describe what came back without a `check` link or `outcome`.
Linking a run to its experiment as you start it (`link` experiment `ran` its
`call:` reference) is what shows the experiment running until the run ends; other
calls, such as reading inputs or a submit that sent no job, aren't its runs.

- `from_calls` cites the calls behind it (every tool result carries its `call:`
  reference).
- `measurements` hold the values, each with its `unit` and the `conditions` it was
  taken under (settings, seed, input, repeat). A value a tool returned should name its
  `source: {call, field}` rather than be retyped, so it can be traced and isn't
  mistyped.
- `cost` records what the run spent when the question has a budget.

Evidence interprets observations. `export_measurements` writes the logged values
to a data file for analysis. Citing the calculation as `analysis_call` lets the
reader trace the result. A sample too small to separate two hypotheses is a
reason to call the `strength` inconclusive.

How many runs a claim needs depends on the claim. Saying one approach beats another
needs both run under the same conditions, often enough that the difference stands out
from run-to-run spread. A claim about a trend needs measurements across its range.
When the sample is too large for one conversation, hand batches to children or
workflow steps (see `coordinate-scientific-work`); each logs its own observations.

## Corrections and disagreements

If the complete output shows you logged a wrong verdict, record the corrected
observation against the same check, citing that output. Then
`set_status(old_observation_id, "superseded", reason)` keeps the mistake visible
without counting it as another result. The reason names the correction and what
was misread. A later run passing doesn't undo a real failure: both count, so
`mixed` can be the right result.

When comparable results disagree beyond their uncertainty, a `conflict` links them
with `between`. While the difference is unexplained, leave it open and say how it
limits the answer. If later evidence reconciles the results, use
`set_status(conflict_id, "resolved", reason)` with the evidence and why it explains
the difference. Describing a resolution doesn't change the status, and resolving
a conflict doesn't change the check's outcomes.

## When the course changes

- **A surprise.** A new explanation for an unexpected result is a hypothesis,
  linked with `arises_from` to what prompted it. Its own experiment can test it
  before the answer relies on it.
- **A different question.** When the question itself turns out to be the wrong one, a
  new question linked with `reframes`, plus a `reframe` entry giving the reason,
  records the change. The conclusion answers the question the study ended with.
- **Stopping early.** `set_status` can mark a dropped experiment `abandoned` with
  the reason, so the reader can tell it apart from a completed experiment. A method
  the person wants kept for later is `deferred`, so it reads as postponed, not forgotten.

## The conclusion

Before answering, compare the checks and open conflicts in `query_log` with the
observations behind them. A failed evidence check limits what you can claim.
Each active check in scope needs an outcome, and each objective needs a claim
citing a passing observation. If a check can't be completed, `set_status` with
`waived` asks the person to waive it. When no evidence check gave a pass or fail,
the log needs `unvalidated` to explain what couldn't be checked and why. That
explanation doesn't waive an open check.

The `conclusion` answers the question in the log. Each claim cites its entries,
and a number cites its analysis call. `relation` says whether the answer addresses
the question, refutes its premise or replaces an earlier conclusion. `confidence`
and `caveats` explain how sure you are, including what the method can't detect or
what lies outside the range studied.

An accepted conclusion's `not_closed` lists undecided questions and hypotheses,
not conflicts. `set_status` records the decision and why: a question `answered`,
a hypothesis `supported`, `refuted` or `superseded`. Reading back with `query_log`
shows whether the record matches the answer. A saved report is separate: the
person can choose **Write report** in the Science log to create it from the record.

For a comparison or trend, a chart can make the evidence easier to see. A dashboard
built with `create-dashboard` attaches as a `view` entry. Its charts can read
`study://<study>/measurements`, `/entries` or `/checks` and update as entries arrive.
The study id is the root question's id.
