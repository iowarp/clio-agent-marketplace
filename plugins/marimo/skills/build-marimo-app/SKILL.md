---
name: build-marimo-app
title: Build a marimo app
description: Use to lay a marimo notebook out as an app the person reads and operates - controls with what they drive, views in tabs, results that say where they came from - to show work that takes minutes or hours as a stored result the app follows live, and to turn the app into a web page the person can put on a site or send, which runs in the reader's browser without CLIO.
keywords:
- marimo
- app
- dashboard
- interactive app
- sidebar
- export
- web page
- website
- share
- html-wasm
- slow cell
---

# Build a marimo app

A marimo notebook opened with `marimo run` is an app: the code is hidden and the person
sees what the cells display. `use-marimo` covers starting the server and opening the
page in app presentation. This skill is about what the notebook contains so that the
app reads as a finished result, for any subject.

## Layout

- **Controls sit with what they drive**, in a compact row above the figure or number
  (`mo.hstack([...], wrap=True)`), under the same heading so a person looking at "Fitted
  decay" finds its controls right there and sees the result change as they choose.
  `mo.sidebar([...])` docks only above `1024 px`; inside CLIO's side-panel Browser tab
  (and on a phone) marimo folds it into a modal sheet that covers the figure while open,
  so it fits navigation or secondary settings rather than controls watched against a
  result.
- **Separate views go in tabs**, `mo.ui.tabs({"Name": content, ...})`, and secondary
  notes, derivations or provenance details fold cleanly into `mo.accordion({"Method":
  ...})` so the main surface stays focused. Compact cards or narrow figures compare in
  wrapped columns, `mo.hstack([left, right], wrap=True)`, with matching headings so the
  eye can go across; omit `widths="equal"` when `wrap=True` matters because marimo's
  `flex: 1` (`flex-basis: 0%`) wrapper stops CSS flex-wrap from breaking wide children
  onto a new row, and stack wide tables or multi-column grids vertically with `mo.vstack`
  so nothing spills past a narrow Browser panel.
- **Each number says where it came from**: `mo.stat(value=..., label=..., caption=...)`
  cards in a wrapped `mo.hstack` give key figures a scannable headline while the caption
  says whether each was computed when the app opened or a control moved, or read from a
  stored result with the time it was produced ("computed now from 600 readings", "stored
  result, produced 14:02 on 3 May").
- **Text is short** and says what the person is looking at and what moving a control
  does. `marimo.App(width="medium", app_title="...")` (or `width="full"` for wide
  multi-panel exploration) gives side-by-side figures room instead of squeezing them into
  a narrow prose column.
- **No code is shown.** An app does not send its code to the page. A person who wants
  the code gets the same notebook opened for pairing.
- A cell displays its last expression. A control is defined in one cell and its
  `.value` read in another, which is the cell that reruns when the person moves it.

## Letting the person explore

A single static chart answers one slice; marimo's reactive graph lets the person ask the
next question themselves by touching the data directly. Reach for what fits the dataset
and question:

- **Linked selection** turns a figure or table into the filter for the rest of the app.
  Wrapping an Altair chart with an interval or point selection in
  `chart = mo.ui.altair_chart(spec)` exposes the brushed rows as `chart.value` (a
  DataFrame) for downstream histograms, fits, or detail views; wrapping a table in
  `table = mo.ui.table(df, selection="multi")` exposes picked rows as `table.value` so
  clicking outliers or regimes inspects them in context. When nothing is brushed yet,
  showing the full filtered set (with a short note saying whether the view reflects all
  rows or the current selection) avoids blank panels on open.
- **Interactive filtering** over many variables fits `mo.ui.dataframe(df)`, which gives
  the person ad-hoc column filters, grouping and transforms without cluttering the page
  with a slider for every column, alongside focused controls for the main scientific
  parameters.
- **SQL cells over DuckDB** (`mo.sql(f"SELECT ... FROM df WHERE ...")`) express joins,
  regime rollups, quantiles and window aggregates directly over workspace DataFrames,
  Parquet or CSV files and return a DataFrame that feeds charts and tables reactively.
- **Caching and gated steps** keep interactive exploration snappy: `@mo.cache` memoizes
  pure data preparation or repeated model evaluations across slider moves, while
  `mo.ui.form` (`.form(submit_button_label="...")` around a dictionary/markdown batch of
  inputs) or `mo.ui.run_button` lets the person adjust several expensive parameters
  together before triggering a refit, with `mo.status.progress_bar` showing progress
  while a multi-step cell runs.

## Review it as the person sees it

The app is done when it has been looked at at the Browser tab's own width (no `width`),
at a wide desktop's (`width=1440`), and at a phone's (`width=390`). Without `width`,
`await page.screenshot(full_page=True)` shows the side-panel width the person actually
has open; `width=1440` and `width=390` lay the page out for a wide window and a phone.
The screenshot method is the one `use-marimo` gives: scroll the output into view,
screenshot it, read it with `view_image`. Things a screenshot shows that the code does
not: a control that covers or pushes away the result it drives, a label that is cut off,
a chart with no axis title, headings that do not match their controls, or a place left
empty by a cell that failed. Where the `visuals` plugin is present,
`review-visual-presentation` applies to the screenshots.

Operating one control at the Browser tab's width and reading the screenshot again shows
that the control and the updated figure and numbers stay visible together.

## Slow cells: a task writes, the app reads

An app opens as fast as its slowest cell that runs on open. A computation that takes
longer than a person waits for a page does not belong in a cell that runs on open. It
runs as a task, writes its result to a file in the workspace, and the notebook reads
that file:

- **The task** is whatever fits the computation: a background `run_python`, a
  background shell command, or a relay run on another machine. It writes the result with
  the time it was produced, to a temporary name that is then renamed over the result
  file (`os.replace`), so the app reads a whole result and not half of one; if the task
  also writes progress while running, it carries any previous finished result forward in
  the file (or writes progress to a separate file) so the last result does not disappear
  mid-run.
- **The result file** sits in `public/` beside the notebook when the app may be
  exported, since that is the folder an export carries (see Export).
- **The notebook** watches the file with `mo.watch.file`, so the cell that reads it
  reruns when the task writes again and the open app shows the new result, with no
  reload. Until the first result exists the app says so, and after that it shows the
  last result with its time while a newer one is being computed.

A worked pair of cells. The watch is made in one cell and read in another: the cell
that reads is the one that reruns, and returning the watch keeps it alive.

```python
@app.cell
def _(mo, sys):
    result_at = mo.notebook_location() / "public" / "bootstrap.json"
    in_export = sys.platform == "emscripten"   # the WebAssembly export has no file watch
    watched = None if in_export else mo.watch.file(result_at)
    return in_export, result_at, watched


@app.cell
def _(in_export, json, result_at, urllib, watched):
    if in_export:   # the export reads public/ over HTTP, once
        try:
            stored = json.loads(urllib.request.urlopen(str(result_at)).read())
        except (OSError, ValueError):   # a single-file export carries no public/
            stored = None
    else:           # a live kernel reruns this cell whenever the task writes
        stored = json.loads(watched.read_text()) if watched.exists() else None
    return (stored,)
```

(`json`, `sys`, `urllib.request` and `marimo as mo` are imported in the notebook's
import cell.) A cell that displays the result reads `stored`, shows
`stored["produced_at"]` beside the numbers, and shows a line such as "no stored result
yet" while `stored` is `None`.

A recomputation cheap enough to wait for sits behind a button instead:
`run = mo.ui.run_button(label="Recompute")` in one cell, and `mo.stop(not run.value)`
at the top of the cell that computes. Which side of that line a computation falls on is
a judgement about this notebook, its data and the person's patience, made each time.

## Export: a page for outside CLIO

Inside CLIO an app always runs on a live kernel. An export is for a reader who does not
have CLIO: it runs the notebook in their browser on WebAssembly (Pyodide), with no
server. Two forms, run with the same `XDG_CONFIG_HOME="$MARIMO_XDG" "$CLIO_UV" run
--no-project --python "$CLIO_PYTHON" --with "marimo>=0.21.1"` prefix as the server so
the exported page carries CLIO's theme CSS too:

| Form | Command | The reader needs |
| --- | --- | --- |
| A folder to host | `marimo export html-wasm NOTEBOOK.py -o DIR --mode run` | Any static web host. It does not open from disk: a browser refuses to start the runtime from a `file://` page |
| One file to send | `marimo export html-wasm NOTEBOOK.py -o FILE.html --mode run --single-file` | A browser with network access; the file opens from disk and loads the runtime from the network |

`--offline` on a folder export downloads the runtime and the notebook's packages into
the folder, for a host whose readers have no network; it still needs an HTTP server.
`-f` overwrites an earlier export.

- **Stored results travel in `public/`.** A folder export copies the `public/` folder
  beside the notebook, so results the app reads from there show in the exported app.
  A single-file export cannot carry them: that app opens without its stored results,
  and the person is told so when they are handed the file.
- **What cannot run in a browser.** A cell that calls a CLIO tool, reaches a relay site,
  reads a workspace file outside `public/`, or imports a package Pyodide does not have
  cannot run in the export. Such a cell reads its stored result instead when it runs in
  the export, so one notebook serves both: `sys.platform == "emscripten"` is true only
  there. `mo.app_meta().mode` does not tell the export apart, since an export reports
  `edit` even when made with `--mode run`; it does tell an app (`run`) from pairing
  (`edit`) on a live kernel.
- **Packages.** The export installs what the notebook imports when it opens. Pure-Python
  packages and the ones Pyodide builds (numpy, pandas, scipy, matplotlib, altair among
  them) load; a package with compiled code that Pyodide does not build does not.
- **Checked before it is handed over.** The folder is served by a local HTTP server on
  this computer only, as a background task,
  `"$CLIO_PYTHON" -m http.server PORT --bind 127.0.0.1 --directory DIR`, and opened in
  the shared browser. The first load downloads the runtime, so the app's first heading
  is waited for. Then one control is operated and a screenshot read, the same as for
  the live app. A cell's place left empty, or a package named in the page's errors,
  shows what the export could not load; the person is told which package and what it
  was needed for. The server is cancelled afterwards.
- **What the person is told.** For a folder: where it is, that it goes on any static web
  host as it is, and that it does not open by double-clicking `index.html`. For a single
  file: that it needs network access to open and does not carry the stored results.
  Where an export is published is the person's choice.
