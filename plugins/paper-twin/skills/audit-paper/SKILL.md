---
name: audit-paper
title: Audit a paper
description: Audit a paper's mathematics, internal agreement, deposited data and reference list through declared checks and reproducible scripts - alongside a twin, alone on one paper, or across a set of papers.
keywords:
- paper-twin
- audit
- verification
- references
- science-log
---

# Audit a paper

An audit tests whether a paper's mathematics follows, its numbers agree with one
another, its deposited source data match its text and plots, and its reference list
matches the published record. Every test is declared as a check before it runs, and
every finding reports only what a test showed (or marks itself clearly as a reading).

## Ways to run

- **Alongside a twin**: `build-paper-twin` runs the audit as a second hypothesis under
  the twin's root question and shows its results in the app's Findings and Guide views.
- **Alone on one paper**: when asked only to check a paper for errors, run the audit
  with no rebuild. Create `twins/<slug>/` with `paper/`, `findings.parquet`,
  `checks.parquet` and a `twin.py` containing the Findings and Guide views.
- **Across a set of papers**: run a workflow with one branch per paper and summarize the
  set in a study dashboard (see A set of papers below).

## Study framing

When running alone, write the root `question` (`log_entry`, `type: "question"`) and the
audit `hypothesis` (`links: {question: <id>}`, that the paper agrees with itself, its
mathematics follows, and its deposited data and references hold, with its
`refuting_prediction`). When running alongside a twin, attach that audit hypothesis
under the twin's root question. Create one `experiment` (`links: {hypothesis: <id>}`)
for each of the four passes: `Mathematics`, `Agreement with itself`, `Data` and
`References`.

## Candidates before tests

When `twins/<slug>/paper/pages/` is not already present (for example when auditing a
paper alone without `build-paper-twin`), render the source PDF pages there first with
`build-paper-twin`'s `render_pdf_pages.py` so the read-only `explore` candidate finder
can visually inspect figure legends, axes and tables with `view_image` alongside the
text layer — prose often rounds or summarizes numbers stated inside figure legends or
tables.

Start each pass with a read-only `explore` child (`spawn_agent_task` targeting
`explore`) that lists every testable candidate in the paper and pins each one to its
location (section, equation, table, figure or reference number, and page).

Before running any script that tests a candidate, declare one `log_entry` of
`type: "check"` (`role: "evidence"`, `links: {serves: <pass_experiment_id>}`) naming the
candidate, its location, and the script or comparison that decides it. Log one
`observation` (`from_calls`, `outcome`, `links: {experiment, check}`) per test:

- A passing check is counted as tested and held for that pass.
- A failing check becomes a `shown` row in `twins/<slug>/findings.parquet`.

## The four passes

### 1. Mathematics

Test derivation steps whose results the paper uses downstream, the units of displayed
equations, and stated limits or special cases. Decide candidates by symbolic
recomputation, numeric evaluation at values inside the paper's stated range, and unit
arithmetic. When the `lean` plugin is active, state foundational derivations in Lean as
well.

### 2. Agreement with itself

Test quantities that appear more than once (abstract, body text, tables, figure
captions, legends and axes read visually from `paper/pages/`), totals and percentages
against their table entries, and reported test statistics against the summary values
they come from. Because prose often rounds or summarizes numbers stated inside figure
legends or tables, comparing those visual sources with the text catches discrepancies
that text extraction alone misses. Decide candidates by recomputing directly from the
paper's own reported numbers.

### 3. Data

Where the paper deposits source data, recompute reported summary values and plotted
points directly from the deposited files.

For numeric columns presented as measurements, run the generator test script shipped
with this skill via `uv run --script` so `uv` resolves its inline `# /// script`
dependencies cleanly (on PowerShell, use `& $env:CLIO_UV run --script ...`):

```bash
"$CLIO_UV" run --script "SKILL_ROOT/scripts/generator_test.py" --list
```

Show the person the suggested generators, seeds and transforms (`ask_user`) before
running the search, then pass their selection explicitly:

```bash
"$CLIO_UV" run --script "SKILL_ROOT/scripts/generator_test.py" \
  --values DATA.csv --column NAME \
  --generators numpy.legacy.normal,numpy.generator.normal \
  --seeds 0..100,1234 --transforms affine --out RESULT.json
```

The script accepts `.csv`, `.tsv`, `.parquet`, `.json` or one-value-per-line text files.
Pass `--fail-on-match` when using shell `exit_code` to decide a check (`0` for no match,
`1` when a generator matches). Record the exact `tried` object from the script's JSON
output so a "no match" result states precisely what was ruled out.

### 4. References

Extract each reference list entry into a JSON list (`n`, `title`, `authors`, `year`,
`venue`, `doi`, `arxiv`). Query published records with `literature_lookup` when a DOI or
arXiv identifier is printed — also inspecting `versions` when comparing a preprint with
a later published version — and `literature_search` when no identifier is given. Save
the per-entry candidate records to JSON and decide agreement with the shipped comparison
script:

```bash
"$CLIO_UV" run --script "SKILL_ROOT/scripts/compare_references.py" \
  --entries ENTRIES.json --records RECORDS.json \
  --fields title,authors,year,venue --out RESULT.json
```

The result reports each entry as `matching`, `differences` (naming the differing fields
with both values), or `no matching work`, with `pass` for the full list and
`by_entry.<n>.matching` per entry. Pass `--fail-on-diff` (and optionally `--entry N`)
when using shell `exit_code` to decide a check.

## Findings, classes and wording

Write all findings to `twins/<slug>/findings.parquet` with columns `location`, `page`,
`anchor_text`, `pass`, `tested`, `result`, `observation_id` and `class`:

| Class | Meaning |
| --- | --- |
| `shown` | A declared check failed, citing its observation id |
| `reading` | The agent judges something unsupported or inconsistent where no test decides it (for example, whether a cited work supports a sentence); always marked in the app as the agent's judgement |
| `not tested` | A candidate the audit could not test, with the reason; also listed in the conclusion's `unvalidated` lines |

### Neutral wording

State only the test and its numerical or structural result — for example, `"the values in column X equal a + b * <generator>(n) with seed s to d digits, and the paper does not say these values are simulated"`. Give no cause — neither motive, carelessness or typos nor speculated mechanisms such as rounding or unit slips — and name no person in any finding column (for a reference `authors` mismatch, report the differing field and author position against the identifier record rather than quoting personal names). In the Guide view, explain that a finding is a reason to ask the authors, that generated data has ordinary uses, and that only the authors' records settle how a result arose.

## Annotated PDF

After writing `findings.parquet`, generate `twins/<slug>/paper/annotated.pdf` with a PDF
highlight at each finding's location carrying its neutral text:

```bash
"$CLIO_UV" run --script "SKILL_ROOT/scripts/annotate_pdf.py" \
  --pdf twins/<slug>/paper/<file>.pdf \
  --findings twins/<slug>/findings.parquet \
  --out twins/<slug>/paper/annotated.pdf
```

The annotated PDF is for the person's own reading; sharing it follows the paper's
licence.

## A set of papers

When asked to audit several papers, run `run_workflow` with one branch per paper so each
paper works in its own `twins/<slug>/` folder and produces its own findings and app.
Keep any external reference or benchmark annotations outside the workspace and unread
while the audits run.

After the branches finish, aggregate their results into `audits/<name>/summary.parquet`
with one row per paper: checks tested and held, findings broken down by pass and class,
and the link or path to each paper's app. Build a study view over `summary.parquet` with
`create-dashboard` and attach it to the study.
