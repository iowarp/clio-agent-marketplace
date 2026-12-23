---
name: build-paper-twin
title: Build a paper twin
description: Reconstruct a paper's figures, tables and headline numbers from its described method as a five-view marimo app backed by the science log - claims declared as checks before rebuilding, unstated assumptions recorded and exposed as controls, and audit findings shown beside the validation.
keywords:
- paper-twin
- reproducibility
- science-log
- marimo
- validation
---

# Build a paper twin

A paper twin puts a paper beside a recomputation of its results so a reader can see what
the paper reports, what comes out when its method is rebuilt from its own description,
where the two agree or differ, and every assumption the rebuild had to supply. A twin
tests whether reported numbers follow from the described method; it does not certify the
paper, and the app states that plainly.

## Workspace layout

Keep one folder per paper under `twins/<slug>/` so the notebook reads only its own
workspace and can be exported cleanly:

| Path | Holds |
| --- | --- |
| `paper/` | The source PDF, figures cut from it when the licence allows, and `annotated.pdf` |
| `paper/pages/` | Rendered page PNGs for local visual reading (kept out of `public/`; figures are cut for display only when the paper's licence permits reuse) |
| `claims.parquet` | Quantitative claims extracted by the claims reader |
| `findings.parquet` | Audit findings produced by `audit-paper` |
| `assumptions.parquet` | Every unstated parameter, condition or derivation the rebuild supplies |
| `results/` | Recomputed result files written atomically by rebuild scripts and tasks |
| `checks.parquet` | Study checks refreshed from `query_log`, merged with claims and results |
| `twin.py` | The five-view marimo app |
| `public/` | Assets and data files copied before `marimo export html-wasm` |

## Licence first

Before copying text or cutting figures into `paper/` for display, read the paper's
licence from the PDF itself or its landing page and record both the full citation and
the licence for the Guide view.

- When the licence permits reuse with attribution (for example CC BY), cut figures into
  `paper/` and display the paper's prose and figures on the left with the attribution
  the licence requests.
- When copyright restricts reuse, show the citation and each figure's number and caption
  with none of the paper's figures, beside the twin's computed panels, and explain why
  in the Guide view.

## The study

Record the twin as a study in the science log (`log_entry`, following `run-a-study`) so
every recomputed value traces back to the calls that produced it:

- **Question** (`type: "question"`): whether the paper's reported results follow from
  the method it describes.
- **Rebuild hypothesis** (`type: "hypothesis"`, `links: {question: <id>}`): that the
  recomputed figures, tables and headline numbers agree with the reported claims within
  their declared closeness criteria, with a concrete `refuting_prediction`.
- **Experiments** (`type: "experiment"`, `links: {hypothesis: <id>}`): one experiment
  per figure, table and headline number.
- **Audit hypothesis**: run `audit-paper` alongside the rebuild under the same root
  question, with one experiment per audit pass.

## Two separate readers

Before spawning the readers, render the source PDF pages into `twins/<slug>/paper/pages/`
(on PowerShell, use `& $env:CLIO_UV run --script ...`):

```bash
"$CLIO_UV" run --script "SKILL_ROOT/scripts/render_pdf_pages.py" \
  --pdf twins/<slug>/paper/<file>.pdf \
  --out-dir twins/<slug>/paper/pages
```

Rendering the pages first matters because read-only `explore` children cannot write
rendered images themselves and some vision models lack native `view_pdf`, while PDF text
extraction misses quantities, scaling factors, legends, axis labels and table bodies
drawn inside vector or raster graphics.

Extract what the paper claims and how the paper describes its method in two independent
read-only `explore` children (`spawn_agent_task` targeting `explore`) so rebuild scripts
are written from the method alone rather than steered toward target numbers. Have both
readers use only the workspace copy in `twins/<slug>/paper/` (extracted text plus
`view_image` on `paper/pages/`, or `view_pdf` when available) rather than searching
external web sources, which can stall a read-only child or leak outside summaries into
the method reader.

Inspecting figure legends, annotations, captions and tables visually alongside the text
layer helps both readers: where a figure legend, annotation or table states underlying
factors, rates or inputs that the prose summarizes or rounds, the claims reader records
the prose claims, the method reader records the figure or table's stated inputs and
conversion relation (still keeping reported target claim values out of its method
report), and the twin recomputes those prose values and plots the corresponding panel
rather than treating the figure as uncomputable context.

- **Claims reader**: reads the workspace copy and returns every quantitative claim
  pinned to its location (section, figure, table, page), quantity, value, unit, any
  stated uncertainty, and whether the paper measured it, computed it, or quotes it from
  elsewhere. Drop any claim that cannot be pinned to a place in the paper rather than
  keeping it on trust. Write the pinned claims to `twins/<slug>/claims.parquet`.
- **Method reader**: reads the workspace copy separately for how each result was
  obtained — equations, parameters and their stated values, figure/table inputs and
  conversion relations, domain, grid, discretization and setup, experimental or
  numerical procedure (step counts, perturbation sizes, ensemble counts, front-crossing
  or observable definitions), and what the paper leaves unstated. Keep `claims.parquet`
  out of this reader's input, and when a sentence or figure pairs method inputs with a
  derived outcome (for example, component measurements alongside a resulting rate,
  density, efficiency or annualized percentage), have the method reader name the
  derived quantity symbolically and omit reported target claim values from every part
  of its report — including summaries and caveats — so the rebuild starts from inputs
  and equations alone.

## Checks before any rebuild call

Before running any computation toward a claim, declare one `log_entry` of `type: "check"`
for each recomputable claim:

- `role: "evidence"` and `kind: "reference value"`
- `statement`: the reported value, unit, and how close counts
- `method`: the comparison script and verdict field that will decide it
- `basis`: the paper, exact location in the paper, and the source of the closeness rule
- `links: {serves: <experiment_id>}`

Declaring every check before the first rebuild call ensures no check is flagged
`declared_after_run` in the log. Claims the paper quotes from elsewhere without a method
to recompute them are not checks; list them in the Validation view as quoted.

### How close counts

The plugin carries no built-in tolerance. Where the paper states an uncertainty or
interval for a claim, use that uncertainty. For all remaining claims, ask the person
once per twin (`ask_user`) before declaring those checks, offering a suggestion derived
from the rounding precision to which the paper reports each value, and record the
person's answer in each check's `basis`. When running with no person present, use the
rounding-based suggestion and record in `basis` that it was not confirmed.

## Assumptions and fitted values

Record every unstated parameter, boundary condition, initial condition or omitted
intermediate derivation that the rebuild supplies as a row in
`twins/<slug>/assumptions.parquet` with columns `parameter`, `value_taken`, `reason`,
`depends_on_it`, `group`, `fitted` and `fitted_to_claim`.

- Where a paper names regimes or patterns without stating their parameter values, list
  them in `assumptions.parquet` as `"not stated"` rather than presenting guessed
  parameters as the paper's own.
- Where plotting a diagram requires an intermediate derivation the paper omitted, derive
  it from the governing equations and record that derivation as an assumption.
- An assumption that affects a figure becomes a control in the app's sidebar under that
  figure's heading.

When an unstated value is chosen or fitted so that a recomputed result matches a
reported claim, that claim is no longer independent evidence. Supersede its check by
logging a new check with `role: "objective"` and
`links: {serves: <experiment_id>, supersedes: <old_check_id>}`, and set `fitted = True`
with `fitted_to_claim` naming that claim in `assumptions.parquet`. In the study's
`conclusion`, cite the passing observation of every standing `objective` check in
`claims`.

## Rebuild scripts, background tasks and `checks.parquet`

Write each rebuild script strictly from the method reader's report so neither the method
report nor the rebuild scripts contain the reported values of the claims they compute.

- **Atomic result files**: rebuild scripts write recomputed quantities along with a
  `produced_at` timestamp into `twins/<slug>/results/` (writing to a temporary file and
  renaming with `os.replace` so the live app never reads a partial write).
- **Separate comparison step**: a comparison script reads `results/` and
  `claims.parquet` and decides each claim. Its exit status (`field: "exit_code"` on
  `shell_bash`, `0` for pass and `1` for fail) or structured verdict field supplies the
  observation's `outcome: {call, field}`, while `from_calls` cites both the rebuild call
  and the comparison call.
- **Slow computations as tasks**: computations slower than an instant page load
  (simulations, ensembles, parameter sweeps) run as background tasks (`shell_bash` or
  `run_python` with `background=true`, or relay) that write atomically into `results/`
  (and `public/` when preparing an export). Open the app while they run so it updates
  live via `mo.watch.file` with no reload.
- **Non-reproducible results**: when a result cannot be rebuilt because the paper omits
  essential information or the means are unavailable here, do not approximate it to fill
  a panel. State the reason in that figure or table's place and list it in the
  conclusion's `unvalidated` lines.
- **Refreshing `checks.parquet`**: whenever checks are declared or gain outcomes, write
  `twins/<slug>/checks.parquet` (and copy to `public/checks.parquet` before export) from
  `query_log(filter={"type": "check"})` merged with each check's deciding observation in
  `query_log`, `claims.parquet` and `results/`. Include `check_id`, `observation_id`,
  `from_calls`, `statement`, `role`, `state` (from `derived.state`), `results` (from
  `derived.results`), `declared_after_run`, `location`, `quantity`, `reported_value`,
  `recomputed_value`, `difference` and `basis` so every recomputed value traces directly
  to its science log observation and producing calls.

## The five-view marimo app

Lay out `twins/<slug>/twin.py` with `build-marimo-app` and open it with `use-marimo`
(`marimo run twins/<slug>/twin.py --watch` on `127.0.0.1` with a token file, opened in
the shared browser with `presentation="app"`). When the person asks to adjust a panel or
chart, make changes through `marimo edit` (`marimo-pair`) so `--watch` updates the open
app without reload.

### Portable data loading

`twin.py` reads only files inside `twins/<slug>/`. On a live kernel, watch
`checks.parquet` and `results/` with `mo.watch.file` so cells rerun when tasks or check
refreshes land. Under `sys.platform == "emscripten"` (inside an HTML-Wasm export), read
from `public/` via `urllib.request.urlopen`. Keep top-level imports in `twin.py` to the
standard library and Pyodide-built packages (`marimo`, `numpy`, `pandas`, `matplotlib`,
`altair`); import `pyarrow` lazily on live CPython and mirror lightweight JSON beside
`.parquet` files in `public/` when helpful so `marimo export html-wasm` loads cleanly in
a browser without missing-wheel errors.

### Sidebar controls

Place interactive controls in `mo.sidebar`, grouped under the exact figure or section
heading they drive so headings match across the sidebar and the Paper twin view:

- Cheap closed-form formulas update directly as controls move.
- Short numerical reruns sit behind `mo.ui.run_button`.
- Full-length simulations are offered as CLIO tasks rather than triggered on a slider
  move.

### Five views (`mo.ui.tabs`)

| View | Content |
| --- | --- |
| **Paper twin** | Headline numbers recomputed on open beside the paper's reported values, noting any stored-run input and its timestamp. Below, section by section: the paper on the left (text and cut figures with attribution when licence permits, or citation and captions when restricted) and the computed panel with the names of the controls that drive it on the right — or the reason a panel was not rebuilt or is still running |
| **Validation** | Checked claims from `checks.parquet` (location, reported value, recomputed value, difference, state, role — showing `objective (used to fit)` when fitted — run count, `observation_id` and `from_calls` so every recomputed value leads directly to its science log observation and the call(s) that produced it), followed by quoted claims not checked and the conclusion's `unvalidated` lines |
| **Assumptions** | Every row of `assumptions.parquet`: parameter, value taken, reason, what depends on it, and whether it was fitted (with the claim it was fitted to) |
| **Findings** | Counts of candidates tested and held by audit pass, followed by each row of `findings.parquet` (location, pass, what was tested, result, class and observation id), with `reading` rows explicitly marked as the agent's judgement |
| **Guide** | What a twin is and is not (tests whether reported numbers follow from the described method; does not certify the paper), how to read the views, which numbers are computed on open vs read from stored runs with their timestamps, what a finding is and is not (a reason to ask the authors; generated data has ordinary uses; only the authors' records settle how a result arose), and the paper's full citation and licence |

### Visual review and export

Inspect screenshots of the open app with `view_image` at both `width=1440` and
`width=390` to verify headings, controls, axes and mobile layout. Before running
`marimo export html-wasm`, copy `results/`, `claims.parquet`, `assumptions.parquet`,
`findings.parquet`, `checks.parquet` (and any JSON mirrors) into `public/`. Serve the
exported folder locally over `127.0.0.1` to confirm the page loads, browser-side
controls respond and stored results render, then stop the temporary HTTP server.
