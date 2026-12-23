# Science-log skill audit (2026-12)

Scope: the `science-log` plugin at marketplace develop `70133ab6` (science-log 1.4.28,
unchanged since `7cdfa414`), the text it puts in front of the model, the skills it sends
the model to, and the clio-agent server code it drives. The question was whether the
skill is general guidance for any science study, or hardcoded to the cases it was
tuned on.

Short answer: there are no porosity, titanium, CT or facility words in science-log
itself. The hardcoding is of a different kind. The text was grown by patching one
observed failure at a time, so it is long, repeats itself in up to six places, reads as
rules, leans on internal field names the model must guess at, and is shaped around two
earlier cases (a target-tuning search and a multi-branch hypothesis study). A plain
measurement question ("how much X is in this sample?") gets the full branched-study
machinery pushed at it.

## What the model sees

| Piece | When it fires | Size |
|---|---|---|
| `prompt/method.md` | every turn the log tools are on | 0.7 KB |
| `prompt/practice.md` | every turn the log tools are on | 0.7 KB |
| `injections/study-turn-start.md` | start of every root turn | 1.5 KB |
| `injections/after-run-a-study.md` | every `load_skill` of run-a-study before approval | 1.1 KB |
| `injections/after-plan-enter.md` | every `plan_enter` | 1.4 KB |
| `injections/after-plan-update.md` | every `plan_update` in draft | 0.8 KB |
| `injections/study-not-opened.md` | end of every turn without a `log_entry` call | 0.7 KB |
| `skills/run-a-study/SKILL.md` | on load | 21 KB |
| `hooks/study_recorded.py` | stop hook, calls the server's `stop_decision` | code |

The skill also routes to `planning` (clio-agent core), `experimental-design`
(scientific-method), `size-a-run` and `use-relay` (clio-relay), `create-dashboard` and
`review-visual-presentation` (visuals).

## Findings

### 1. Triggers and descriptions

- **T1. The plugin description is a list of internal nouns.** "typed, linked log entries,
  with sources read from the recorded calls, measurements as data, and the run-a-study
  method" doesn't say what it is for or when to use it.
- **T2. The skill description says what it covers but not when it doesn't apply.** Work
  that runs nothing on data (explaining, literature, writing code) needs no study.
  That boundary appears only in an injection.
- **T3. `after-run-a-study` fires on every load of the skill.** In the baseline take
  (GPT-6.3 Astra, old skill) the model called `load_skill` 35 times in its first five
  minutes, and this injection was attached about ten times. It restates the skill the
  model has just loaded.
- **T4. `study-turn-start` fires at the start of every root turn on a science agent,**
  including greetings and turns where the study is not in play. Its pre-plan branch is a
  single 120-word sentence naming eight tools and two internal fields.
- **T5. `study-not-opened` fires at the end of every turn that didn't call `log_entry`,**
  with no test for whether anything was run. It duplicates, less carefully, the
  server's own stop hook (`finish_state.study_not_opened_message`), which does test for
  mutating, non-read-only calls. A planning-only turn gets told it has failed to open a
  study.

### 2. Repetition (one idea, many places)

| Idea | Places it is stated |
|---|---|
| Software and scheduler plumbing stay out of the log | skill (twice), after-plan-enter, after-run-a-study, after-plan-update, study-turn-start, factorio `practice.md` |
| `size-a-run` decides when checks and pilots run | skill, method.md, practice.md, after-plan-enter, after-run-a-study |
| Frame hypotheses and checks in Plan Mode first | skill, method.md, practice.md, study-turn-start, after-run-a-study |
| Checks before runs keep `declared_after_run` false | skill (three times), after-plan-enter, experimental-design |
| `plan_item` copies a checklist line | skill, after-plan-update, study-turn-start, planning (core) |
| Separable hypotheses run on isolated `run_workflow` branches | skill (twice), method.md, after-plan-enter |

The plumbing rule is the clearest sign of patching: one model once logged a wrapper
script as a hypothesis, and the fix was a sentence added to every surface.

### 3. Shaped on earlier cases

- **C1. Target-tuning case.** "finding settings whose output hits `T ± D`", "a textbook
  scaling guess missing the target", "an initial candidate that misses an `objective`
  check (`fail`) and a subsequent confirmation run on fresh readings after tuning
  (`pass`)", and "tuning on one sample and confirming on another" all describe one
  calibration or search study. They take up much of the Observations section, though
  most studies have no target.
- **C2. Multi-branch hypothesis case.** "one step per hypothesis with target `self`, a
  merge step after them, and `review` named in `editors`", "fork with a note naming it",
  "the merge waits on it". This is the workflow recipe of one branched study, and it
  takes more text than the small case, which is the common one. after-plan-enter
  repeats it at every `plan_enter`: "`isolate: true`, `target: "self"`, and `merge`".
- **C3. Simulation case.** practice.md: "an open simulation or regime search leaves
  equations, scaling, seed conditions … unstated". The bench-versus-simulation contrast
  fits one pair of earlier cases. It isn't a general rule for when to plan.
- **C4. Paper-reproduction case.** "a number written without a unit, which of two files is
  the reference": every unstated assumption becomes a `hypothesis` with its own status.
  That suits auditing a paper. For a measurement it turns routine choices into log
  entries.
- **C5. Measurement prompt.** The role section gives "how much X is in Y?" as its first
  example. That is the porosity prompt with the nouns removed, added so the role rule
  would come out right on that case.
- **C6. Signal-detection case.** experimental-design: "a blank, baseline or
  opposite-polarity noise control". Opposite polarity is specific to one kind of signal
  measurement.

### 4. Rule wording and fixed recipes

- "Opening a study before the first run puts four entries on record **in order**" gives a
  fixed four-entry recipe before any run. It is the most rule-like line in the skill.
  For a measurement whose method isn't settled until the data has been looked at, the
  model has to invent checks before seeing the data.
- "Every number in a criterion comes from one of those sources", "Checks are kept as
  written", "Before a Conclusion can stand, every open check … needs a recorded outcome",
  "A comparison shows as a chart … not as prose alone", "never code-packaging": these
  are rules without reasons. Several of them restate gates the server already enforces
  (see 6).
- "Only scientific, physical, or measurement claims belong…", "software setup … stays
  out": negative rules added after one failure.
- `role` gets a paragraph of judgement calls about `objective` versus `evidence`, with
  three carve-outs. The plain distinction (did the person set a target?) fits in one
  sentence.

### 5. Jargon the model has to guess

- `approved_in_plan` (study-turn-start) is not a field the model can set or read.
- "Verdict" (after-plan-enter, capitalised) is undefined.
- "standing", "set aside", `not_closed`, `declared_after_run`, `changed_after_outcome`
  are server terms used without explanation.
- The `outcome.field` path grammar (`value`, `value.<key>`, `stdout.<key>`,
  `exit_code`) is explained in two places with different examples.
- The `kind` names (`invariant`, `convergence`, `known_case`, `independent_route`,
  `held_out`, `reference`) are listed as a taxonomy. They are useful prompts for
  thinking, but the model has to guess which one its check is.
- Workflow internals (`target: "self"`, `editors: ["review"]`, `merge`, `fork`) belong to
  the workflow tool's own description, not to a science guide.

### 6. What the server already enforces (the skill need not say it as a rule)

From `src/clio_agent/gact/science_log/` in clio-agent:

- Entry types, required fields, allowed links and link counts are checked by Pydantic
  models with extra fields forbidden (`entries.py` L33-57, L78-229, L356-399). A wrong
  write comes back with a plain error that names the missing field or link.
- A check's state is derived from the outcomes of observations linked to it. An outcome
  is copied from the named field of a cited call (`checks.py` L106-136), never from
  prose.
- `declared_after_run` is computed from call timestamps (`checks.py` L155-158). It is
  recorded, not refused.
- A conclusion is refused while an open check has no outcome, or while an objective
  check has no cited passing run, unless `unvalidated` is given (`checks.py` L250-300).
- Waiving a check, or changing one that already has an outcome, asks the person
  (`tools.py` L69-87, L136-157).
- The stop hook (`finish_state.stop_decision`) holds a turn in four cases:
  - empirical calls in a science turn with no study open;
  - entries left undecided after a conclusion;
  - an unconcluded study after empirical work;
  - empirical work after the study's last entry.

  Read-only calls, plan, view and task-wait calls don't count as empirical.

So the skill can explain why these things matter. It doesn't need to issue them as
commands, and the `study-not-opened` injection is redundant with the hook.

### 7. Hardcoding in the server (clio-agent)

- `finish_state._is_dedicated_science_turn` decides "science turn" from a hardcoded set
  of agent ids, `{"", "main", "standard", "clio/standard"}`: any other agent counts as
  science. A capability check would be more general, since session `conversation_mode`
  already exists and is checked just above. Small and low risk, but it changes behaviour
  for every non-standard agent. Noted, not changed.
- `NON_EMPIRICAL_TOOLS` is a hardcoded list of tool names, used alongside the tool
  read-only facts. It works, but a new viewing or waiting tool will count as "empirical"
  until someone adds it. Noted.
- `NAMED_TOOLS = 8` only limits how many tool names a hold message lists. Fine.
- No prose keyword matching decides anything. Outcomes come from named call fields.

### 8. Pulled-in skills

- `experimental-design` (scientific-method, L0): mostly good. Its science-log paragraph
  repeats the role rule and uses "opposite-polarity" (C6).
- `planning` (clio-agent core): general and good. Its "Close it" paragraph on
  `plan_item` is the right single place for that idea.
- `size-a-run` (clio-relay): 22 KB. "Aurora" and "about 24 hours" are facility
  specifics. Its "Checks wait on the run, not the run on them" uses "check" for
  validation runs, while science-log uses "check" for a criterion written before runs.
  The same word means two different things, and the model has to work out which.
  Relay is pinned and released separately, so it is noted here, not changed.
- `use-relay`: "A site the person names that `describe` does not list is one they add
  on the Compute page; relay's tools do not add, edit or remove sites." The baseline
  take shows the effect. With no site configured, Astra called `relay_describe` again
  and again instead of telling the person to add the site. Not science-log's problem;
  it is recorded as a take finding.
- `factorio/prompt/practice.md` repeats the plumbing rule.

## What to change

1. Triggers first:
   - rewrite the plugin and skill descriptions in plain words, saying when a study is
     and isn't needed;
   - delete `study-not-opened`, since the server hook covers it better;
   - delete `after-run-a-study` and `after-plan-update`, which repeat the skill and
     `planning`;
   - cut `study-turn-start` to one sentence for an active study;
   - cut `after-plan-enter` to one short pointer.
2. Remove:
   - the case-shaped passages (C1-C6);
   - the repeated plumbing and size-a-run sentences;
   - the four-entries-in-order recipe;
   - workflow internals;
   - undefined jargon (`approved_in_plan`, "Verdict", "standing").
3. Add last, and only where it explains a reason: why checks are written before runs,
   why each run is an observation that cites its calls, why a conclusion cites entries,
   and what the server will refuse and why.
4. Harness candidates: the science-turn agent-id set and the `NON_EMPIRICAL_TOOLS` list
   (noted above). Nothing in the skill has to become a hard rule that the server
   doesn't already enforce.

## What changed (science-log 1.5.0, scientific-method 0.8.3, factorio 0.7.4)

- **Descriptions.** The plugin description says what the log is for, in plain words.
  The skill description says when to use it and when not (reading files, setting up
  software, answering from what is already known).
- **Injections.** Deleted:
  - `study-not-opened`: the server's stop hook already does this, and filters out
    read-only calls.
  - `after-run-a-study` and `after-plan-update`: they repeated the skill and `planning`.
  - `study-turn-start`: no template variable says whether a study exists, so its one
    useful sentence moved into `method.md`.

  `after-plan-enter` is now one sentence: a study's plan becomes its hypotheses and
  checks.
- **Prompt fragments.** `method.md` and `practice.md` became one short `method.md`.
- **run-a-study.** Rewritten from 21 KB to 9 KB:
  - Removed: the four-entries recipe, the case-shaped passages (C1-C6), the workflow
    internals, the repeated plumbing and `size-a-run` sentences, and the undefined
    jargon.
  - Each step now says why it exists: checks before runs, observations citing calls,
    every run logged, claims citing entries.
  - It explains what the server refuses and why.
  - Exact field lists are left to the `log_entry` tool description, which the server
    generates from the schema.
- **experimental-design.** "Opposite-polarity" is now a general control where no
  signal can appear. The science-log paragraph is now a pointer to `run-a-study`.
- **factorio practice.md.** The science-log sentence no longer repeats the plumbing
  rule.
- **Lint.** science-log now has `.lint-l3` and a `lint-denylist.txt` with the domains,
  samples and sites the study log was exercised on.
- **Not changed (noted):**
  - The harness's agent-id gate for science turns (`_is_dedicated_science_turn`) and
    the `NON_EMPIRICAL_TOOLS` name list. Both are design choices in the stop hook, not
    bugs; changing them belongs in a separate clio-agent change.
  - `size-a-run`'s other meaning of "check", and the use-relay Compute-page gap. Both
    skills are released separately.
  - `ftetwild/mesh-from-segmentation` and `ct-volumes/pores-to-meshes` cite one
    titanium scan's numbers. They are outside science-log.

## Second round (science-log 1.5.1)

- **run-a-study.** One sentence in the conclusion section: `caveats` also name what the
  method can't see by design (values below what it resolves, cases outside the range
  it looked at), because a reader assumes a result covers everything unless told where
  it stops. Take 2 reported a measured fraction without saying the method had a floor
  and a fixed search range; nothing in the skill asked for that.
- **Harness (clio-agent, separate branch).** The two lists noted above now come from
  declarations: a tool declares itself bookkeeping (log, task, plan, view tools) and a
  science turn is any agent whose resolved plugins carry the science log by its own
  choice, not by a mode default. Answers to `ask_user` now record whether the person
  took the option the asker recommended, so approval of the agent's choice isn't
  reported as the person's choice.

## Reading and reconciling results (science-log 1.5.2)

The guide now covers returning to a study as well as starting one. A partial read
isn't a failed measurement. If a misread already counted, the corrected observation
can supersede it without hiding a genuine failure. Resolving a conflict records
why the results now agree; it doesn't change the outcomes behind a check.

The earlier gate summary needs one correction: `unvalidated` explains missing
validation, not a missing outcome for an active check. A conclusion and a saved
report are separate: the person starts the report from the Science log.