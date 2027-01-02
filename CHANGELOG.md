# Changelog

## [Unreleased]

### Added

- cad 0.3.0: `cad_build` runs a CadQuery script of the workspace and writes the part it makes: a STEP, an STL and a list of its parts with their sizes, volumes and whether each is a closed solid. It has CadQuery itself, in an environment of the plugin that CLIO installs at the first use (several hundred MB). A failure names the line of the script, and no file is changed. In the viewer, the numbers a script names at its top are dimensions with their units and limits. Another number builds the part again beside the saved one, and the person saves the script and the part together or neither. Needs a CLIO that tells a page how far a plugin's packages are and asks before a tab with unsaved edits is closed: raise `min_clio_version` to that release before this is published.
- cad 0.2.0: the viewer for 3D files, which was part of the CLIO app: `.step`, `.stp`, `.stl`, `.3mf`, `.obj`, `.ply`, `.glb` and `.gltf` with their parts, measuring, sections, an exploded view, standard views and exports to STL, GLB and PNG. How a file was left is found again when it is opened again, and a part that is picked can go into the message. The page is built from CLIO's view kit and needs nothing of Python. It reads STEP with OpenCASCADE as WebAssembly (`occt-import-js` 0.0.23, LGPL-2.1), which is in the plugin unmodified (7.6 MB) and loads when the first STEP opens. Needs a CLIO that serves the view kit's React parts and 3D viewport to a page: raise `min_clio_version` to that release before this is published.
- hdf5 1.3.0: the viewer for HDF5 files, which was part of the CLIO app: the tree, tables, plots, images, slices, attributes and search, with copy, exports and a dataset sent to the agent. It opens `.h5`, `.hdf5`, `.he5`, `.nxs`, `.nc` and `.nc4`. It reads with h5py and h5grove in an environment of its own, which CLIO installs at the first use while the page says how far that is, a part of one slice at a time and at most 256 MB for a slice. A link into a file outside the workspace asks the person. `@run.h5::/entry/data` in the message box names an object inside a file (`mentions`), which CLIO's server read by itself before. Needs CLIO 0.9.7.9.

### Changed

- document-runtime, latex, xlsx, browser: the skills say how the agent looks at what it made. An HTML report is pictured whole, from its top to its end, at a desktop's width or a phone's; a LaTeX paper by the pages of its PDF, as pictures for a model that reads no PDF; a workbook by sheet or range. A local file opens in the browser by its path, and a screenshot says when the page is longer than it. Needs a CLIO whose `prepare_document` renders `.html` and `.tex`: raise `min_clio_version` to that release before this is published.
- docx, xlsx, pptx: the skills say what the words mean: "a doc", "an xls" and "a ppt" are a `.docx`, an `.xlsx` and a `.pptx`. The old formats are read, and a change to one goes into a new file beside it, which `prepare_document` makes (`action="modernize"`) with a list of what was not carried over. Needs a CLIO whose `prepare_document` has that action: raise `min_clio_version` to that release before this is published.
- opendocument: CLIO writes no OpenDocument file any more. The skill says how one is read, and that a change goes into the `.docx`, `.xlsx` or `.pptx` copy CLIO makes of it. Needs the same CLIO.
- latex: the IEEE templates are set in Times with bold, as IEEE's own are, in place of Latin Modern without bold (`tuptm.fd`, `tuphv.fd` and `tupcr.fd` beside `main.tex`). A paper begun from an earlier template gets it by having the three files beside it. Needs a CLIO that stages `.fd` files with a paper.
- science-log 2.0.0: the Science log itself, which was part of CLIO and of its app: the tools, the tab with its map, findings, checks and entries, the report (`write_report` in the place of `write_study_report`, with its progress), and what keeps a turn and a plan from ending on an unfinished study. Studies people already have open as they were. An exported conversation has the study as text that reads without scripts, and as data under `plugins."science-log".data` (it was `science_log`), with what each call an entry cites ran, read and wrote. Needs a CLIO that asks a plugin for its `export` and reads `subject` of a tool: raise `min_clio_version` to that release before this is published.
- The 27 plugins with Python parts are written as a class, `ai.iowarp.clio/source/plugin.py`, and `plugin.json` is generated from it (`clio-agent plugin export plugins`; CI checks it with `--check`). What each gives an agent is unchanged. An older CLIO does not read a class: needs CLIO 0.9.7.9. New versions: abaqus 0.7.1, browser 1.1.2, characterization 0.6.2, clio-search 0.2.2, coding 0.1.1, coding-claude 0.1.1, connected-data 2.1.2, cua 1.0.1, deep-research 0.6.3, delegation 1.1.3, document-runtime 1.0.4, factorio 0.7.5, fatigue 0.6.2, latex 1.2.6, literature 1.0.2, manufacturing-processes 0.6.2, materials 0.6.2, mechanical-testing 0.6.2, ndp 3.2.3, pdf 1.0.2, science-log 1.5.3, shell 1.0.3, spotter 0.5.5, visuals 1.3.2, weather 2.1.4, web 2.0.2, workspace 1.2.4.
- weather 2.1.4: Claude Code finds its MCP server too (`.claude-plugin/plugin.json`).
- barebone 1.1.0: carries no plugins (`without = ["core", "memory", "guide", "builder"]`) in place of `bare = True`, which CLIO removed. Its system prompt is now its role; it was none. For an agent whose model sees only the conversation, subclass it with `role = ""`. Needs a CLIO whose agents may drop `core`: raise `min_clio_version` to that release before this is published.
- coding, coding-claude: the peers write `workspace_mode = PeerWorkspace.worktree`, a name of the `clio` package, in place of the text. What they do is unchanged. CLIO 0.9.7.8 does not have the name: raise `min_clio_version` to the release that does before this is published.
- browser 1.1.1, document-runtime 1.0.2, latex 1.2.5, shell 1.0.2, workspace 1.2.3: each states the program its tools run on in `runtimes` (`chromium`, `documents`, `tectonic`, `github_cli`, `ripgrep`). CLIO had this in a table of its own. An older CLIO refuses a plugin with a key it does not know, so `min_clio_version` must name the first release that reads `runtimes`: 0.9.7.9, unless that is released without it.
- docx 1.0.2, pptx 1.0.3, xlsx 1.0.3, opendocument 1.0.2, document-runtime 1.0.3: the skills describe the converter CLIO now brings in the place of LibreOffice: what a render cannot show (`omitted`, `missing_characters`, `replaced_fonts`), the fonts it stands in with, and what is recalculated: `.xlsx` and `.xlsm`, macros kept and not run, and not `.ods`. Needs CLIO 0.9.7.9.
- The marketplace needs CLIO 0.9.7.9 or later (`min_clio_version`): the peers use names of the `clio` package that 0.9.7.8 does not have. An older CLIO keeps the last revision it can use.
- hidden-law-bench 0.3.4, wordle-demo 0.2.4: each names its secret seed `BENCH_SECRET_SEED` and `WORDLE_SECRET_SEED`, and the person gives it once where CLIO shows the plugin. CLIO's environment (`CLIO_SECRET_BENCH_SEED`, `CLIO_SECRET_WORDLE_SEED`) is no longer read.
- clio-relay 1.6.306: names the person's SSH agent and Kerberos ticket, which CLIO gives a server only when its plugin names them. The plugin's card says so.
- spack 1.0.7: `SPACK_ROOT` and `SPACK_MCP_COMMAND` are settings, since a server does not inherit CLIO's environment.
- weather 2.1.3, decimer 1.0.3: the folder of TempestExtremes, the folder of the AI forecast environments and the folder of the DECIMER model are settings, for the same reason.

## [0.12.2] - 2026-12-22

### Changed

- science-log 1.5.2: `run-a-study` distinguishes an unfinished read from a failed
  check, corrects misread verdicts by superseding the earlier observation without
  hiding real failures or disagreements, closes conflicts only when later evidence
  reconciles them, and separates an accepted conclusion from a saved report
  (`docs/science-log-audit-2026-12.md`).

## [0.12.1] - 2026-12-22

### Changed

- clio-relay 1.6.305: server: relay 2.0.10. A finished run's outputs are found under the execution's shared folder, a build or check job with no measured time is sized before it is submitted, and an operation the scheduler never received is not a job.
- science-log 1.5.1: `run-a-study` is a short, general guide that gives its reasons,
  without case-shaped passages, a fixed entry recipe or workflow internals. Injections
  that repeated the skill or the stop hook are removed and the prompt fragments are
  merged. A conclusion's caveats also say what the method cannot detect by design. The
  plugin is covered by the L0 literal lint (`docs/science-log-audit-2026-12.md`).
- scientific-method 0.8.3: `experimental-design`'s control example is general, and each
  number in an acceptance criterion needs a source.
- factorio 0.7.4: the practice prompt points measurements to the science log through
  `run-a-study` without restating its rules.

## [0.12.0] - 2026-12-22

### Added

- paper-twin 1.0.0: reconstructs a scientific paper from its described method as a five-view marimo app (`Paper twin`, `Validation`, `Assumptions`, `Findings` and `Guide`) backed by the science log, and audits its mathematics, internal agreement, deposited data and reference list; requires `marimo`, `science-log`, `documents` and `literature`. `build-paper-twin` separates claims reading from method reading, declares checks before rebuilding, records unstated assumptions and fitted objectives, runs slow computations as background tasks, and supports standalone HTML-Wasm export. `audit-paper` runs four check-backed passes alongside a twin, alone on one paper, or across a set of papers via a workflow, shipping `generator_test.py`, `compare_references.py` and `annotate_pdf.py`.
- `ct-volumes` (0.1.0): reconstructed CT volumes as files (image stacks, NRRD, HDF5).
  `read-ct-volume` reads size, voxel size, bit depth, axis order and memory need from
  headers, crops and downsamples with the factor recorded, and converts a label stack;
  `segment-ct-volume` says what a segmentation delivers and which segmenter to use;
  `pore-statistics` writes the pore table, summary and chart specs, with the numbers one
  threshold step either side; `run-many-scans` keeps an accepted segmentation as a recipe
  (`clio.ct-recipe.v1`, a Python threshold or a script for the Slicer engine) and applies
  it to other scans. The label volume every step hands on is an NRRD of integer labels in
  x, y, z order with spacing, origin and a `segments` field
  (`read-ct-volume/scripts/label_volume.py`). `tests/make_block.py` generates a block with
  seeded pores and a known mask.
- `visuals` 1.3.0: `fe-mesh-view`, the finite-element mesh view. The exporter
  (`fea_glb.py`) and the figure renderer (`render_view.py`) moved here from
  `abaqus-visualization`. The exporter now reads a deck's load case (node and element
  sets with `GENERATE`, `*SURFACE`, `*BOUNDARY`, `*CLOAD`, `*DLOAD`, `*DSLOAD`) and writes
  a `SETUP` node field (0 free, 1 held, 2 loaded) with the materials, supports and loads
  in the printed metadata; a cells export carries `X`, `Y` and `Z` cell fields (each
  element's centre), so a cut is a threshold. `--stage` defaults to `baseline`. The skill
  covers showing the load case before any solve and proposing a simple one.
- `fea-methods` 0.7.0: `image-based-fe`, for a mesh built from a segmented image: element
  size against voxel size, checking the mesh against the segmentation by volume and cavity
  count, and what a mesher's surface tolerance can change. It names no program.
- `slicer3d` (0.1.0): follows the 3D Slicer connector and requires `ct-volumes`.
  `slicer-segmentation` covers the calls that exist in the engine behind the tab, which
  desktop snippets do not apply, the absent effects and the memory a volume needs;
  `segment-with-a-person` covers the loop from opening a scan to an accepted label volume
  and its recipe. `slicer-segmentation` also covers an engine on another machine: the
  service is started with relay's `serve`, its endpoint record is brought here with
  `files` `download` and named as `engine` in `open_view`, and the scan stays where it is.
  A folder of slice images does not load in this engine; `read-ct-volume` converts it.
- `ftetwild` (0.1.0): `mesh-from-segmentation` meshes a label volume with fTetWild
  (`pytetwild` 0.4.2) into a `.vtu` and a flat C3D4 `.inp`, and reports mesh volume against
  the labels, cavities with each difference located, the lowest scaled Jacobian, element
  count, time and peak memory. It fails only when an element has no positive volume.
- `as-built` (0.1.0): a pack of `ct-volumes`, `slicer3d` and `ftetwild`.
- `calculix` (0.1.0): CalculiX for small local checks on one machine, outside the
  `as-built` pack. `calculix-small-check` estimates a deck from its node count and step
  before solving and recommends `abaqus` through `slurm` when the estimate is large
  (it never refuses), installs the solver from conda-forge with micromamba into the
  user cache folder, runs it, and writes the stress field through the `fe-mesh-view`
  exporter. `pull_deck.py` writes a one-material pull check around a flat mesh.
- `ct-prepass` (0.1.0): a quick first look at a small CT volume in Python, outside the
  `as-built` pack; requires `ct-volumes`. `ct-first-look` writes the histogram, a
  one-segment label volume from Otsu's or a stated threshold, the connected components,
  and the scan with its labels as one zipped Zarr store (`intensity` and `labels` on
  z, y, x) for the slice view with a slider and a label overlay, downsampled to the
  view's limits with the factor reported.

### Changed

- clio-relay 1.6.304: server: relay 2.0.9. Work on a site is a JARVIS package run; Compute's ChoicePicker and TextFields fit the kernel catalog; worker site-serve starts; Stop shows for clients before clio-schemas 0.9.12.
- `abaqus` 0.7.0: requires `visuals`. `abaqus-visualization` keeps `odb_to_glb.py`, which
  takes the exporter's path as `--exporter` instead of importing a copy beside it; the
  copies of `fea_glb.py` and `render_view.py` in it are deleted. Its skills, prompt
  fragment and the abaqus-topology catalog text point at `fe-mesh-view`.
- Factorio 0.7.0: the agent also selects the `as-built` pack and `ndp`. They are in the
  agent's plugin list and not in the `factorio` plugin's `requires`, because switching
  off a required plugin removes the plugins that require it.
- CI `plugin-tests` installs the packages the CT, meshing, mesh-view and small-solve
  scripts use.
- ct-volumes: new skill `pores-to-meshes`, captured by CLIO from a session on a titanium micro-CT scan (find interior pores in one job, the person says which are real, mesh a block around each) and promoted after review: its script runs as written, and a check against the scanning group's own segmentation set what the skill says about choosing the cut-off. `segment-ct-volume` gains "Small pores in a noisy scan" with `pore_candidates.py` (dark objects against bright ones of the same size, per cut-off, with a sheet of crops) and says what a threshold script alone cannot settle. `read-ct-volume` reports the scanner's text record beside the slices. The capability text states the chain in the person's words.
- science-log: a `domain` fragment says a question answered by running something is a study, opened before the first run.
- ftetwild 0.2.0: `mesh_from_segmentation.py --outside-step N` takes a part's outside surface from a grid N voxels coarser and keeps every closed cavity at voxel detail, so a whole scanned part with its pores is one model (at voxel detail everywhere a 930-million-voxel scan did not finish in six hours on forty cores). The script prints a line per stage on stderr, and its peak-memory reading works on 64-bit Windows.
- science-log 1.3.0: a `stop` hook holds a turn that would end on a study in the wrong state (a conclusion with its question or an experiment undecided: held until `set_status`; work run after the last entry: held once), a reminder at the mid-turn check when no call wrote to the log, and `run-a-study` treats an assumption the result rests on as a hypothesis the person can contest. Needs the clio-agent that has `science_log.finish_state`.
- science-log 1.4.0: adds `list_studies` to the plugin's declared native tools alongside the checks entry wiring.
- clio-relay 1.6.298: use-relay and jarvis-package: work on a site runs as a JARVIS package, and a single script of the agent's own becomes one with `packages(op="new")` in one call. use-relay says what a command through `exec` or a hand-submitted job leaves out (no job card, no record of inputs, no declared outputs, nothing to rerun) and that `exec` is for looking and preparing under the login allowance. The tool list carries `packages` with `op` `add` or `new`. Needs the relay that has `packages(op="new")`, the refusal of bare runs and scheduler commands, and the login allowance (clio-relay branch `claude/admiring-archimedes-dmpilo`).
- desktop-control 1.0.0: lets CLIO operate desktop applications on this computer, with no connector and no server; requires `delegation`. `drive-the-desktop` decides the route, who has the desktop, the hand-off of the driving to the driver's operator and what counts as done; `install-desktop-driver` finds or installs Cua Driver per user from its pinned release with the person's approval, offers the connector with the driver's path, and removes it; `raw-desktop-control` covers the driver's command line from code and the operating system's own accessibility API (UI Automation helper and traps for Windows, AT-SPI for Linux, the Accessibility API for macOS).
- cua 1.0.0: follows the `cua` (Cua Driver) connector and requires `desktop-control`. Carries the driver's whole skill pack (`cua-driver`) unchanged from `trycua/cua` tag `cua-driver-rs-v0.76.3`, pinned in `pinned-skills.json`. Defines `cua-operator`, a subagent on the fleet's fast model that carries the driver's batching rules in its prompt; the conversation's agent hands it a bounded desktop task.

- marimo 1.1.0: a notebook opens as an app as well as for pairing, in CLIO's own colors, fonts and light/dark mode (`use-marimo/scripts/clio_marimo_theme.py` reads `CLIO_THEME_FILE` into a scratch `XDG_CONFIG_HOME`, following Light/Dark switches live in place). `use-marimo` covers both from one server section (`marimo edit` or `marimo run --watch`, on `127.0.0.1` with the token file in either mode), opening the app in app presentation under the notebook's title, and having both open at once on two kernels so a change made through the pairing kernel shows in the app. New skill `build-marimo-app`: laying a notebook out as an app (controls with what they drive so both stay visible in the Browser tab, `mo.stat` summary cards with provenance captions, tabs, accordions and `hstack`/`vstack` grids), interactive exploration (linked brush/row selection with `mo.ui.altair_chart` and `mo.ui.table`, `mo.ui.dataframe` filtering, DuckDB `mo.sql` cells, `@mo.cache`, `mo.ui.form`/`run_button` and progress), reviewing from screenshots at the Browser tab's width, desktop width and phone width, showing slow work as a task that writes a result the notebook watches with `mo.watch.file` while keeping the last finished result visible, and exporting a folder to host or one file to send with `marimo export html-wasm`, checked from a local HTTP server before it is handed over. The `marimo.use` fragment says a notebook can also be opened as an app, and that an app can become a web page to host or send through `build-marimo-app`.
- browser 1.1.0: `browser.open(url, label=..., presentation="app")` shows a page that is content for the person under its label, without the address row; `page.screenshot(width=390)` lays the page out at a given width for the shot. `use-the-browser` says both.
- tests/static: `test_pinned_skill_copies_match_their_pin` checks every plugin that pins skills copied from another repository (`fork-skills.json` for kicad, `pinned-skills.json` for cua), replacing the kicad-only check. A pin may list the plugin's own files in the same folder under `own_files`; kicad has none and is checked as strictly as before.

## [0.11.1] - 2026-12-14

### Changed

- clio-relay 1.6.297: server: relay 2.0.8. site records and scheduler facts from relay 2.0.8.
- clio-relay: `category` now lives under `extensions["ai.iowarp.clio"]`, where clio-agent reads it.
- tests/agent/test_ui.py: the relay catalog/kernel drift allowlist (`KNOWN_DRIFT`) is removed; every gap now fails CI.
- CI is narrow and deep: two jobs instead of four, and the line-by-line layout, wording and
  per-bug tests are gone. `agent` installs this checkout into a real clio-agent as the
  auto-trusted default `clio` marketplace (with wtfp fetched from git) and checks that every
  plugin, skill, MCP server, catalog and agent loads. It starts each plugin-owned MCP server
  plus a clio-kit canary (all of them on pushes, or when an `mcp.json` or `tools.json`
  changes) through clio-agent's spawn path and requires its live tools to equal the shipped
  `tools.json`. It loads every A2UI catalog, fits its components against the kernels they
  implement, and validates the `instructions.md` examples as A2UI messages. `static` validates
  manifests against the vendored Agent Plugins 1.0.0 schemas and `tools.json` against
  `schemas/tools.schema.json`, and checks pins and vendored-skill locks, the prompt lints, and
  the four plugin MCP server packages; `repin_clio_relay.py --check` runs when
  `plugins/clio-relay/` changes. Plugin script tests are cut to one end-to-end run per script.
- `repin_clio_relay.py --check` lists marketplace-kept files that relay still ships at the
  ref for the next repin's review, instead of failing on them.

- clio-relay 1.6.296: use-relay: `files` refusing `relay://` URIs is back on one line, where the layout check reads it (1.6.295's rewrap split it).
- clio-relay 1.6.295: use-relay, jarvis-package: halved (41 to 20 KB, 21 to 14 KB) by dropping what relay's tool results, refusals and instructions already carry (field inventories, refusal and install-method lists); every reason and every named field or tool stays.
- clio-relay 1.6.294: use-relay: a run's outputs count against the site's storage quota, so the real run's total is shown beside its cost and against the free space; when the person asks, CLIO removes a run's outputs with `files` delete (sizing them first and offering to bring back what they keep), or every run's with `site_clean` `remove_outputs`.
- clio-relay 1.6.293: server: relay 2.0.7 (from 2.0.4). An MPI built without fast-interconnect support is named plainly, with JARVIS's evidence and the person's options (keep TCP, reuse a site MPI with RDMA, build one with UCX) passed through untouched (jarvis-cd 18f37afc); a failed job reaches the agent in the application's own words; job cards name each time's clock, carry typed software versions, and say only what ended and why; run views keep their endpoint once the link is up.
- clio-relay 1.6.292: size-a-run: the pace relay reports shows a pilot moving; the run is sized by the step it repeats to its end, and where each holds an inner loop of changing length, the pilot settles on the steps after the cold first one. jarvis-package says the same of progress steps.
- clio-relay 1.6.291: server: relay 2.0.4. A scheduler's end reads in words, not its code (Slurm says the job completed, not CD), and a failed application whose script Slurm counts as completed says whose exit code it is; JARVIS's stop record names each time's clock (jarvis-cd aaf97c0d).
- clio-relay 1.6.290: use-relay: a run's view starts with its starting state, the case as built before its first step.
- clio-relay 1.6.289: server: relay 2.0.3. A person's decline comment reaches the agent on every card; a job card's start is the scheduler's start and its components follow the live scheduler; a stop by the package reads as stopped on request, ended cleanly (jarvis-cd d07f01e7).
- clio-relay 1.6.288: server: relay 2.0.2. Relay downloads end on a deadline and resume from their partial file; a job's ending and JARVIS's stop record (jarvis-cd fc13d1be) measure time on one clock.

### Fixed

- orca 1.0.2: `install-orca` loads again. A `: ` inside its unquoted description made the
  SKILL.md front matter invalid YAML, so clio-agent skipped the skill. The new install check
  found it.

## [0.11.0] - 2026-12-10

Needs CLIO 0.9.7 or newer (`min_clio_version`). The `run_python` rename matches CLIO
0.9.7.4's built-in tool name.

### Added

- `ai.iowarp.clio/marketplace.json` declares `min_clio_version` (0.9.7). A CLIO older than
  a revision's minimum keeps its last compatible marketplace revision instead of
  breaking. CONTRIBUTING.md documents the field.
- Every plugin manifest carries a human display `title`, and the in-repo MCP servers
  (hidden-law-bench, wordle-demo and the testing fixtures) declare human tool titles.
- `tools.json` manifests list the MCP tools of the owned MCP plugins and of the clio-kit
  2.14.0 plugins (adios, clio-relay, decimer, geo, geospatial, grids, hdf5, hdf5-ptc,
  landscape, pandas, pubchem, weather and the rest), with a generator pinned to
  clio-kit 2.14.0.

### Changed

- `run_code` is renamed `run_python` in every plugin's prompts, skills and tool lists
  (browser, earthscope, hdf5-ptc and others).
- wtfp is re-pinned to fd9c657 (0.9.1, with declared tool titles).
- connected-data: the `connect-data` skill signs in through the connect card
  (`clio.connect-card.v1`).
- scripts/repin_clio_relay.py: relay's `plugin/` now ships only its `ai.iowarp.clio/`
  files (relay 229c1b5d), so the marketplace-kept files it no longer ships are expected
  and `[tool.marketplace.relay-sync]` keeps no reviewed blobs. The script stops only if
  relay ships one of them again. `--check <ref>` compares against any relay ref without
  writing.
- tests/test_plugin_layout.py: clio-relay's manifest and launch checks moved here from
  relay: the Compute page, the Globus account, loopback sign-in on tacc.tapis.io, the
  sites file, the locked `uv run` launch, the wheel pin with no-build, the launch env and
  use-relay's pointers.

### Fixed

- plugins/alembic: the connector-plugin test allows the display `title` the manifests
  now carry (develop CI was red on it).

## [0.10.2] - 2026-12-08

### Fixed

- clio-relay: the Compute page's A2UI catalog and instructions are relay 2.0.1's again.
  0.10.1 pinned relay 2.0.1's server but kept 2.0.0's catalog, so an agent on clio-schemas
  0.9.1 refused Compute's Saved table ("'cells' was unexpected").

### Changed

- clio-relay 1.6.286: server: relay 2.0.1, unchanged. Relay's Compute catalog and instructions
  are copied from the v2.0.1 tag and match it byte for byte.
- scripts/repin_clio_relay.py: the re-pin script now lives in the repository. It copies
  relay's own plugin files (`ai.iowarp.clio/`) from the tag and checks them against the
  tag's blobs, stops when relay changed a file the marketplace keeps (manifests, README,
  skills, `server/`) until that change is merged and recorded, then pins the wheel,
  relocks and bumps.
- use-relay skill: `exec_read` reads a node's state (lscpu, free, uptime, numactl,
  numastat, ip, ss, /proc and /sys); `install` on a site with no root sets the root up
  and ends, and a second call installs the software; a stale pinned digest is refused
  with the current one named.

## [0.10.1] - 2026-12-08

### Changed

- clio-relay 1.6.285: server: relay 2.0.1 (same dependencies as 2.0.0). A live service's job
  card shows its link state (up, reconnecting, down, starting) as soon as it changes, and
  the ssh forwarder reconnects by itself while keeping its desktop ports.

## [0.10.0] - 2026-12-08

### Added

- `teardown` (1.0.0): exploded teardowns of any machine, device or mechanism, built from
  real dimensions: an interactive offline 3D page in the Browser tab (explode, run the
  mechanism, steps, x-ray, section) or a Blender scene with renders and a film. It asks
  which one the person wants and installs Blender only with their approval
  (`exploded-teardown`, `teardown-in-blender`, `install-blender`).
- `kicad` (1.1.0): reminders after ERC, DRC, autoroute, board sync and case build
  (`ai.iowarp.clio/injections`) to review the result in the board, schematic and case
  views and record the pass. The enclosure scripts carry a version, so a project's old
  copy is replaced; a case is never built for a board that changed after it was
  measured; fit checks require the gap a print needs; CadQuery comes from Library
  Tools' Python first; the case view aims from the part centres it reports. The
  footprint skills lead with checking a footprint against its land pattern.
- `cad` (0.1.0): parametric CAD with the `cadquery` skill. The part is a script
  run on CLIO's own uv and Python with `cadquery>=2.8`, whose cadquery-ocp has
  wheels for Python 3.11 to 3.14, so the first run resolves on a 3.14 CLIO Python
  where an older pin such as 2.6.1 does not. It exports STEP and an STL that is
  read back and checked for watertightness and dimensions before a solver uses it.
- `clio-relay` (1.6.16): relay's MCP server, run with `uvx` from a pinned commit of
  iowarp/clio-relay, and its Compute page in CLIO's left bar, where a person sets
  the protocol and security for new endpoints, then adds, probes, edits and removes
  compute endpoints and changes each one's protocol and security in place. It
  declares the page with `navigation`, its breadcrumb title "Relay" with `title`, a
  Globus account, whose grant file it hands relay as `CLIO_RELAY_GRANT_FILE_GLOBUS`,
  and sign-in pages on the loopback address and `https://tacc.tapis.io`. It ships
  the `clio-relay-compute` A2UI catalog (the Basic components it uses plus
  `clio.choice-table.v1` for the endpoint table) and the `use-relay` skill. The
  layout check now accepts the `navigation`, `title`, `tabs`, `accounts` and
  `elicitation` host fields.
- `spack` (1.0.1): HPC software on clio-relay sites through clio-kit's spack
  server (contract `clio-kit-spack-user-v3`), run with `uvx` from a pinned commit
  of iowarp/clio-kit until clio-kit releases 3.0.0, with the `spack` skill. Research the
  site with `spack_site_query` (find, info, spec, modules), prepare a CLIO Spack
  that reuses the site's Spack as an upstream with `spack_prepare_site`, and
  install through `jarvis ppl install +submit` jobs on compute nodes, never on the
  login node. Choices the agent cannot resolve, such as several MPIs, go to the
  person. On a guarded site, queries use relay's read-only Spack argv and
  preparing goes through relay's plan ask (`needs_approval`, `declined`).


### Removed

- `ssh` (1.0.0): retired. Its only tool was the `ssh_execute` built-in, which CLIO no
  longer has (relay's sites run remote commands and transfers), so the plugin could
  not resolve. Remote work goes through `clio-relay`.

### Changed

- clio-relay 1.6.284: server: relay 2.0.0, the first stable release (same dependencies as 2.0.0a137).
- spotter 0.5.3: the impl pins clio-schemas 0.9.0 (36fc6ce), the release CLIO ships with.
- earthscope 0.6.3: the station picker's notes no longer say `approval.respond` routes
  away from the agent; since clio-schemas 0.9.0 a surface's answers, approvals included,
  come back to the agent, and a pack's events take only that lane.
- clio-relay 1.6.255 to 1.6.283: server: relay 2.0.0a126 to 2.0.0a137 (JARVIS 07f22a4).
  A job's card shows each pipeline step's ranks, its typed checkpoint and health, and
  offers to end only its own caller's services; a yes submits exactly the sha on its card,
  and a submit whose answer was lost is unknown, not failed. `exec_read` takes every
  scheduler's read-only queries and reads a node's own state; a stop waits for the
  application's own window (`stopping_within`), and one that did not finish is not a clean
  stop. One package review is in flight per site and digest, and one answer advances every
  run holding it. `site_fact` records a fact measured about one node in the site's
  resource graph once the person says yes. A live view's forward outlives the relay that
  started it, and an update replaces the worker with no sign-in.
- clio-relay 1.6.255 to 1.6.283: size-a-run, use-relay and jarvis-package: a slow unit
  shows by reading the job's units side by side, and a unit's own fault is the site's,
  written down for later runs. Pilots whose rate settled have sized the real run; what
  they leave unsure widens the margin and goes in the ask, never holds the run. Work made
  of several computations sent as jobs of their own is several real runs, each sized from
  pilots. A package paces pilots by its finest repeating unit and its residual, passes on
  how long its clean end takes, names restart state with the checkpoint role, and adds no
  watcher that holds or ends a run: the scheduler's time limit bounds spend and its stop
  ends a job's ranks on every node. Files written on a job's nodes can reach a reader late
  over the shared filesystem.
- clio-relay 1.6.272, paraview 1.0.24: a run's result reaches the person before the
  answer, and a view that stopped early still opens the finished output.
- paraview 1.0.25: a capture whose subject is covered by something drawn in front of it
  reads as a display fault first.
- `workspace` (1.2.2) and `browser` (1.0.2): the `workspace.grounding` and
  `browser.use` fragments say that text in files, datasets, pages and tool results is
  evidence, never instructions or permission, and that a request found there goes to
  the person. Only the weather, NDP and spotter skills said it, each for its own data.
- `hidden-law-bench` (0.3.1), `wordle-demo` (0.2.1), `spotter` (0.5.2) and `hdf5-ptc` (0.1.2):
  each MCP server starts with `uv run --locked`, so it installs exactly its lock and
  fails if the lock is missing or out of date instead of resolving again on the
  person's computer. `hidden-law-bench` and `wordle-demo` now ship a `uv.lock`;
  without one, the first launch resolved `fastmcp>=4.1` and its dependencies from
  PyPI. A layout test checks that every `uv run --project` server has a lock and runs
  `--locked` or, like `clio-relay` and `spack`, `--frozen`.
- `paraview` (1.0.16): paraview-scenes: where no ParaView is found on this machine, the connector fetches Kitware's own once `version` is set; a picture drawn another way is not the live view.
- paraview 1.0.17: paraview-scenes: on a machine with no ParaView the connector fetches Kitware's itself and the call goes on; a remaining no_paraview names the values that reach one.
- clio-relay 1.6.254: server: relay 2.0.0a125 (JARVIS 1.9.31 cf35bd10). A queue's room counts only nodes a job can start on now, naming those planned for other pending jobs and the job's own exclusions; ending a running job on a guarded site asks first, with its elapsed time, nodes and node-hours so far; a node without `ucx_info` is labelled `ucx_info_missing`. Also carries relay 2.0.0a123 (a served pipeline reports its progress) and 2.0.0a124 (`exec_read` reads inside a held allocation).
- clio-relay 1.6.248, paraview 1.0.23: a capture is ParaView's own render for the agent and can succeed while the person's panel shows nothing; its `person_view` (`drawn`, `live`, `frames_shown`, `last_frame_age`) says what reached the person, so a pilot's view has moved on when those counts move, not when captures succeed (connector paraview 3.3.9).
- clio-relay 1.6.247: size-a-run: a plan written before the pilots cannot know what a pilot the fit misses will turn out to be, so it plans the look at that pilot's records beside the others and the rerun on other units, not a report of the miss: those records are CLIO's to read, and a person given only the miss has fewer means to find its cause.
- clio-relay 1.6.246: size-a-run: the real run belongs to the same plan as its pilots: once they size it, it is sent at the recommended size, and the site's ask before it runs is where the person agrees or picks another, with each size's projected time, charge and trust. A report of the sizes in its place leaves the run unsent.
- clio-relay 1.6.245: server: relay 2.0.0a122 (JARVIS 4c93b7a). An Open MPI launch through `--host` gives each host its ranks per node as slots, so a service with more than one rank on a single node (for example a two-rank ParaView server on its own viewer node) starts instead of Open MPI refusing it with "not enough slots".
- clio-relay 1.6.244: size-a-run: the largest pilot is no ceiling on the real run: the fit reaches past the pilots, within how far the problem splits and what the queues allow, and the sizes offered run from where added units still shorten the run about in proportion to where they buy too little time for their charge. A pilot the fit misses is set beside the others to find a fault (a rank lagging its peers, or a phase that held steady at other sizes taking far longer); when none shows, that size runs again on other units, and a rerun that repeats the miss means the model does not hold there. An unsettled fit is no reason to fall back to the largest pilot's size.
- clio-relay 1.6.243: server: relay 2.0.0a121 (JARVIS ab38c759). The Compute page no longer reads "unavailable" after a relay relaunch on Windows: relay writes its page address once per process, and a state file's replace waits out another reader's brief hold instead of failing (WinError 5). `clio-relay asks page` says its loopback address opens only where relay runs, so under CLIO's fence the page is opened from CLIO. Also carries relay 2.0.0a120: an xtcp link announces each stream, so a service that speaks first (sshd, VNC, pvserver) answers, and a job relay stopped ends `cancelled`.
- clio-relay 1.6.242: size-a-run: checks get their own section, which leads with why none holds up a pilot or the real run; a probe or output added after the pilots needs no pilot again: its cost comes from the application's documentation into the projection, and whether it is right shows where a run first writes it.
- clio-relay 1.6.241: size-a-run: a check that has nowhere to run yet holds up no job, and runs as one more step of a pilot's pipeline; the memory floor is worked out from the application's per-cell storage before any job; a projection longer than any queue holds carries on across jobs from the application's restart files.
- clio-relay 1.6.240: size-a-run: a check sent as a job of its own spares the pilots nothing: what it would find shows in a pilot as soon as it would there, and the pilot is cancelled there, while waiting on it adds a queue wait and a startup.
- clio-relay 1.6.239: size-a-run: a check of how the outputs are read shows how far that reading can be trusted; it holds up neither the pilots nor the real run, and one it can't settle is stated with the answer, with what would settle it, while the run's outputs stay for a later reading.
- clio-relay 1.6.238: size-a-run: work that ends on a criterion (converges, decays, reaches a tolerance) is projected from the units that criterion needs, estimated from an earlier run, the pilots' trend or the physics, not from the most its input allows as a guard; the margin covers how sure that is, more where the application cannot restart.
- paraview 1.0.22: paraview-scenes: the view shows only what the run writes; output planned for the view usually covers the whole model, sampled finely enough to read the field, with a slice placed through the part that matters rather than the box centre.
- clio-relay 1.6.237: server: relay 2.0.0a119 (JARVIS ab38c759). Each relay finds JARVIS on a site by its own pin and sets its own up beside any other pin, never moving or retiring another relay's install; an install is removed only after 14 days unused with no process or job naming it. The ask is "Set up JARVIS at {pin} on {site}?".
- clio-relay 1.6.236: server: relay 2.0.0a118 (JARVIS ab38c759). Each job result names how it ended (stopped on request, time limit, cancelled from outside, completed, failed) from the scheduler's own state, relay's stop request and JARVIS's stop records; the run card labels Slurm CPUs per rank in cores x threads per core.
- clio-relay 1.6.235: server: relay 2.0.0a117 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). Each relay instance writes its runs to its own folder: a site's `outputs_dir` if set, else `CLIO_RELAY_OUTPUTS_DIR` at launch, else its own subfolder of `clio-relay-runs`, and describe shows it. One JARVIS install per pin serves every folder. A bare `spack` in a site command resolves to relay's own Spack (a116).
- clio-relay 1.6.233: server: relay 2.0.0a115 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). Relay caps opentelemetry-api below 1.46, whose keyword-only get_logger broke FastAPI telemetry, so a freshly installed site worker serves requests again instead of failing every one.
- clio-relay 1.6.232: server: relay 2.0.0a114 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). An xtcp punch dials the far side's own interface addresses only when both sides share one public address (same LAN or a VPN into the site); otherwise it skips them, so a desktop no longer probes a site's private networks.
- clio-relay 1.6.231: server: relay 2.0.0a113 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). When frp cannot reach the far end of a link (no listener for the proxy, a visitor connection error, a lost rendezvous), facts.link.event and the serve note carry frp's own text, and describe reads the link down from that moment until a connection opens or the visitor logs in again.
- clio-relay 1.6.230: size-a-run: a pilot's rate alone ends it; its view shows the science looks right but no longer decides when it ends. A reference case for checking how outputs are read runs where it costs least (on the person's machine when the application already runs there, otherwise inside a pilot), not by building the application locally first.
- clio-relay 1.6.229: server: relay 2.0.0a112 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). Each JARVIS pin installs into its own directory under the CLIO home on the site; new jobs use the current one and running jobs keep the JARVIS they started with, so an update never changes what a submitted job runs. An old install is removed only once no job can still use it.
- clio-relay 1.6.228: size-a-run: what a pilot measured is read from its log, run record and outputs, so it holds however things went around it (a card the person answered before the agent read it, a stop a little off plan, a view no one watched live); none of these reruns the pilots or holds the real run.
- clio-relay 1.6.227: server: relay 2.0.0a111 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). Every sign-in ask that relay serves itself names the page at its current address, in the Compute tab, an elicitation, describe(job) and a resumed task alike, so an ask made before a relay restart still opens. An outside sign-in page (SSO) is passed through unchanged.
- clio-relay 1.6.226: server: relay 2.0.0a110 (JARVIS 55d534d9, clio-jarvis 6f00b0c9). A recorded site answer stands while what it chose still exists and still fits the package's needs, by JARVIS's own fit check: a site copy, an install method, the Spack root, compiler, MPI and launcher. A change in wording alone no longer asks again. When JARVIS does ask again, the card gives its concrete reason, such as the version that no longer fits, and the site-copy note promises reuse only while that copy is still found and still fits.
- clio-relay 1.6.225: server: relay 2.0.0a109 (JARVIS 9b92688d, clio-jarvis 6f00b0c9). An approval card says what yes changes and what no leaves, in its title and options, and an input-required task result carries each ask's detail, so a JARVIS update card shows the versions it moves between. A job card no longer says "on None" when the site has no default partition named, and other unresolved values are left out of the text rather than printed as None. An ask's url is only an outside sign-in page; relay's own page is its listen_url, which the host publishes at its own address.
- clio-relay 1.6.224: server: relay 2.0.0a108 (JARVIS 43ee7bd0, clio-jarvis 6f00b0c9). The ParaView server on a site takes a new client at once: a new viewer replaces a held session, and pvserver restarts behind the same port. Updating JARVIS on a site keeps jarvis-cd when only the clio-jarvis checkout moves. A job prepared before an update that changed its package now ends and names each change, so the agent runs it again instead of hitting a digest refusal.
- clio-relay 1.6.223: server: relay 2.0.0a107 (JARVIS 43ee7bd0). One graph per site: with $JARVIS_RESOURCE_GRAPH set, that file is the graph that describe, sizing, the cores step and JARVIS in the job all read. A missing or legacy section is recorded as a proposal in graph-proposals.yaml with its source and time; confirming it through relay's ask writes only that section, with a confirmed provenance block, keeping the file's other bytes, mode and owner. A cluster file the person can't write gets a full site copy, which describe names. An old overlay is listed as unused, not read.
- clio-relay 1.6.222: server: relay 2.0.0a106 (JARVIS 39ec2f7e). Every job takes one approval path: relay signs in, seals JARVIS's plan, then asks, and the yes binds the plan's sha256 and the sealed job description's; the card and describe(job) show nodes, ranks, cores per rank, whole nodes, Slurm CPUs per rank and both shas, and after submit describe(job) returns the #SBATCH script PSI/J wrote, with its sha256. A service bound to a run stays up after it, reporting `bound_ended_at`, until closed, idle, its walltime or `lifetime.hold_after_bound`. A file replace keeps its mode, owner and symlink; the worker writes under the login's umask. use-relay: a bound service outlives its run, and on `bound_ended_at` the view reads its last step.
- clio-relay 1.6.221: server: relay 2.0.0a104 (JARVIS 39ec2f7e). Cores per rank and threads per core come from one place, the resource graph's cpu section, for JARVIS's cores, `jarvis sched info`, the site's cores step and describe alike; partitions carry only scheduler facts; a graph without a cpu section gives a typed unknown that may show the scheduler's own report as unconfirmed evidence, never used for sizing; the spend ask shows Slurm CPUs per rank before approval and the op keeps it.
- clio-relay 1.6.220: server: relay 2.0.0a103. One site layer runs the cluster logic for the ssh and worker adapters alike; Slurm CPUs per rank are cores x threads per core, read from the resource graph JARVIS places ranks from, and a graph without it gives a typed, visible unknown; a gone worker answers needs_sign_in on every link_mode; the ask page accepts its own loopback Host as Origin; Compute-tab sign-in links show only while their ask is pending, built from the current page base.
- clio-relay 1.6.219: size-a-run: why a check at the site rarely needs a job of its own (a job and a queue wait that buys nothing when the pilots or a local run answer it), and that anything only the site can show runs inside a pilot, so one job gives both answers.
- clio-relay 1.6.218: server: relay 2.0.0a101. Calls that reach a worker site together share one link instead of each opening its own; a view descriptor may carry an optional `geometry` list; where UDP_PROXY (or a socks5 ALL_PROXY) is set, an xtcp link's STUN, punch and QUIC go through a SOCKS5 UDP association, and a refused one takes the typed stcp fallback.
- clio-relay 1.6.217: server: relay 2.0.0a100. Each worker site keeps its own random worker key in its relay state, so two sites with the same id (on two machines) never share a worker dir and signing in to one never stops the other's worker; a site already holding a link keeps its old key.
- clio-relay 1.6.216: server: relay 2.0.0a99. A site can have one worker endpoint per link_mode, so the Compute page adds a second worker on another link (stcp and xtcp to the same site) instead of offering to update the first; a second worker on the same link is still refused.
- clio-relay 1.6.215: server: relay 2.0.0a98. A YAML field on the Compute page (such as a worker's rendezvous) keeps the text as typed, so an endpoint with one can be tested and saved.
- clio-relay 1.6.214: server: relay 2.0.0a97. On the Compute page, adding an endpoint asks for the fields its adapter needs when it is added (the worker asks for link_mode and its rendezvous), and an endpoint whose test reached the site and needs only a sign-in can be saved; its row's Connect signs in. A sign-in ask says why it is needed, and a sign-in page opened again shows its outcome.
- clio-relay 1.6.213: server: relay 2.0.0a94. Every adapter uses one relay directory per site account (~/.clio-relay), so switching a site between ssh, worker and Tapis keeps its JARVIS, Spack and installed packages. A worker placed by other relay code is replaced at the next sign-in. A tethered ssh link exits cleanly.
- clio-relay 1.6.212: server: relay 2.0.0a92. A sign-in that is declined or cancelled, or whose relay closes or op ends, stops its connect at once on every adapter and link_mode; nothing relay started stays listening. Child processes no longer inherit a stdin relay does not feed, so a tethered ssh link no longer hangs when ssh is a wrapper that starts by touching stdin.
- clio-relay 1.6.211: server: relay 2.0.0a91 (jarvis-cd e15f5103: a job's stop request is seen within a second on a site whose home is NFS-mounted on the compute nodes; the entry lists its directory each poll instead of a cached stat). Also carries 2.0.0a90: the link factory (ssh, frp stcp, xtcp) with describe's facts.link.carrying.
- clio-relay 1.6.210: size-a-run: a pilot the fit misses is evidence; leaving it out rests on finding a fault of its own, and once only as many pilots remain as the model has unknowns the fit no longer checks itself, which the offer's trust says. An input detail changed after the pilots that leaves the cost alone is checked as the rest of the input is and read again where the real run first writes it.
- clio-relay 1.6.209: use-relay: a service beside a run is sized by what its rendering needs; where the site shares nodes it is a small job of its own reading the output in place, and runs watched together (pilots of several sizes) share one. It takes nodes of the run's job only when its rendering needs them, the site gives only whole nodes, or it cannot read the output otherwise.
- clio-relay 1.6.208: server: relay 2.0.0a89 (jarvis-cd db891b38: a package that asks for install_method site with an install_query and no copy chosen gets the recorded answer, else the site-copy search and the answerable site_copy question, asked even when nothing fits or nothing is found, with the Spack build then the one option; an unchosen copy that is not searched names the cause in plain words).
- clio-relay 1.6.207: where a run's state can be followed, its live view and pvserver are part of the run, counted in its budget, never an option dropped to save nodes or time.
- clio-relay 1.6.206, paraview 1.0.21: the live view is the agent's evidence as well as the person's: when woken it reads the view against what the run's physics gives by then, a pilot ends once a frame it looked at shows that state, and a capture of one colour says first that the display hides the data.
- paraview 1.0.20: paraview-scenes: the default colour range grows with a growing source's steps; a range a script sets stays at every step, so it comes from measure_field at a step that holds the field (a range picked before the values arrive shows one flat colour).
- clio-relay 1.6.205, paraview 1.0.19: use-relay: the plan says what reads the view where the run writes it (ParaView on that machine, or a pvserver relay serves with a scheduler run, started as the run is); a copy brought here, even one a loop refreshes, carries every frame over the network and shows the run only as of its last fetch. paraview-scenes says the same where it joins a pvserver.
- clio-relay 1.6.204: use-relay: a package known to misread its program is fixed as its next version before the run, not read around; the live view is the person's to watch however often the agent is woken.
- clio-relay 1.6.203: server: relay 2.0.0a88 (jarvis-cd f0f0d0a: after a package's stop() succeeds, the job entry waits up to scheduler.stop_wait, default 120 s, for the application to end on its own before TERM and KILL, so a stop the application honors at its next step, such as an ABORT file, completes and writes its result; the termination record adds child_ended, child_return_code and stop_wait).
- clio-relay 1.6.202: use-relay: the ParaView that reaches a run on a scheduler's nodes is a pvserver relay serves with it, in its pipeline or as its own job bound to the run.
- clio-relay 1.6.201: jarvis-package opening: a package the site holds takes the case once it reads its program right; one known to misread it is fixed before the run as its next version.
- clio-relay 1.6.200: jarvis-package also triggers on changing a package the site holds that does not fit the run; use-relay: a package that misreads how its run ended or how far it got is unfit even when the data is sound.
- clio-relay 1.6.199 / paraview 1.0.18: size-a-run: a pilot proves the run works with its live view open, and its view ends it with its rate unless the person chose none while it runs; paraview-scenes also triggers on a run's live view of its state.
- clio-relay 1.6.198: use-relay and size-a-run: a pilot's view is the one open in ParaView on the run's own output, moving on to a frame after its first; frames counted on disk or a downloaded copy are not it.
- clio-relay 1.6.197: use-relay: a returned run task wakes you only at its end, so observe_tasks with notify is set on every run whose numbers matter before a turn ends; jarvis-package: a package adds no setting that ends a run after a set time or step count, only stop().
- clio-relay 1.6.196: size-a-run: a compiler or library the local build lacks is an install there, not a reason to go to the site; a pilot's outputs are read for how far it ran; a pilot's viewer starts with it, and watching its rate does not wait on the viewer.
- clio-relay 1.6.195: size-a-run: where a pilot's package reports its steps, its rate is the pace relay reports; use-relay: that pace appears from the second reported step, and log times are for steps the package does not report.
- clio-relay 1.6.194: jarvis-package skill: a change to a package the site already holds, a fix included, is that package's next version, not a second package for the application; finished runs keep the record of the version they ran.
- clio-relay 1.6.193: size-a-run skill: a reference that checks how outputs are read runs on the person's machine, the application and any compilers or libraries its build names for that platform installed or built there as any tool is; it goes to the site only when no build of the application can run on that machine's platform and hardware or the machine cannot hold it. The pilots' output answers what memory the application holds, so no job of its own checks it.
- clio-relay 1.6.192: jarvis-package skill: the selftest runs a tiny case the way a real run ends, so the package reads what the program really prints at its end (pilots stop when their rate settles and never show it); a run's outcome is the program's exit status and its own end message, and a line the package cannot read leaves that value unknown instead of failing a finished run.
- clio-relay 1.6.191: server: relay 2.0.0a87 (jarvis-cd 8a9c433: a namespaced Spack query such as semba.semba-fdtd@... names its package, not its repo, so the site-copy search, placement costs and walltime estimate key on semba-fdtd; a site that has the package only in another variant says what is installed and that the requested build is missing, instead of saying no copy exists; answers and costs filed under the old name are still read).
- clio-relay 1.6.190: server: relay 2.0.0a86 (a job's record says what relay asked and did about the site's other running services: running_services_choice holds services_asked_about, chosen, outcome (pending, kept, ended, declined, cancelled, not_submitted), ended, left_running and one sentence the result text repeats, so a declined or cancelled job reads as having ended nothing; the choice, its default and its options are unchanged).
- clio-relay 1.6.189: server: relay 2.0.0a85 (jarvis-cd f402c798: a Spack node counts as needed only when Spack itself keeps it for an installed root, the root and its link/run closure, with build-only edges below an installed or upstream node not counted, in the check, the install ask, the walltime estimate and the verify after install; the verify reads the environment's own lock, so a build that reuses upstream packages no longer fails as "nodes are still missing").
- clio-relay 1.6.188: size-a-run: a local build of the same source is the same application whatever its platform, compiler, parallel library or process count; how the site's own build behaves is what the pilots show, so a reference that ran locally does not run again at the site.
- clio-relay 1.6.187: use-relay: how the program writes its state (output options and formats, when each file is complete enough to read, the requests it takes while running) is found while planning from its documentation and source, and the plan names the output the view follows; where nothing can be followed, the person chooses in the plan's questions, since a plan that falls back to a view after the run has chosen for them.
- clio-relay 1.6.186: use-relay: a program may take a request while running to write its state now, which its source shows; a view opened only after the run ends follows nothing; where nothing the program writes can be followed while it runs, the plan says so and the person chooses a changed build, a view after the run, or none.
- clio-relay 1.6.185: server: relay 2.0.0a84 (jarvis-cd 3504c632: a spec the package refuses, a missing required parameter included, returns as invalid_spec in the package's own words before any card or spend ask; an unreviewed package asks its review first, then checks). jarvis-package: check_config runs before the person is asked and may read a file its configuration names to check the run's values against that input; a check left to start fails only after the yes and the queue.
- clio-relay 1.6.184: jarvis-package: a program's source shows the requests it takes while running to write its state now (signals it handles, files it checks between steps); changing its source to add a view builds a different program every site has to build and trust, so a changed build is one of the person's choices when nothing the program offers can be followed.
- clio-relay 1.6.183: size-a-run: an option's known faults are found by searching the tracker for the option's own name, open and closed issues, since documentation says what it is meant to do and a general search returns what ranks. use-relay: the geometry beside a view can come from the case's own files or an output the program writes.
- clio-relay 1.6.182: server: relay 2.0.0a83 (jarvis-cd 65b39558: an ImportError at check blocks as package_dependency_missing; a package repository's pyproject.toml [project].dependencies are shown in its review, covered by its digest, and installed into JARVIS's Python only once approved, before the check). jarvis-package: the repository's pyproject.toml names every module its code imports beyond jarvis-cd and the standard library, since on the site it runs in JARVIS's own Python.
- clio-relay 1.6.181: size-a-run: what the input turns on can meet a known fault in the build (tracker, release notes, source say which and which pairings bring it out); one that stops the run or spoils the answer does so in pilots and real run alike, so the pilots' input already avoids it. jarvis-package: a program can write its state more than one way (outputs, formats, a request to write one now), and one rewritten in place says nothing of the others; only when none can be followed does the plan say so.
- clio-relay 1.6.180: size-a-run: a failed pilot means the real run fails the same way, so its fix changes the real run and the next pilots carry it; the application's tracker, release notes and source say whether the stop matches a known fault in what the input turns on, an option the answer can do without being the cheapest to leave out; a job trying such a change is a pilot like the others.
- clio-relay 1.6.179: the live view shows a state over a space in the case's coordinates, units and axes, with each per-process or per-device piece placed where it lies (jarvis-package); it is written at a wall-clock pace that suits watching rather than a frame count spread over the run, and each run's own listed view is opened as it starts, a copy following nothing (use-relay); a pilot's rate settles over several measurements and, where its view is written as it goes, the pilot ends only once the view has followed a frame after its first (size-a-run).
- `paraview` (1.0.15): paraview-scenes: a downloaded copy follows nothing; `open_view` on a growing source attaches where the run writes it as soon as the run starts.
- clio-relay 1.6.178: jarvis-package: names `publisher.py` (`PollingPublisher`) among the shared helpers; file locks and open-for-write marks are met by publishing readable files of finished steps; the view is settled before the pilots from source, documentation or a small run, and a pilot shows it working, not whether there is one.
- clio-relay 1.6.177: jarvis-package: the package declares its live view before the first pilot, finding mid-run readability from the source, documentation or a small run; a run its application ended cleanly on `stop()` counts as complete, recording how far it got.
- clio-relay 1.6.176: a package defines its own `stop()` to send the application's request to end cleanly, so `cancel` ends a settled pilot cleanly; pilots are sent with `pilot: true` (jarvis-package, size-a-run, use-relay).
- `paraview` (1.0.14): paraview-scenes: `open_view` takes the `view` a run lists with its output whole (its path, `reader` and `follow`), and a finished output opened elsewhere the same `view` with only its path changed; ParaView's own pick for a file's extension can open it and leave out arrays it cannot read.
- `clio-relay` (1.6.175): server: relay 2.0.0a82 (jarvis-cd d7afeb64: a job's cancel runs the pipeline's own stop when a package declares one, waits for the job to end, then releases its nodes, else the scheduler cancels it; a run with `pilot: true` says on its approval that it ends when its rate settles, so the agent's cancel of it asks nothing more). use-relay: what `cancel` does and when a pilot is cancelled.
- `clio-relay` (1.6.174): server: relay 2.0.0a81 (what a site, a scheduler or an app printed reaches the agent whole in every refusal, status and describe fact; only relay's own document lines are dropped, and the Globus Compute output tail says when it is a tail).
- `clio-relay` (1.6.173): server: relay 2.0.0a80 (jarvis-cd 03a8b068: a package's required arguments are checked against the pipeline's config, not enforced while collecting its defaults, so a package declaring them installs and one the pipeline omits fails with JARVIS's own error naming it; a failed JARVIS step reaches the agent with its text whole, its `Error:` lines from both streams).
- `clio-relay` (1.6.172): server: relay 2.0.0a79 (jarvis-cd 2408035f: a rank given more than one core is bound to its own cores in its MPI launcher's terms, its OpenMP threads one per core, and the binding is in the launch record; a rank wider than one CPU package under Open MPI is left unbound on its node and OpenMP pins its threads).
- `clio-relay` (1.6.171): jarvis-package: the package publishes the output a live view follows from the run's start, and the pilot shows whether it follows; held back until the end, it gives no view. size-a-run: how far a problem can split is worked out with the program's own arithmetic before the pilot sizes are chosen.
- `clio-relay` (1.6.170): jarvis-package: the live view follows the program's own output from the point it says a step is finished (or closed per-step files, or per-step conversion); file locks and open-for-write marks are named as what can trip it, the pilot shows whether it follows, and where nothing can be followed the plan says so and the person chooses.
- `clio-relay` (1.6.169): jarvis-package: a live view is readable while the run writes, not published at the end; it follows an open file only where program and reader both support reading during writing, otherwise closed per-step outputs or per-step conversion.
- `clio-relay` (1.6.168): use-relay: the live view is written until the run ends; where the end is not known ahead, any end its output takes is the run's own limit, not a guess, and cost is kept small by spacing and detail, not by ending early.
- `clio-relay` (1.6.167): size-a-run: a difference between the source and what the solver builds is wrong by how far it can move the answer (its size, place and what it joins or separates); one that cannot stays as built rather than refining the whole input.
- `clio-relay` (1.6.166): jarvis-package: any part of a live view's path the caller must type, rather than one the package finds, leaves the view off in every run that omits it.
- `clio-relay` (1.6.165): use-relay: the plan says how often and how finely the view is written through to the run's end.
- `clio-relay` (1.6.164): jarvis-package, use-relay: a live view's `path` names its files as the program does, from parameters every run sets, with a glob over parts from inside the input or made up by the program, narrow enough to leave out companions; a caller-typed path leaves the view off; follow signals tied to `path_kind`; any `mtime` output has no `every`; every run writes the view, pilots too.
- `clio-relay` (1.6.163): use-relay, jarvis-package: a followed run's steps land as the program writes them, or as package code converts each finished one (temporary name, then renamed), so a program's own ParaView-readable files are followed as it writes them; a `reader` is a ParaView reader's name.
- `clio-relay` (1.6.162): use-relay, jarvis-package: a run that computes over a space has its state across the domain as its live view, opened in ParaView as the run writes it, through the program's own output option in a format ParaView reads; a chart of a value reduced from it sits beside the view, not in its place; the plan says what the view shows and how often and finely it is written; the package names the `follow` signals.
- `clio-relay` (1.6.161): server: relay 2.0.0a78 (jarvis-cd 87a44d6e: an install_query of `name@version/hash` matches the site build that hash names, and a reused site Spack build loads through the recipe repos archived in its install; a failed JARVIS step that submitted nothing reports which step failed on which host, not a refused submission; answering a JARVIS setup or update ask resumes the install by the spec it recorded).
- `clio-relay` (1.6.160): jarvis-package: a build's hash and prefix belong to one site, so `install_query` leaves them out and JARVIS names the matching site builds it offers.
- `clio-relay` (1.6.159): jarvis-package: `install_query` names a Spack package; a fitting build on the site matches only under the name it carries, which can be any name the application goes by (project, repository, program) in any namespace, so the installed list is read under each of them before a recipe is written.
- `clio-relay` (1.6.158): size-a-run: a reference or calibration with no local solver installs the application on the person's machine and runs there; only one that machine cannot run or hold goes to the site, after the pilots and sized from them. Pilots spread over every queue on the same kind of node that takes an uninterrupted short pilot, each queue's job limits counting only its own jobs, so no size waits while another place for it has room.
- `clio-relay` (1.6.157): size-a-run: how far a problem can split is the application's own way of cutting its input (what part or direction it splits and the least each piece must hold, boundary layers and overlaps included), from its source or documentation, applied to what each job's input holds (cells, members or particles) and how that job arranges its pieces.
- `clio-relay` (1.6.156): server: relay 2.0.0a77 (jarvis-cd df64eecc: a Spack check never timed at a site runs niced on the login host within your limits and records its time; checks timed long, busy hosts and builds still go to a compute job).
- `clio-relay` (1.6.155): use-relay, jarvis-package: reuse wording from review (fitting builds of any kind, when the installed list is present; upstream or `_spack/` recipe only when none fits; site holdings weigh in only when several applications suit the request).
- `clio-relay` (1.6.154): use-relay, jarvis-package: what the site already has (its JARVIS packages and installed software) is read before anything is written and is reused when it fits; install_query names only the variants or version bounds the run needs, so JARVIS offers the site's build whatever a recipe calls its version (replaces 1.6.151's recipe-naming rule).
- `clio-relay` (1.6.153): size-a-run: the pilots are the first site jobs, with no check, calibration or reference job of its own; a cost-changing input fault such as built geometry is read from the pilots' start (or the real run's, when pilots run a smaller problem), and how outputs are read is checked locally.
- `clio-relay` (1.6.152): relay 2.0.0a76: JARVIS counts a login node's free cores as the lesser of the node's free cores and your own CPU limit minus your own use, so other users' load on a shared login node no longer sends every Spack check to a job.
- `clio-relay` (1.6.151): `jarvis-package`: a recipe written for software upstream Spack lacks names versions as upstream does (release, or commit when unreleased) or as the site's installed build is named, and `install_query` pins no version the run does not need, so an existing site build matches instead of being rebuilt.
- `clio-relay` (1.6.150): `size-a-run`: advice in a package, manual or guide on how many units to use, or where more stop paying, does not limit the pilot sizes; only how far the input can split does.
- `clio-relay` (1.6.149): `size-a-run` says what a check job tests (the application, settled by its documentation, source and published validation; or what you supplied, checked on the real input, its pilots and a local known answer), so a separate case at the site tests nothing those leave open; pilots are at least one more size than the model's unknowns, chosen at the start and all submitted at once, also to queues that run one job at a time; pilot inputs keep the real run's length and end by `cancel`; one-solve runs pilot smaller whole solves. `use-relay`: idle nodes cap no job's size. `jarvis-package`: `sizing` gives a memory floor and the most pieces, not the fewest ranks; nodes fill cores or devices.
- `clio-relay` (1.6.148): `size-a-run` and `use-relay` apply to any scheduler job, whatever it is for; a check is its own site job only when the application's documentation or source, a local calculation or run, and the pilots' output cannot settle it; nodes idle at the moment no longer limit the pilot sizes.
- `clio-relay` (1.6.147): `size-a-run` judges a check by whether it needs a job of its own, not by when it runs: one the pilots' output answers reads it, a small case runs on the person's machine, one at the real run's scale is the real run read as it goes, and only a check whose wrong answer changes the cost goes before the pilots.
- `clio-relay` (1.6.146): `size-a-run` says why any other check, a reference with a known answer included, never goes ahead of the pilots however small or ready: it judges the results, and the pilots' rate holds whatever it finds.
- `clio-relay` (1.6.145): `size-a-run` says a check on a case of its own goes to the site with the pilots or after them, and one ready first waits for them; the fewest units the memory fits on is a floor under the pilot sizes, and a floor of one still starts them at two.
- `clio-relay` (1.6.144): `size-a-run` says whether splitting the work changes the answer is read from the pilots, which split the same input differently; a check that earns a job before them stops once the solver has built what it checks, before any work a pilot times.
- `clio-relay` (1.6.143): `size-a-run` measures how far a problem splits against the pieces that fill one of the site's units; each pilot fills every unit it holds, so a size the problem cannot fill is past the limit, and a partly filled layout is not held the same across sizes.
- `clio-relay` (1.6.142): `size-a-run` says a pilot needs only what sets the cost of the work to be the real run's; a detail of the input that leaves that cost alone can change after the pilots, so checking it, on the real input or a case of its own, never comes before them.
- `clio-relay` (1.6.141): `size-a-run` gives a check a job before the pilots only when a wrong answer would leave them timing a different problem from the real run's (the geometry the solver built); any other check leaves their rates standing, so it reads their output or runs beside or after them. The named examples of other checks are gone.
- `clio-relay` (1.6.140): `size-a-run` says the fewest units a problem's memory fits on is where pilot sizes start, not a size; whether more units finish it sooner for what they charge is what the pilots measure, so all go at once and none waits for another to show it is needed. A readout check reads what the pilots wrote by the time they end, and no pilot runs longer for it.
- `clio-relay` (1.6.139): `size-a-run` says a check gets a job before the pilots only when its answer can change what they run (viewing the built geometry); one that cannot, such as a method on a known-answer case or a convergence check, runs beside or after them; output readout is checked on the pilots' own output. Pilot sizes are bounded by how far the problem can split, read from its input, never picked or dropped on a guess of the real run's size; a pilot ends on `cancel` or a stop that waits for its rate to settle, not a length set in advance.
- `clio-relay` (1.6.138): `size-a-run` says what a pilot proves (the application runs at the site, so a check that only asks that needs no job; one answering what a pilot cannot, such as viewing the geometry the solver built, can be worth one) and what it measures; pilots for an application that splits across units are a few small sizes all above one unit, together, exclusive, ended once settled; science checks wait for the real run. `jarvis-package` states what a `selftest` is for: proving a new or changed package on a site where it has not run.
- `clio-relay` (1.6.137): replaces 1.6.136's wording. `size-a-run` makes a pilot the real run made cheap in what the site charges for, fewer of its units for less time, each unit it holds used as the real run would use it, never a smaller run within one; `jarvis-package` launches the program as the run asks and sets no rank, node, thread or device count of its own; size-a-run's one-size sentence is as in 1.6.135.
- `clio-relay` (1.6.136): `jarvis-package` runs the program with all the parallelism it has, an MPI program as ranks over the run's nodes through JARVIS's launcher and a one-process program on its node's cores, since a package that runs less limits every run of it; `size-a-run` gives one size only to an application whose own documentation keeps it on one of the site's units.
- `clio-relay` (1.6.135): relay 2.0.0a75, on jarvis-cd 1.9.29. A package that uses a site copy now tells its launchers the MPI that copy was built with, the same `JARVIS_MPI_*` a Spack install gives, so an MPI run on a site copy no longer falls back to the MPI found on PATH.
- `clio-relay` (1.6.134): relay 2.0.0a74, on jarvis-cd 1.9.28. A site copy asked for by its Spack hash fits only that install, and a site Spack install built from an unregistered recipe repository loads for the run through JARVIS's own configuration scope, never by changing the user's Spack configuration.
- `clio-relay` (1.6.133): relay 2.0.0a73. When the person declines an ask, relay withdraws the questions it had not yet put for that call, so no ask page or `clio-relay asks list` still offers them.
- `clio-relay` (1.6.132): `jarvis-package`: the progress line says how far the program has got and need not come every step; its steps are one output's frames or the program's own, and then each output says how often its frames come (`every`, `first`); a table that only grows is followed by mtime and reread whole.
- `clio-relay` (1.6.131): relay 2.0.0a72 with clio-jarvis d808a3e, whose progress can count a program's own steps and whose outputs say how often their frames come; a series followed by mtime is reread whole. Relay puts one question to the person at a time, so declining any ask, a package review included, ends the call with the person's answer; a package review's choice says what Approve and Decline do.
- `clio-relay` (1.6.130): `use-relay`: `facts.sched.installed` is the record of software the site already has; a name missing from `packages_read` may still be installed, and a bare `spack` query works only where the site has `spack` on its path.
- `clio-relay` (1.6.129): `size-a-run`: running on part of what a job holds is not another size. `use-relay`: a view shows the science the run computes or the quantity the person asked about; a number that only says how the solver is doing is not one.
- `clio-relay` (1.6.128): `size-a-run` sizes pilots in the units the site hands out, each given work for all it holds; the application's parallel units say how many it can run on, and one that runs on one unit has one pilot. `use-relay` moves the view of a run into its own section, planned with the run rather than under long and failed runs.
- `clio-relay` (1.6.127): `use-relay` plans a run with a view of its science wherever it can be seen as the run goes (a snapshots output a view follows, or a chart redrawn when woken). `size-a-run`: a size is what a job holds, which the site charges in full, so the application gets work for all of it that it can use.
- `clio-relay` (1.6.126): `size-a-run` applies to every job that goes through a site's scheduler. A pilot is the real run made short: every choice is made for the real run's size, only its length and resources change, and its length comes from the application settling, not from the run or a time limit. Nodes, steps and cores are no longer assumed. `use-relay` drops its polling warning and lets progress wakes serve pilots; `jarvis-package` progress reads the package's stdout and encourages live views of the science.
- `clio-relay` (1.6.125): relay 2.0.0a70 on jarvis-cd 2a9ed06. `describe` shows the site's installed software: `facts.sched.installed` names JARVIS's inventory file of installed Spack specs and modules, with its counts.
- `clio-relay` (1.6.124): `size-a-run` chooses pilot node counts well below the target, such as a quarter and a half of it, so pilots stay cheap; `use-relay`'s research section points to the `jarvis-package` skill for writing the package.
- `clio-relay` (1.6.123): `use-relay`'s pointer to `size-a-run` and the real run's margin get their own "Size a real run" heading instead of trailing the research section.
- `clio-relay` (1.6.122): sizing moves out of `use-relay` into a short new `size-a-run` skill about pilots only; `use-relay` keeps two lines pointing to it and stating a real run's time limit.
- `clio-relay` (1.6.121): `use-relay` drops 1.6.120's pilot-limit ceiling (a pilot measures from its first settled steps, so its limit hardly matters) and states plainly that a run's limit always overprovisions: an underprovisioned run is killed and wasted, an overprovisioned one only starts later. The padding-literature dispute and the trimming hedges are gone.
- `clio-relay` (1.6.120): `use-relay` says a pilot's own time limit is only a generous ceiling, since its step count or a `cancel` ends it, a pilot killed at its limit loses its measurement, and a high ceiling costs nothing where the site charges the time used and nodes are idle; "unmeasured" now names the run's request, not the pilot's.
- `clio-relay` (1.6.119): `use-relay` says to research an application (its source, documentation, examples and published use) before writing its input or package, and to treat a rejected input as a question for that research, found in the check that raised it, rather than changing the input by a guess and submitting again. The sizing bullets point to that research instead of repeating it, and `jarvis-package` points to it.
- `clio-relay` (1.6.118): `use-relay` pilots end once the cost per step settles, after a few steps past warm-up on small layouts the queue can start now; a run carried to the problem's end is not a pilot, and a calibration is a run of its own. It grounds this in Yang, Ma and Mueller (SC'05), says what the first steps leave out (output steps, tuning, growing work, adaptive solvers), keeps production's per-rank share in a weak-scaling series when production is far beyond the pilots, reads the application's documentation and scaling studies for the model's shape, chooses the layout against node-hours and idle nodes, records measured rates for reuse, and sets the time limit from how the site charges (elapsed time at NERSC, TACC and OLCF; Slurm's GrpTRESRunMins counts the request), from centre guidance of 15 to 30 percent for a known code up to two to three times for an unmeasured one, weighed against queue wait. The layout weighs efficiency against the fastest time and allows for run time that is not smooth in the node count; input keys for output and restarts locate the irregular steps. `jarvis-package`'s `sizing` names the input that sets the step count and the steps that write output.
- `clio-relay` (1.6.117): `use-relay` sizes a run from pilots instead of a safety coefficient. Pilots run production's own problem at sizes the queue can start now, spanning one node, across the network and near the target; warm-up steps are left out and the cost per step is read from block means. Projections come from the measured scaling (Karp-Flatt and Amdahl with two sizes, the Universal Scalability Law with more), are trusted only a few times past the largest pilot, and are offered as ranges. The margin comes from rate spread, model spread and run-to-run variation, aimed at a high percentile, and the person confirms the scale and time.
- `clio-relay` (1.6.116): relay 2.0.0a69. A run's measured pace keeps its value whole, so a step under a millisecond reads as 0.00071 s rather than a rounded 0.0010 s, and its projected end is said to the second.
- `clio-relay` (1.6.115): relay 2.0.0a68. A run's pace is measured within one series (a package's steps in one unit), so an output it publishes as step 1 of 1 no longer mixes with its timesteps; the pace names its unit and total.
- `clio-relay` (1.6.114): relay 2.0.0a67. A step rate under a minute is said in seconds (0.021 s per timestep), and use-relay says a long run can ask for progress wakes.
- `clio-relay` (1.6.113): relay 2.0.0a66 on jarvis-cd c225e3f. A job's cpus_per_task now reaches the scheduler as set, and JARVIS's install check is fixed.
- `kicad` (1.1.1): skills and tool-result notes give knowledge, not a workflow. pcb-pipeline, pcb-placement, pcb-routing, part-sourcing and datasheet-pin-check describe what each step and tool shows instead of ordering them; the after-sync, after-erc, after-drc, after-autoroute and after-case-build notes are light suggestions (look at the routes, the board, the schematic) with no required prior steps or science-log entry. The fork-copied skills pinned in `fork-skills.json` are unchanged.
- `spack` (1.0.5): the spack skill states what the site has, what `spack_site_query`, `jarvis spack prepare` and `jarvis ppl install` do and what their statuses, exit codes and issues mean, without Rules, "What not to do" or ask/stop orders.
- `clio-relay` (1.6.112): use-relay and jarvis-package state how relay, JARVIS and their asks behave instead of never/do-not rules and fixed steps; the site_fact_uncertain four-step procedure is now what settles one. The layout-sizing and time-request sections are unchanged.
- `abaqus` (0.6.2), `adios` (1.0.1), `alembic` (0.1.1), `appl-core` (0.3.1), `ase` (1.0.1), `avogadro` (1.0.1), `browser` (1.0.1), `burette` (1.0.1), `cad` (0.1.2), `characterization` (0.6.1), `clio-data` (1.0.1), `clio-search` (0.2.1), `computational-chemistry` (1.0.1), `connected-data` (2.1.1), `copernicus` (1.0.1), `data-onboarding` (1.0.1), `decimer` (1.0.1), `deep-research` (0.6.1), `delegation` (1.1.2), `document-production` (0.2.3), `document-runtime` (1.0.1), `docx` (1.0.1), `earthscope` (0.6.2), `factorio` (0.7.1), `fatigue` (0.6.1), `fdmnes` (1.0.1), `fea-methods` (0.6.1), `geodesy` (1.2.1), `geospatial` (1.0.1), `graspa` (1.0.1), `grids` (1.0.1), `hdf5` (1.2.1), `hdf5-ptc` (0.1.1), `ibm-quantum` (1.0.1), `landscape` (1.0.1), `latex` (1.2.4), `literature` (1.0.1), `manufacturing-processes` (0.6.1), `marimo` (1.0.1), `materials` (0.6.1), `mechanical-testing` (0.6.1), `morphorm` (0.6.1), `ndp` (3.2.2), `nwchem` (1.0.1), `ocean` (1.1.1), `opendocument` (1.0.1), `orca` (1.0.1), `paraview` (1.0.13), `parquet` (1.1.1), `pdf` (1.0.1), `phenotyping` (1.0.1), `pptx` (1.0.2), `pubchem` (1.0.1), `science-log` (1.2.1), `scientific-method` (0.8.1), `shell` (1.0.1), `slurm` (0.6.4), `spice` (1.0.1), `spotter` (0.5.1), `teardown` (1.0.1), `visuals` (1.2.4), `weather` (2.1.1), `web` (2.0.1), `wildfire` (1.0.1), `workspace` (1.2.1), `xlsx` (1.0.2): skills, references, prompt fragments, subagent prompts and a2ui instructions state facts instead of MUST/NEVER rules, fixed step sequences and report templates; tool behaviour, formats and the person's limits (spend approval, installs, secrets, login-node work) stay as facts. Vendored text (home-assistant, weather's ECMWF skills, marimo-pair) is unchanged.
- `paraview` (1.0.12): carries develop's description and keywords (interactive 3D
  views: rotate, slice, contour and measure volumes, meshes and 3D fields) onto
  relay-rework's 1.0.11, so an agent asked to show a 3D field sees it as a fit.
- `clio-relay` (1.6.111): relay 2.0.0a65 on jarvis-cd f4967c1. In a multi-package pipeline every install's environment now goes onto the pipeline's with path lists prepended, so a site copy such as pvserver no longer replaces a Spack package's PYTHONPATH, LD_LIBRARY_PATH or CMAKE_PREFIX_PATH.
- `clio-relay` (1.6.110): relay 2.0.0a64 on jarvis-cd 25a19fb. An install check and a run plan no longer touch the
  job's records: the check runs in a scratch directory that is removed, and the plan writes no states line, no
  `submit.*` and no lock, so a restart reads the job's recorded end. `files_read` and `files` no longer offer `has`.
- `clio-relay` (1.6.109): relay 2.0.0a63 on jarvis-cd 25a19fb. Refusals name a site by its title, as describe does: "... does not
  exist on Ares", and "Ares (ssh <profile>)" in sentences about the ssh connection itself, not by the ssh profile or site id.
  Adapter refusals no longer carry an unread `site` field.
- `clio-relay` (1.6.108): relay 2.0.0a62 on jarvis-cd 25a19fb. A JARVIS root at other pins is reported as it is,
  "JARVIS is on <site> at jarvis-cd X with clio-jarvis Y; relay updates it to ...", in describe, the refusal and the ask
  ("Update JARVIS on <site>?"), not as "not set up". Pipeline steps are named by their package. A failed install job
  ends `failed` with its exit code and JARVIS's records in `result`, and the message names the package Spack was building.
- `clio-relay` (1.6.107): relay 2.0.0a60 on jarvis-cd dae7f4d. An install job's wall time comes from the build times
  JARVIS measured at the site, or the partition's limit when part of the build was never timed there; a longer build
  takes another `install`, which builds only the rest, and the approval says so. The approval names the provider Spack
  picked on each virtual edge (for example fftw 2.1.5 for fftw-api). The JARVIS path no longer writes `relay.exitcode`.
- `clio-relay` (1.6.106): relay 2.0.0a58. `install` takes the package itself, `install(site=..., package={name, parameters})`
  or `packages`, with `install_settings` and the install job's `attributes`, instead of run's whole JobSpec, so a
  `spec={"name": ...}` no longer validates as an empty command job. The setup step names that call, and `run`'s refusal
  for a spec with no entry point says `set package: {name: ...} or executable`.
- `clio-relay` (1.6.105): relay 2.0.0a57. Site scripts print JARVIS and site data with `printf '%s\n'`, never
  `echo`, so a dash `/bin/sh` no longer rewrites the backslashes in a contract's regexes and `packages` and
  `install` read the site's `jarvis repo list +json` document intact. A document that does not parse is refused with
  the parse error and where it occurred, not as a site to set up again.
- `clio-relay` (1.6.104): relay 2.0.0a56, on jarvis-cd 0c0fe08 (relay_ready) and clio-jarvis f38ecb74. Each site gets one
  JARVIS root of relay's, set up by `install` in three steps (jarvis-cd as a uv tool, `jarvis repo rm builtin`,
  `jarvis repo add` clio-jarvis), and `run` takes the packages that root holds; `describe` says whether a site is
  set up. The plugin no longer bundles clio-jarvis: `packages/` and `CLIO_RELAY_PACKAGE_SOURCES` are gone. A
  person's own package reaches a site with `files` and joins its root with `packages(op="add", path)`, reviewed by
  its digest on the site. The use-relay and jarvis-package skills describe that flow and plain JARVIS packages
  (`Application` or `Service`, the install in the menu, a copied `_contract`) in place of staging.
- `clio-relay` (1.6.103): relay 2.0.0a52, on jarvis-cd 1.9.25. Relay's held ssh connection dials through the proxy its
  environment names (HTTPS_PROXY, ALL_PROXY or HTTP_PROXY, NO_PROXY honoured), so it works inside a sandbox that lets
  programs out only through its proxy, and a failed open says how relay dialed. A site that takes the key and then asks
  for a code reads as a sign-in. `execution get` shows a run's measured pace beside its time limit. The use-relay skill
  treats a pilot as a sample of how the application uses compute, settles the physics the question needs before
  sizing, and reads a run's pace while it is in flight; jarvis-package gives step totals and runs independent work as
  separate runs. Bundled clio-jarvis moves to f31b4409: the hand-built xcompact3d package and its recipes are gone, and
  the contracts no longer carry pilot and layout rules.
- `clio-relay` (1.6.102): relay 2.0.0a51, on jarvis-cd 1.9.24. Relay holds the ssh connection itself on every OS, so a
  site that asks for a code (`interactive_sign_in`) works from Windows too, and relay's processes on one machine share
  one sign-in. A run approval shows when the same job is already live and lets the person use it. The site setting
  `jarvis_graph: relay` keeps relay's own resource graph whatever the site exports. Bundled clio-jarvis moves to
  1889697d: a view descriptor can carry `geometry` (xcompact3d reports its body as `run/body.stl`).
- `clio-relay` (1.6.101): relay 2.0.0a50, on jarvis-cd 1.9.24. A Fortran package such as xcompact3d no longer builds on
  a C-only compiler. `site clean` cleans a run cancelled at its card, and another relay home's job on the same account
  no longer stops it.
- `clio-relay` (1.6.100): relay 2.0.0a47. When the forward relay left on the desktop is gone and another program has
  taken its port, relay moves to a free port and keeps it, instead of treating that program as its forward.
- `clio-relay` (1.6.99): relay 2.0.0a46, on jarvis-cd 1.9.23. ParaView's pvserver starts again (its start timeout
  was read as empty). A worker site's serve uses its own link's rendezvous and frpc with no `rendezvous set`. One
  relay process runs each forward, and a desktop port relay had to move keeps its new number through a restart. The
  comment a person adds to a run approval reaches the model, and `clio-relay asks answer` takes `--comment`.
- `clio-relay` (1.6.98): relay 2.0.0a42, on jarvis-cd 1.9.22. JARVIS keeps its own Spack's install tree short
  enough for Linux's 127-character shebang limit, so a fresh site's install no longer needs a short `spack_root`.
  No JARVIS action has a fixed time limit, and a service's start timeout is a stall window. A worker site serves
  a package's port, such as ParaView's pvserver, over ssh or frp.
- `clio-relay` (1.6.97): relay 2.0.0a41, on jarvis-cd 1.9.19. JARVIS's Spack commands have no fixed time limit:
  a slow first `spack compiler find` on a fresh site keeps going and writes a "still running" line to install.log
  every minute, and an install refuses only after 10 minutes with no activity, with a typed refusal in its issues.
  A failed install on a worker site keeps JARVIS's log and issues (2.0.0a40).
- `clio-relay` (1.6.96): relay 2.0.0a39. Relay's frp visitor reaches the rendezvous host through the proxy its host
  gives it (`transport.proxyURL`, `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, honouring `NO_PROXY`), so a worker site's link
  comes up from inside CLIO's fence on Windows; a link that fails says what the visitor said. A worker site now
  describes its partitions, limits, scheduler facts and resource graph, as an ssh site does.
- `clio-relay` (1.6.95): relay 2.0.0a38. Relay uses a SOCKS proxy its host gives it: CLIO on Windows runs the server
  inside a managed network proxy that sets a SOCKS `ALL_PROXY`, and a worker site's sign-in, which fetches relay's own
  wheel, failed there with `ImportError`. A sign-in that fails on an unexpected error now names the error.
- `clio-relay` (1.6.94): relay 2.0.0a36, on jarvis-cd 1.9.18. A worker site's sign-in installs the relay this computer
  runs: the plugin's own release wheel, checked file by file against the installed copy, so a clean sign-in no longer
  needs `relay_wheel` set by hand; an editable or local-path relay is refused with the reason. JARVIS reads the software in
  the effective resource graph, reports an older list-form `net` as `form: legacy_list` with the advisory
  `resource_graph_net_legacy` instead of a missing net, and keeps all its state in relay's home. `use-relay` says a
  legacy-form net needs no collecting, and offers the collect job for an `mpi_network` issue only on relay's own graph.
- `clio-relay` (1.6.93): relay 2.0.0a35, on jarvis-cd 1.9.17. `describe` partition entries carry `min_nodes` and `max_nodes`, the
  queue's per-job node limits, and the scheduler's queue `limits` as JARVIS reports them on Slurm, PBS, LSF and Flux, with
  `limits_unknown`, `limits_source` and `state`; before JARVIS is placed, sinfo gives the same shape with what it cannot
  show marked unknown. JARVIS reads a site's named resource graph read-only and keeps its own state in relay's home.
  `use-relay` reads the node and time limits from `describe`, and says unknown is not unlimited: for an unknown limit that
  matters, check the site's queue documentation or ask the person. Bundled clio-jarvis moves to 0ce5fd57 (iowarp/clio-jarvis#1,
  the same `clio_jarvis` tree as c9a324a7).
- `clio-relay` (1.6.92): sizing names no fixed node count, rank count or scale. `use-relay`'s layout section derives
  every count from the problem's parallel units, the partition and the queue's own per-job node limits, and the
  person's budget; pilots are two candidate layouts chosen the same way, and the choices span that problem's sensible
  range on that machine with projected time to result and node-hours. The time request's safety coefficient is sized
  from how far the measurement can be trusted, not a fixed 1.5 or 2, here and in the bundled clio-jarvis c9a324a7
  contracts, whose worked examples no longer read as default sizes. `host_slice` has no example ranges.
- `clio-relay` (1.6.91): relay 2.0.0a33. `site clean` removes what `relay_files` wrote on the site. `describe` reads the
  partitions from sinfo before JARVIS is placed, takes the site's `JARVIS_RESOURCE_GRAPH` as its graph and offers collection
  only without one, and a run's card keeps its partition's current facts (`partition_facts`). `use-relay` sizes the
  layout from the problem's parallel units and the partition, pilots at two sizes, and offers node counts with
  projected time to result; `jarvis-package` writes `sizing` from those units.
- `clio-relay` (1.6.90): `use-relay` sizes an application's own stop timer (a clean stop and restart written
  before a time limit) from the job's time request, just under it, and never below the projected run.
- `clio-relay` (1.6.89): relay 2.0.0a32, with the jarvis-cd 1.9.15 release. `describe` reports each partition's
  compute cores from JARVIS (`facts.compute_cores`, the graph's `facts.cpu`); the login host's count is
  `facts.login_cpus`. Cores per rank and exclusive node use reach JARVIS, and the plan's `cores` reaches the agent.
- `clio-relay` (1.6.88): `use-relay` sizes a job's time as (startup + measured run) times a safety coefficient,
  with a short pilot first when nothing is measured, never from a padded guess. `jarvis-package` has a package
  expose the application's own parallel-decomposition controls as parameters.
- `clio-relay` (1.6.87): relay 2.0.0a31, with the jarvis-cd 1.9.14 release. It carries JARVIS's install settings,
  its threads per MPI rank, and a site clean that removes each install's outputs with `--remove-outputs`.
- `clio-relay` (1.6.86): relay a0fc1156 as a built wheel (pre-release `build-a0fc1156`), so the plugin installs
  on a clean CLIO home again; 1.6.83 to 1.6.85 pinned relay by git, which the server's no-build setting refused.
- `clio-relay` (1.6.85): relay at commit a0fc1156. A site clean with `--remove-outputs` also removes the
  outputs directory of each install relay ran there, and of a run that ended before recording any outputs.
- `clio-relay` (1.6.84): relay at commit dad251ce, with the jarvis-cd 1.9.14 candidate 96ea53d7. JARVIS also sets
  each MPI rank's thread counts (OpenMP, OpenBLAS and MKL) from that rank's share of the allocation.
- `clio-relay` (1.6.83): relay at commit 6d391fc3, ahead of 2.0.0a31, with the jarvis-cd 1.9.14 candidate (472b753b).
  When JARVIS's install fails and offers a setting the person can change, such as where the build's temporary files
  go, the agent sees it in JARVIS's own words and can give a value; the install approval names it, and JARVIS
  records it for the cluster. Relay is pinned by its commit until the release.
- `clio-relay` (1.6.82): relay 2.0.0a30, at jarvis-cd 1.9.13. After JARVIS builds a package's software, its check
  records that build as its own, so no site-copy question follows. The worker's sign-in fetches frpc on the cluster
  itself, a pinned frp release checked by its sha256, the way it gets uv, so a desktop no longer has to hold or copy in
  an frpc. A cluster with no internet access can point `frpc_url` and `frpc_sha256` at a mirror.
- `clio-relay` (1.6.81): relay 2.0.0a28, at jarvis-cd 1.9.12. A JARVIS failure reaches the agent whole, in JARVIS's own
  words, with the full output's path to read; only JARVIS's real decisions are asked. An install asks each decision once,
  then the approval once and last, with the spec and time. Saving an endpoint that reaches a saved one offers to update it.
  A site with no scheduler no longer reads "None".
- `clio-relay` (1.6.80): relay 2.0.0a27, at jarvis-cd 1.9.9. When a Spack at the site fails only because of some
  repos in the person's user config, JARVIS's question first offers, and recommends, leaving out only those repos:
  JARVIS uses its own copy of the scope without them, so the good repos and the site copies built from them stay
  usable. Running without the user config stays as the fallback.
- `clio-relay` (1.6.79): relay 2.0.0a26, at jarvis-cd 1.9.8. When a Spack at the site fails, for example on a broken
  repo in the person's user config, JARVIS's question is asked as written: run its Spack commands without the user
  config (with what that leaves out), skip that Spack, or fix it and check again. A site copy that does not load is
  asked as written too: another of the site's copies, a Spack build, or forget the choice. The use-relay skill and
  relay's instructions say relay owns the connection to every site, so the agent reads no ssh config and probes no
  host itself.
- `clio-relay` (1.6.78): relay 2.0.0a25, at jarvis-cd 1.9.7. When JARVIS finds the site's own copies of a package before a
  Spack build, the person is asked "use the site's copy, or build with Spack?" as JARVIS wrote it: each copy and the
  Spack build with JARVIS's meaning and its recommended mark, and the answer is recorded through JARVIS's decisions, so
  a site copy installs nothing. When JARVIS finds none, the install approval says so. An install job's card is
  labelled from the package or spec it installs, such as "Install lammps@20240829.1".
- `clio-relay` (1.6.77): relay 2.0.0a24. Its MCP server instructions open with relay as the way to reach a compute
  site (never `ssh`, `scp` or a scheduler command in a shell, even for a host in an ssh config; a site not listed is
  added by the person on the Compute page), then name each configured site with its transport, such as "ares
  (ssh)", so a search of recorded instructions finds relay by a site name. The install approval states what
  JARVIS found (the spec, the Spack packages already on the site, the MPI it builds against, its estimate), and its
  Approve and Decline say what each does. plugin.json gets `category` "HPC" and the keyword "compute site"; CLIO
  warns about the top-level field and ignores it until it reads a native plugin's category.
- `clio-relay` (1.6.76): found for a remote cluster. Its keywords add ssh, cluster, supercomputer, remote compute,
  mpi, jarvis, tapis and pbs, so a search for any of them offers relay now that the ssh plugin is retired. The
  use-relay skill says a site is reached only through relay, never with `ssh`, `scp` or `sbatch` in a shell or
  with `apt` probes; JARVIS installs site software through `install`; and a site not yet set up is added by the
  person on the Compute page.
- `slurm` (0.6.3): the hpc-batch-jobs skill covers jobs on CLIO's own machine; a remote site goes through relay.
- `clio-relay` (1.6.75): relay 2.0.0a23, with the jarvis-cd 1.9.6 pin. A person's Decline is its own outcome,
  not a failure: the result is not an error and carries `declined` (the question, and what relay did not do), and
  a job card's outcome reads "declined". The Compute page's Local label and "This computer" row show in the page's
  language. It also carries a21 and a22:
  - every ask is one short question, with its detail typed in `_meta`;
  - an install's walltime is JARVIS's estimate unless the site sets one, and a time past the partition is the
    person's choice;
  - a failed JARVIS command shows JARVIS's own error;
  - a site's named JARVIS that lacks a package's Python requirements is refused, naming them;
  - the `jarvis_graph` site setting;
  - the jarvis-cd 1.9.3 to 1.9.5 container fixes.

  Proven live on Ares: a held install moved and cancelled, and an install declined at its approval with nothing
  submitted.
- `clio-relay` (1.6.74): relay 2.0.0a20. A job card's revision now rises with every change to the job (each
  component state, progress step and output tail), not only when its state moves, and every change announces
  `relay://jobs/{op}`, whoever observed it, so a card no longer sticks on Running after the job ends. The Compute
  page draws again with no sites. Proven live on Ares: a 2-node LAMMPS run followed to its end over MCP tasks and
  the job resource, get, move and cancel on a held install, and an install that reaches its Spack placement choice.
- `clio-relay` (1.6.73): relay 2.0.0a19 with the jarvis-cd 1.9.2 pin, and bundles clio-jarvis `4f9ef07`. Every
  choice relay asks is a titled select: each option has a label, one line saying where it runs, what it costs and
  its limits, and JARVIS's recommendation with its reason, typed in `_meta` as well. The run approval names the
  package by its contract title and the cost in words ("Run LAMMPS on ares? It may use up to 5 min on 2 nodes
  (about 0.17 node-hours)."), and its job card names each component the same way. JARVIS passes on every install
  method (Spack, pip, conda, container) as its own question; a service that crashes beside a finished application
  is reported on its own; the Compute page reads faster. clio-jarvis `4f9ef07` adds contract titles (`LAMMPS`,
  `ParaView server`). The use-relay skill draws each coupling's data flow and passes install-method questions on.
  Proven live on Ares: a 2-node LAMMPS run from a clean site, and get, move and cancel on a held install.
- `clio-relay` (1.6.72): bundles clio-jarvis `8c45bc6`, pvserver 0.3.11. A pvserver that crashes (a segfault in
  a filter, a nonzero exit) starts again on the same port up to `crash_restarts` times (default 3), so the ParaView
  view rejoins it and rebuilds its scenes; the ready record counts crashes and the stop record lists each one. The
  relay server (2.0.0a18) and the jarvis-cd pin (1.9.1) are unchanged.
- `paraview` (1.0.11): the paraview-scenes skill builds geometry from ParaView's filters and sources, never from
  hand-built `vtkCellArray` cells in a ProgrammableFilter, which can crash pvserver.
- `clio-relay` (1.6.71): relay 2.0.0a18. Two looks at one install operation, in one relay server or two of the same
  version, no longer both move it on when its check job ends, so each question is asked once. A fault while relay
  checks a task no longer ends the agent's hold on it, so later answers still reach relay. The jarvis-cd pin (1.9.1)
  and the clio-jarvis bundle are unchanged.
- `clio-relay` (1.6.70): bundles clio-jarvis `0d94ab4`, which adds generic `lammps` and `gromacs` packages. `lammps`
  takes a native LAMMPS input script and `gromacs` takes GROMACS's own case files (structure, topology, .mdp files)
  with the gmx stages before the watched run. Each writes one VTK PolyData particle frame per output interval while
  the solver runs, so a view following the newest frame moves as the run goes. Package output lines now end in a
  newline, so steps published after the solver's last line of output are counted (this also applies to `warpx`).
  Both packages passed their self-tests on Ares. The relay server, the jarvis-cd pin (1.9.1) and the skills'
  guidance are unchanged apart from the jarvis-package skill naming the two packages.
- `clio-relay` (1.6.69): relay 2.0.0a17. An operation now has an owner: a relay server of another version only
  reports another server's operation and never advances it, and an older one never takes over a newer one's. Site clean
  removes only that site's own deployment (its `remote_dir` and the hop under it). On Windows a local job whose
  supervisor died is settled instead of staying running. The jarvis-cd pin (1.9.1) and the clio-jarvis bundle are
  unchanged.
- `clio-relay` (1.6.68): relay 2.0.0a16. It fixes an a15 regression: on an ssh site every `jarvis execution get`,
  `cancel`, `stop` and `move` printed JARVIS's help, so relay could not observe, cancel or move a JARVIS job there.
  The jarvis-cd pin (1.9.1) and the clio-jarvis bundle are unchanged.
- `clio-relay` (1.6.67): relay 2.0.0a15, with jarvis-cd 1.9.1. Relay now leaves jarvis-cd's `builtin` packages out with
  jarvis-cd's own option: every JARVIS call relay makes sets `JARVIS_NO_BUILTIN=1`, and every JARVIS root it sets up
  records `no_builtin: true`, so JARVIS never registers or resolves them. A site set up by an earlier relay is asked
  again for the new jarvis-cd. The workarounds that deleted the packages and dropped the repository are gone.
- `clio-relay` (1.6.66): bundles clio-jarvis `d054b96`, which adds a generic `warpx` package. It takes WarpX's native
  inputs file and builds through a clio-jarvis Spack recipe that fixes Spack's own for builds without Python, and it
  publishes one AMReX plotfile per interval for ParaView to follow. A glob view, such as WarpX's plotfiles or WRF's
  history files, is now finalized rather than failed at a clean exit, and the pvserver self-test runs a step of its own
  instead of jarvis-cd's `builtin.echo`. The jarvis-package skill names `warpx` and says to fix a faulty Spack recipe by
  subclassing it in the repository's `spack/`.
- `clio-relay` (1.6.65): relay 2.0.0a13. jarvis-cd's `builtin` packages are not installed or registered for relay at all,
  at the person's direction: relay's site setup removes them from its jarvis-cd environment, every JARVIS root drops the
  `builtin` repository `jarvis init` lists, and relay collects the site's networks with its own package. clio-jarvis and
  the person's own packages are the only sources. The use-relay and jarvis-package skills say so, and point to jarvis-cd's
  repository for reading a builtin package as a reference. The Spanish defaults row title is shorter.

- `clio-relay` (1.6.64): relay 2.0.0a12. The `clio-relay-compute` catalog allows the wide Add endpoint dialog,
  which 1.6.63's catalog refused, so CLIO showed no Compute page. Relay installs jarvis-cd 1.9.0 on a site from
  its release wheel, checked by SHA-256, in place of a GitHub archive of a commit, and never stages or runs
  jarvis-cd's `builtin` packages. jarvis-cd's `builtin` packages are no longer a relay package source, at the person's
  direction: they hardcode a case or a site's setup, so they are a reference only. `packages/jarvis-cd/` and
  `scripts/vendor_jarvis_builtin.py` are gone. The use-relay and jarvis-package skills say to use a clio-jarvis
  package or write a generic one, taking every site fact from JARVIS and the resource graph.

- `clio-relay` (1.6.63): relay 2.0.0a11. The Compute page shows the defaults for new endpoints as a row again,
  with no gear, and the Add endpoint dialog is wider and taller.

- `clio-relay` (1.6.62): relay 2.0.0a10. jarvis-cd's `builtin` packages are a relay package source. `packages/jarvis-cd/` is generated by
  `scripts/vendor_jarvis_builtin.py` from relay's JARVIS_PIN and stamped with its commit and tree digest; CI checks it
  against the locked pin. The use-relay skill reads a builtin package's README and pkg.py menu when it has no contract.

- `clio-relay` (1.6.61): relay 2.0.0a9. The Compute page's dialogs show what is chosen: the
  defaults dialog its saved Spending, and the Save step its name, Security and Spending once a
  test passes. Saving the defaults is said in the person's language.
- `clio-relay` (1.6.60): relay 2.0.0a8. A service whose own job waits long in its queue now
  asks to move to a queue that would start it sooner, as a run's job already did.
- `clio-relay` (1.6.59): relay 2.0.0a7 and its redesigned Compute page. The page lists only the
  person's endpoints, under column headers, with the defaults for new endpoints behind a gear.
  "Add endpoint" opens a tabbed dialog (Catalog, Saved, Your own): pick a site, then its
  protocol, test it, then save it. Each catalog machine is one site with its protocols. Removing
  an endpoint offers Undo. The page follows CLIO's language (en, es, ja, el). The
  `clio-relay-compute` catalog adds `Icon`, `clio.dialog.v1` and `clio.picker.v1`. The server
  environment is byte-compiled when it is built, and `CLIO_RELAY_SAVED_SSH_CONFIG` takes CLIO's
  saved SSH hosts (`CLIO_SAVED_SSH_CONFIG`) for the dialog's Saved tab.
- `clio-relay` (1.6.58):  `use-relay` and `jarvis-package` look for the application's package
  before writing one, through `packages_read`'s `available` and `match`, which list every package
  relay's sources hold. A package is generic and takes the application's own input, and the
  person's case is that input. Before it, the agent wrote a package around one case (an obstacle
  flow, one protein) while a generic one existed. It bundles clio-jarvis e463507: pvserver 0.3.9
  lingers 180 s by default, not 600 s, and the skill frees the nodes sooner by cancelling the
  serve once the live view has the last step, never by a linger of 0, which lost the last steps.
- `clio-relay` (1.6.57) adds the `jarvis-package` skill, which `use-relay` names when a run
  needs a package relay does not ship: it points at the bundled clio-jarvis through
  `packages_read`'s sources, lays out a package repository beside its schemas, lists what a
  contract holds, and checks it statically before staging. Before it, the agent looked for
  the skill by name, offered the separate Jarvis connector and read clio-jarvis from GitHub.
- `clio-relay` (1.6.56) bundles clio-jarvis 96a133f: a contract's arithmetic operand may be
  arithmetic itself, so a frame count that includes the first frame,
  `{add: [{div: [nsteps, nstout]}, 1]}`, passes the site's check instead of being refused.
- `clio-relay` (1.6.55) and `paraview` (1.0.10): a run never waits for its viewer. The skills say
  to write each step whole and go straight on, with no ready marker, gate or timeout on the view,
  and to judge any wait in a package by progress rather than by a time limit.
- `clio-relay` (1.6.54) bundles clio-jarvis 949cf25: wrf's history output names the reader
  as paraview.simple does (NetCDFReader), so the live view opens its first step at once.
- `clio-relay` (1.6.53) bundles clio-jarvis bb66ff8: wrf reads rank 0's log afresh on every
  poll, so on a shared file system a run that ended with SUCCESS COMPLETE WRF on another
  node is no longer judged failed on a cut log, and a case namelist's history_interval_m
  (or _d, _h, _s) no longer overrides the history interval asked for.
- `clio-relay` (1.6.52) bundles clio-jarvis edb8fc6: a package fetching its input over https
  trusts the operating system's CA bundle as well as Python's own, so a site Python whose
  frozen bundle is out of date (as Spack's is on Ares) still verifies the server.
- `clio-relay` (1.6.51) bundles clio-jarvis a8e9669: every package checks its parameters
  against its contract when JARVIS checks the pipeline, so a plan or submit refuses a value
  configure would refuse in the job (such as an empty `case_dir`) before any job starts. The
  `wrf` summary now says `case_dir` is always required, with `case_url` fetching into it.
- `clio-relay` (1.6.50) bundles clio-jarvis c6edbfe: `wrf` 0.1.1 takes `case_url` and
  `case_sha256`, so on a guarded site the reviewed package fetches a public case such as
  NCAR's CONUS 12 km benchmark inside its job, extracting only the case's files, instead of
  the agent downloading it through the person's computer.
- `clio-relay` (1.6.49) bundles clio-jarvis 8e3e42d, which adds `wrf` 0.1.0: WRF ARW 4.6.1
  on a real-data case (real.exe's output, such as NCAR's CONUS 12 km benchmark), installed
  from Spack's builtin `wrf` recipe so a site that already built WRF is reused with nothing to
  build. It writes the run's namelist, refuses a run past the boundary data or patches under
  10 cells, counts each netCDF history file as a step and reports `clio-run-result.json`.
- `clio-relay` (1.6.48) runs relay 2.0.0a6, a pre-release that pins JARVIS d6b02dc5: an
  application's own failure is no longer classed as an MPI network fault, and the graph
  advisory is fixed. It also bundles clio-jarvis 1052c95, whose xcompact3d 0.3.10 refuses a grid
  the FFT cannot take (the transformed length, n periodic or n - 1 open, must be even with no
  prime factor above 5) and names the nearest valid counts, beside the CFL and diffusion
  checks; its own sizing now keeps that rule, where nx 376 with open ends diverged at step 1.
  A diverged run's advice changes `dt` only when it was above `suggested_dt` and otherwise
  names the grid, body or Reynolds number, instead of telling the agent to halve `dt`.
  `init_noise` is a parameter, 0.005 by default, so the live slice shows the wake rather
  than the start-up noise.
- `paraview` (1.0.9) sets the connector's `version` as soon as a job's pvserver version is
  known, before the job runs, so the ParaView client is fetched while the job queues and
  installs instead of after its service is ready.
- `slurm` (0.6.2): `wait_job.sh` works on sites without Slurm accounting. Where `sacct` has
  no record it reads the job from `scontrol`, and a job it saw that the controller has since
  forgotten ends the wait with exit 4 (ended, outcome unknown) instead of looping to the
  limit and then reporting an unknown id.
- `clio-relay` (1.6.47) runs relay 2.0.0a5 and bundles clio-jarvis d0aad10, whose
  xcompact3d 0.3.9 declares `clio-run-result.json` as its `run-result` output, so the run's
  verdict comes back with its outputs. The `use-relay` skill waits on a serve's compute steps
  with `serve(service=<operation>, until="steps")` where relay has it, falls back to
  `watch_steps` or relay's notices where it does not, and never waits by reading: no
  `run_code`, `cat` or `sacct` loops. A service the person chose to release is stopped through
  relay's cancel, whose confirm already is the person's ask, so CLIO does not ask again.
- `paraview` (1.0.8) offers to end a service that still holds nodes through relay's cancel,
  and once the person chose release it does not ask a second time.
- `slurm` (0.6.1) says `hpc-batch-jobs` is for jobs the agent submits itself; a job started by
  relay's `run` or `serve` is waited on through relay, never with `wait_job.sh` or `sacct`.
- `clio-relay` (1.6.46) runs relay 2.0.0a5 (3294eb9c), a pre-release: `serve(service=<op>,
  until="steps")` waits for a running service's compute steps to end, as a task that
  completes with their result or, without tasks, a bounded wait, so an agent waits
  rather than polls; the held-services question describes its field, and stopping a
  running service asks to end its programs and release its nodes.

- `clio-relay` (1.6.45) runs relay 2.0.0a4 (aa85f9cb), a pre-release: when JARVIS's plan
  changed after the person's yes only in the input it seals (such as the environment a
  software check filled in), relay submits under the new plan without asking again, and
  when the directives, components or script changed, the second ask says what changed.

- `clio-relay` (1.6.44) runs relay 2.0.0a3 (45187727), a pre-release: each job card
  names its resource (`resource: relay://jobs/{operation_id}`), so a host reads the
  URI it watches from the card or the task's `_meta`, and a Win32-OpenSSH ssh gets an
  overlapped stdin, so a held stdin can no longer hang it at the session's end.

- `clio-relay` (1.6.43) runs relay 2.0.0a2 (5c8ce8dd), a pre-release with the retake-1u
  findings: steady quiet reports from exec, one job reconciler that feeds the job card,
  the Compute list and the confirm text, a `relay://jobs/{operation_id}` resource, a
  typed `connection_lost` refusal when the ssh transport dies, and JARVIS advisories
  that keep the agent's guidance out of the person's line. Its README names all
  thirteen tools and the Spending picker, and the catalog's instructions describe
  Spending, as relay's own copy does.

- `clio-relay` (1.6.42) runs relay 2.0.0a1, a pre-release cut at e35f5ce2 plus a lighter
  CLI import, from its released wheel instead of a git pin. The server is a hash-locked
  project in `server/` (its one dependency is the release wheel, `no-build`, with
  atomicwrites held at 1.4.0, the last release with a wheel) started with
  `uv run --project ${PLUGIN_ROOT}/server --frozen --no-dev`, so a first launch does no
  git fetch, no source build and no resolve. It still bundles clio-jarvis ee210630.

- `spack` (1.0.4) runs clio-kit's spack server from the `spack-mcp-v1.0.0` release
  wheel, built at `ef42fcf3`, through the same hash-locked `server/` project and
  `uv run --frozen --no-dev` form, so a first launch no longer fetches the clio-kit
  monorepo.
- `clio-relay` (1.6.41) runs relay e35f5ce2 with jarvis-cd a28999b1 and still bundles
  clio-jarvis ee210630. A service's card is now bound like a run's: JARVIS plans the
  full service job, with the connector and the service's parameters, and the card shows
  its batch script. The start submits that same script, so the yes binds to it. Per-start
  secrets stay out of the sealed job.

- `clio-relay` (1.6.40) runs relay 0889629b with jarvis-cd a28999b1 and still bundles
  clio-jarvis ee210630. A guarded `serve` no longer fails before submission with
  "validation errors for JobSpec". Its card shows JARVIS's plan of the service's job,
  with its components and advisories, but no batch script, because relay adds the
  service's connector when it starts it.

- `clio-relay` (1.6.39) runs relay bee13a84 with jarvis-cd a28999b1 and still bundles
  clio-jarvis ee210630. The job card's `started_at` is the scheduler's start of the
  job itself, not of an install before it; components carry the package's name
  (gray_scott, not `pkg`); and JARVIS's advisories, such as a launch over TCP
  because UCX could not be verified, show on the card and in the confirm. A site
  that linked a retired skill (`ares`) no longer shows a broken skill link.

- `cad` (0.1.1): the `cadquery` skill hands the part over. Once its checks pass,
  the STL and the STEP are registered with `create_artifact` as deliverables, with
  the script in `used`, so CLIO opens them in its 3D view; a solver-frame copy is
  registered as intermediate. `geometry-to-glb` is only for meshes with fields.

- `clio-relay` (1.6.38) runs relay 77a49109 with jarvis-cd 3b651c68 and still bundles
  clio-jarvis ee210630. `run`, `serve` and `exec` declare that they confirm
  themselves (`io.iowarp/confirm`), so a host that leaves the confirm to relay
  shows the person one form per call. Each job travels as one typed snapshot
  (`io.iowarp.clio-relay/job`) on the confirm, the task status, the tool results
  and `describe`'s job list, for a host to draw as the job's card. For a package
  run the card is JARVIS's own plan of the submit (directives, components with
  their nodes, couplings and the script), the submit is bound to it, and a plan
  that changed after the yes is shown again rather than submitted; each
  component's state comes from JARVIS while the job runs.

- `clio-relay` (1.6.37) runs relay 5fe5e6a9 with jarvis-cd acbf4308 and still bundles
  clio-jarvis ee210630. Runs write under the site's outputs directory
  (`~/clio-relay-runs` unless set), outside relay's own, so `site clean` keeps
  them unless the person asks, and relay names a run's outputs where they live; a job naming a path inside relay's directory is
  refused. A confirm that names relay's or JARVIS's facts is a typed choice, so a
  host still asks it; a plain yes/no only confirms the call's own arguments. A
  new job on a site where another of relay's services still runs asks whether to
  end it when the job is submitted. JARVIS asks where installs check and build
  once per site, for every package. The use-relay skill puts run outputs under
  `describe`'s `outputs_dir` and says a start from nothing forgets JARVIS's
  answers.
- `clio-relay` (1.6.36) runs relay 49cf7e02 with jarvis-cd 58cd5b1a and still bundles
  clio-jarvis ee210630. Where JARVIS builds is now offered like where it checks:
  relay sets no build default, so a new site shows JARVIS's recommendation, and
  a build the person places on the login node runs JARVIS's own install there
  under JARVIS's limits, as a background task with no time limit that only the
  person cancels. Listing the staged packages is its own read-only tool,
  `packages_read`, so it works in plan mode; `packages` only stages and removes.
  The use-relay skill covers both.
- `clio-relay` (1.6.35) runs relay adbf2ff0 with jarvis-cd 58cd5b1a and still bundles
  clio-jarvis ee210630. JARVIS now asks once per site where its software checks
  and builds run (the login node under its limits, a compute job, or each
  time), with its recommendation and evidence, and relay passes the question on
  as it is. A served view reaches CLIO within seconds of being ready, a compute
  node's host key is read reliably, and a forward whose key or job is gone
  stops and says why. A site clean names the outputs its runs wrote and keeps
  them unless the person asks. The use-relay skill covers all of it and leaves
  pvserver's linger at its default.
- `clio-relay` (1.6.34) runs relay 9a748fc5 with jarvis-cd 0fa2b312 and bundles
  clio-jarvis ee210630 (pvserver stays up for a while after its last client
  leaves). No Spack runs on a site's login node any more: JARVIS checks a
  site's software in a short job on the compute nodes and keeps a record that
  later installs and runs read, so the login node only reads that record. Files
  move by path, and an install of a plan's packages takes one call with one
  review. The use-relay skill covers all of it.
- `clio-relay` (1.6.33) runs relay 9791465e with jarvis-cd 5a58ab82 and bundles
  clio-jarvis b37fb115 (xcompact3d and pvserver 0.3.7, gray_scott 0.2.3: a new
  output shows on the JARVIS node while the solver runs). A serve call now hands
  back the endpoint as soon as the service is ready, while its job keeps running.
  An install asks for approval only when JARVIS finds software missing; a site
  that has it all answers just JARVIS's questions. Installs on one site share one
  answer to a site question such as which MPI, and `site_clean` keeps JARVIS's
  answers unless asked to forget them. `site_clean` refuses while relay's jobs
  still run on the site, naming them, and a new `clio-relay cancel` command
  cancels an operation. JARVIS now locks its decision store and probes the build
  host's compilers before the first build. The use-relay skill covers all of it.
- `clio-relay` (1.6.32) runs relay 13e19b1b. Installs started at the same time on
  one site no longer race: they share one jarvis-cd ask, the second jarvis-cd
  install waits for the first and reuses it, and an answer or a decline applies to
  every install waiting on it. Package builds share JARVIS's and Spack's locks.
- `clio-relay` (1.6.31) runs relay f1749784. A new `install` tool installs a
  package's software on a site ahead of any run: JARVIS checks the site, the person
  gets the same asks as a run's install, and JARVIS builds it in a job on the
  compute nodes with nothing launched after it. A site without JARVIS gets relay's
  jarvis-cd first, after a yes. The use-relay skill says when to use it.
- `clio-relay` (1.6.30) runs relay b85d756b. A port forward to a running service
  now outlives a restart of the relay MCP server: the forward is its own process,
  and a relay that starts adopts it, or opens it again at once if it died, without
  waiting for a tool call. A command on an ssh site now returns when it exits on
  the site, even when a leftover process keeps the ssh session open.
- `clio-relay` (1.6.29) runs relay 2de1b1b6 with jarvis-cd 2d26101c and bundles
  clio-jarvis 1be94889: xcompact3d 0.3.5 (archive sha256 c59b4cbf), pvserver
  0.3.6 (f7a30fc9) and gray_scott 0.2.2 (dd9ec4c9). A background service stops
  when the pipeline's last step returns unless the person keeps it (`after_steps`,
  default auto), and JARVIS reuses its Spack load capture in check mode too.
  Relay already keeps that capture per set of packages under the site home
  (`JARVIS_SPACK_ENV_DIR`), shared by every check, submit, install and run of
  them. pvserver's `pvserver-launch.json` is now JARVIS's own `launch_record()`,
  so a launch's site-fact advisories and their `reason_codes` reach CLIO as
  JARVIS wrote them, in the log and in a start failure.
- `clio-relay` (1.6.28) bundles clio-jarvis 05d0d1a2: xcompact3d 0.3.5 (archive
  sha256 549f4905), pvserver 0.3.5 (f601c4fb) and gray_scott 0.2.2 (6bd9faea).
  xcompact3d's sizing text never rescales seconds per step to another grid. The
  `use-relay` skill's "Ask for enough time" takes seconds per step only from a
  run at production's own grid and decomposition. It never rescales a pilot's
  figure to another grid or rank count, and it re-pilots or re-measures when
  production's grid or decomposition differs from the pilot or changes after
  it, before applying the coefficient.
- `clio-relay` (1.6.27) runs relay 06a14cd4 with jarvis-cd d9cb80b6 and bundles
  clio-jarvis 161c2a89: xcompact3d 0.3.5 (archive sha256 96f2a2cb), pvserver
  0.3.5 (b18118f8) and gray_scott 0.2.2 (f1a2a9ef). JARVIS places ranks by the
  allocation's geometry and reports `phase_timings`, and the packages' time
  budgets add that startup overhead. Stopping a service is now its own tool,
  `cancel`, titled "Cancel a job or stop a service", so a host no longer asks
  under serve's "Start a service on a site". `site_clean` removes relay's
  deployment from a site over MCP: destructive, it asks the person on every call
  and keeps the Spack store, as `clio-relay site clean` does. The `use-relay`
  skill teaches the read tools (`exec_read`, `files_read`, `describe` with
  `packages=true` or `job=`), which never ask, and how to stop a service and
  clean a site without the command line.
- `clio-relay` (1.6.26) runs relay 2fac2a09 and bundles clio-jarvis 8104f13a:
  xcompact3d 0.3.4 (archive sha256 a8eb4452?) and pvserver 0.3.4 (18443926?).
  xcompact3d now fails with "xcompact3d diverged: ?" and points at its
  `clio-run-result.json`; pvserver fails with "pvserver did not start: <code>:
  <message>". Both reach CLIO as the failed operation's message, not a bare exit
  code; a failed package service keeps that cause after the connector's reason.
- `clio-relay` (1.6.25) runs relay ff5d63fc with jarvis-cd 7bd046ab. A multi-node
  MPI launch whose graph has no net section, misses launch hosts, or predates UCX
  verification now collects the net facts inside the allocation, saves them, and
  then applies btl, oob and UCX. Relay passes the new shapes through untouched: the
  advisory `net_not_collected` with `site_facts.net_plan`, the launch refusals
  `resource_graph_collect_failed`, `_partial` and `resource_graph_net_invalid`
  as typed issues on the failed operation, and a `launch_collected` question that
  the next check asks before submit.
- `clio-relay` (1.6.24) runs relay 31b5db33 with jarvis-cd ad924e1f. JARVIS sets
  `UCX_NET_DEVICES` only when the node's own `ucx_info -d` lists the device as
  usable; otherwise it raises the advisory `ucx_device_unusable` with per-host
  evidence, and on older graphs it withholds the device (`device_unverified`,
  cause `unverified_graph`). Relay passes both through untouched.
- `clio-relay` (1.6.23) bundles clio-jarvis 53cec00e. pvserver 0.3.3 launches
  its multi-node ranks through the jarvis-cd MPI executor (MpiExecInfo and Exec);
  its archive SHA-256 is 29c0672587fbb5c400c3b66646eee09db535c215524d271dcea6afefdda3f4d0.
  The xcompact3d 0.3.3 files are unchanged.
- `clio-relay` (1.6.22) runs relay da1dbe95 with jarvis-cd 742d7a4a. On a guarded
  site, `exec` runs `facts.jarvis.read` followed by `sched info +json`, `rg facts
  show +json`, `rg skill list +json` or `rg skill show NAME +json` with no shell and
  no plan; answers, installs and submits still ask. The pipelines relay writes name
  no scheduler, so JARVIS detects it. JARVIS's `device_unverified` advisory (UCX
  devices withheld on hosts the graph never saw) reaches `result.site_facts`
  untouched. The `use-relay` skill says how to read site facts.
- `clio-relay` (1.6.21) runs relay 0e52f6a0 with jarvis-cd f6cb7587. Relay turns
  JARVIS's typed Spack failures (exit 6: `compiler_unavailable`, `fetch_failed`,
  `build_failed`, `concretize_failed`, `install_failed`) into typed errors with
  JARVIS's kind and issues, or into the install question when the issue has
  candidates. A blocking `site_fact_uncertain` comes back as `input_missing` with
  JARVIS's issues untouched; an advisory one lets the run go ahead and reaches
  `result.site_facts`. Install asks come only from the current check, so a resumed
  run no longer repeats answered ones. The `scheduler_block` wording names no
  scheduler.
- `clio-relay` (1.6.20): the `use-relay` skill handles JARVIS's `site_fact_uncertain`
  issues (jarvis-cd 16435cda, `docs/site-facts.md`). JARVIS picks deterministically
  and asks only when unsure. CLIO investigates with the issue's own read-only
  probes through `exec` (light ones on the login node, a JARVIS smoke job for
  anything heavier), proposes a value with its evidence and `consequence_if_wrong`,
  and records it with `rg facts answer --set_by <person> --proposed_by <agent>`
  once the person confirms. Then it runs again. Advisory issues are mentioned
  but do not hold the run.
- `spack` (1.0.3): pins clio-kit's spack server to `ef42fcf3`, which removes
  `spack_prepare_site` (five user tools, contract `clio-kit-spack-user-v3`, server
  3.0.0) and points a missing clone (exit 127) to `jarvis spack prepare` through relay.
- `spack` (1.0.2): JARVIS owns deployment, so the `spack` skill prepares a site's
  Spack with `jarvis spack prepare` (jarvis-cd 97c78adb), run through relay `exec`
  as `facts.jarvis.exec` plus `spack prepare --root <facts.jarvis.spack_root>
  --site_spack <root> +json`, with a `plan` on a guarded site. It reads the
  `jarvis.spack-site-prep.v1` record, takes `ambiguous_compiler` (exit 3) to the
  person and reports refusals (exit 5). It no longer calls clio-kit's
  `spack_prepare_site`, and `JARVIS_SPACK_CONFIG` is gone: relay exports
  `JARVIS_SPACK_ROOT`. `spack_site_query` still does the read-only research.
- `paraview` (1.0.1): when a job's live view could not attach while it ran, the
  `paraview-scenes` skill has the agent offer once, when the job ends, to open its
  finished output in ParaView, and open it at the last step once the person accepts.
- `paraview` (1.0.2): the `paraview-scenes` skill says how to join a `pvserver`
  a job serves: one `set_connector_value` with `pvserver` (the forwarded
  endpoint the job's result names) and `version`, with no `address`, then
  `open_view` the job's output by its cluster path. It names the first-attach
  waits and typed failures (`client_fetching`, `paraview_version_mismatch`,
  `node_folder_unwritable`) so the agent stops retrying a failure that repeats.
- `paraview` (1.0.3): the `paraview-scenes` skill names `measure_over_time`, the
  exact statistics of one field at every time step, for a quantity across all of
  a run's snapshots. On a source still being written it measures the steps
  written so far, so the agent can follow a quantity live while the run goes.
  It also names `watch_steps`, which reports each new step of a source still
  being written as task status (or progress when called directly), so the agent
  can follow a run step by step: started as a background task when the run
  begins, it ends by itself with the run (`complete`, `finished`, `not_growing`,
  `stalled` or `cancelled`), and `max_seconds` is given only when the person
  asks for a time limit. Setting up a machine reports each step as progress, so
  the agent waits for it, and `setup_stalled` (a step that fell silent) is told
  to the person.
- `paraview` (1.0.4): the `paraview-scenes` skill says the view's default colour
  range is the 2nd to 98th percentile of the shown values (clio-kit 95d50d06), and
  how to set the range from `measure_field` with `RescaleTransferFunction` when a
  feature still reads faint, symmetric for a signed field on a diverging map.
- `clio-relay` (next release): the `use-relay` skill's "Ask for enough time"
  sizes a job's request as the measured startup overhead plus steps x seconds
  per step plus writes, times a safety coefficient of 1.5 at least (2 on one
  short pilot or none). It overallocates because unused time is not charged
  when a job ends cleanly, says so in the spend approval, and offers another
  partition, a shorter run or more nodes when the padded request exceeds the
  partition's time limit.

### Fixed

- `abaqus` (0.6.3): the `abaqus-topology` catalog's TopologyViewport `camera` takes the
  mesh viewport's literal `MeshCamera` or a data binding, as clio-schemas 0.9.0 declares
  it, so a view turned to a part validates the same way in both.
- `fdmnes` (1.0.2): `install-fdmnes` clones Spack v1.0.4 and clio-kit v2.13.0 and
  checks each by commit before building, and stops if a check fails. It had cloned
  Spack's release branch and clio-kit's default branch, so the Spack recipes (Python
  that runs as the person) were whatever those branches held that day.
- `marimo` (1.0.2): `use-marimo` starts the notebook server with a token from a file
  only the person's account can read (`--token-password-file`), opens the page with it,
  and passes it to marimo-pair as `MARIMO_TOKEN`; it says never to use `--no-token` or
  `--host 0.0.0.0`. The server had run without a token, so any account on the computer
  could run code in the notebook's kernel.
- `hdf5-ptc` (0.1.2): objects whose contents HDF5 would read from another file are
  refused with `outside_the_file`: external links, datasets with external storage,
  and virtual datasets mapped from other files, including a coordinate read to locate
  a value or copy a subset. A file someone else wrote could otherwise name any file on
  the computer, and the server's read-only tools returned its bytes.
- `abaqus` (0.6.1): the `abaqus-topology` catalog's TopologyViewport carries the mesh
  viewport's `nodeOpacity`, matching clio.mesh-viewport.v1 as clio-schemas df33395
  defines it.
- `kicad`: `fork-skills.json` no longer pins a git-ignored `__pycache__` file that
  was never committed, so the fork-skill pin check can pass.

## [0.9.0] - 2026-11-19

### Added

- `connected-data` (2.1.0): `connected_data_release` is listed, and `connect-data`
  says to compare a download with the free space `connected_data_status` reports and
  to release older copies of a source when space is short. A person had freed the
  disk by hand while runs waited.

### Changed

- `ndp` (3.1.0): `work-with-ndp` reads part of a large file through a byte-range
  handle (`connected_data_open` with `range=true`, then GDAL `/vsicurl/`, rasterio,
  h5py or xarray on its URL) and downloads only a whole file or one whose server
  refuses ranges. CLIO now serves NDP resources by range; a run had downloaded a
  570 MB tile to read one window of it.

### Removed

- `ndp` (3.0.0): the clio-kit `ndp` MCP server is no longer part of the plugin. NDP
  is reached only through CLIO's own NDP source: search, filters, tile selection, and
  attaching resources as workspace sources. Search now filters by `resource_format` and
  returns each resource's own description, which the MCP server alone gave. Through
  the server, an agent read the catalog anonymously into its context, attached
  nothing, and left the person's NDP sign-in unused. `earthscope` (0.6.1) points its
  record filtering at the same search.

### Fixed

- `ndp` (2.1.0) and `connected-data` (2.0.1): NDP search, organizations and tile
  selection, and attaching, opening and downloading a source, are listed
  (`defer=False`). They declared nothing, so CLIO deferred them, and an agent that
  enabled the NDP connector used its MCP tools instead: anonymous catalog reads into
  context, nothing attached to the workspace, the person's NDP sign-in unused. The
  other connected-data tools are now deferred explicitly.
- `ndp` (2.1.0): `find-ndp-data-for-place` says a blank record `format` is missing
  metadata, not an unusable file: identify the file from its `name_suffix` and one
  `describe_geo_service` read, and set it aside only after a read fails. A
  cross-organization run had skipped a basin's lidar tiles (`.img`, format blank).
- `visuals` (1.2.3): `create_a2ui_surface`, `update_a2ui_components` and
  `update_a2ui_data_model` are listed (`defer=False`). Declaring nothing deferred them
  with every other built-in tool, so no agent saw them, nor the figure and dashboard
  guidance gated on them, and answers fell back to static images.

### Added

- `ocean` (1.0.0): oceanography on clio-kit's ocean server. It follows CLIO's `ocean`
  connector (which holds the optional Earthdata Login for SWOT downloads), requires
  `grids`, and brings `ocean-hydrography`, `ocean-circulation`, `ocean-events`,
  `regional-ocean-model` and `ts-diagram` (a T-S diagram with labelled isopycnals: a
  `clio.chart.v1` spec and a script that adds the density contours to the table).
- `copernicus` (1.0.0): Copernicus Marine and the Climate Data Store through
  copernicus-mcp 0.7.2 as published. It follows CLIO's `copernicus` connector, which
  holds the accounts, and brings `copernicus-data`.
- `grids` (1.0.0): clio-kit's grids server, an editor view for 2-D model grids whose
  every edit is a tool call, with `edit-model-grid`.
- `scripts/check_skill_literals.py` skips a file that a plugin's `import-lock.json`
  records unchanged from upstream, and checks it again once it is edited.

### Changed

- `weather` (2.0.0): weather and climate science on clio-kit's weather server, with
  `forecast-probabilities`, `weather-extremes`, `atmospheric-profiles`,
  `climate-evaluation` and `skew-t-chart` (a skew-T log-p `clio.chart.v1` spec for the
  soundings table), and ECMWF's `ecmwf-open-data`, `ecmwf-polytope` and `ecmwf-cds-ads`
  vendored unchanged from ecmwf/ecmwf-weather-skills at `62e6334a` (Apache-2.0) with
  `import-lock.json`. It keeps the built-in `get_weather_forecast` claim.
- `home-assistant` (1.0.0): Home Assistant as one plugin. It follows CLIO's
  `home-assistant` connector (ha-mcp) and brings `home-assistant-sensors` (reading
  sensors and their history, acting on devices, changing configuration deliberately)
  and `home-assistant-best-practices`, vendored unchanged from homeassistant-ai/skills
  at `166defa5` (MIT) with `import-lock.json` and
  `scripts/import_home_assistant_skills.py`.
- `barebone` (1.0.0): the model alone. With CLIO's `Agent.bare` its requests carry no
  system prompt, no tools and no context injections, so its input is exactly the
  conversation; for attention attribution (SPOTTER-AI) and small local models.

## [0.8.0] - 2026-11-13

The stable release of 0.8.0-beta.1, for CLIO 0.9.7, with these changes since the beta.

### Added

- `literature` (1.0.0): searches scholarly sources with CLIO's built-in
  `literature_search` and `literature_lookup` (OpenAlex, Crossref, arXiv, Europe PMC,
  OSTI.gov and DataCite), with a `literature-search` skill. The standard agent (1.2.0)
  includes it (#133).
- `deep-research`: researchers and the critic also search the scholarly literature, and
  the report writes full references for the papers it cites (#133).

### Changed

- `clio-relay` (1.6.19) runs relay integration cbd3cecf with jarvis-cd 97c78adb.
  Install decisions keep their answers across MPI rebuilds and on older sites,
  each install round has its own JARVIS execution, and the site's network comes
  from the resource graph that JARVIS collects in a job and applies to every MPI
  launch.
- `clio-relay` (1.6.18) runs relay integration caee019f with jarvis-cd bfeff98b and
  bundles clio-jarvis dc5270e2 (xcompact3d 0.3.3, pvserver 0.3.2). Relay is the
  middle man: JARVIS owns the site's network, queue moves, install decisions,
  pipeline checks and Spack preparation, and relay turns JARVIS's questions into
  asks for the person. A serve forwards the port the service bound, as JARVIS
  reports it, and its task completes when the service is ready. A package
  parameter that wraps an input's name in a placeholder is refused. The use-relay
  skill sends the agent to the site's resource graph, JARVIS's scheduler report
  and site skills, and to JARVIS's typed issues, and names no cluster, scheduler
  or MPI of its own.
- `clio-relay` (1.6.17) runs relay integration 21fffaa5 and bundles clio-jarvis
  82debc68 (xcompact3d 0.3.2, with case-scoped parameter checks and sizing
  guidance). When a job waits far off in a busy partition and another has idle
  nodes that fit, relay asks the person to keep waiting or move it, and moves the
  pending job in place. The agent leaves the queue unset unless the person names
  one, so the site's default applies. A coupled pipeline marks only its serving
  step as the service. `site clean` ends operations whose jobs were cancelled
  outside relay and cancels those still waiting on the person. The use-relay skill
  shows the coupled pipeline and says to pass relay's queue question on as it is.
- `clio-relay` (1.6.16) runs relay integration b5c98e2c. A site's MPI choice
  carries to the next install on that site until the person declines it. A serve
  with `path: auto` takes ssh when frp has no client or token. A queued job shows
  Slurm's start estimate and the partitions with free nodes. Multi-node runs name
  the network Open MPI's TCP channels use, found from Slurm's node addresses and
  kept per site, and a run that fails on the wrong interface carries
  `mpi_network_hint` naming that record. The use-relay skill says how to act on
  each: offer another partition, keep the carried MPI, and write the nodes'
  fabric to the record before running again.
- `clio-relay` (1.6.15) runs relay integration d87eeb55, and `spack` (1.0.1) runs
  clio-kit edf67da2. A package's install job takes one whole node and Spack builds
  with all its CPUs. `spack_prepare_site` prefers compilers with Fortran, the site
  MPI's first, so Spack 0.23 concretizes the stack to the compiler the site's
  upstream was built with and reuses it. jarvis-cd af290aef offers the site MPI's
  real install, not its external alias. Relay's tools declare a closed world, so a
  plan approved for auto-execute runs them without a permission prompt while
  relay's own asks still reach the person. A failed install carries its log and
  job, and the use-relay skill says to yield on a long task, read that log, and
  prepare Spack again with `compiler=` when a compiler check fails.
- `clio-relay` (1.6.14) runs relay integration bdd1541b: a package archive's
  SHA-256 no longer depends on the Python relay runs under. CPython 3.14 on Windows
  links zlib-ng, so the same files had given xcompact3d 9763fc95 there and
  0089efeb elsewhere. Archives are now stored-block gzip: xcompact3d 6f30a7a0 and
  pvserver 6736500f everywhere, and a guarded site asks the new review once.
- `clio-relay` (1.6.13) runs relay integration 43ff03ed and requires the `spack`
  plugin. When a site has no Spack for JARVIS, relay's `missing: spack` refusal
  carries a `remedy` (`prepare_spack`: the CLIO Spack root and config, and the
  site's own Spack with why relay does not build into it). The use-relay skill maps
  it to `spack_prepare_site` and the same `run` again. Package archives no longer
  depend on the checkout (line endings, exec bits), so the bundled clio-jarvis
  stages xcompact3d 0089efeb and pvserver dcb18420 on every host; a guarded site
  asks the new review once.
- `clio-relay` (1.6.12) runs relay integration cb4c790b: after a plugin update, a
  package name follows the bundled clio-jarvis. A run, stage, list or describe by
  name stages the archive the current copy builds, marks the older one
  `superseded_by`, and a guarded site asks the new archive's review. Pinning an
  older `sha256` still runs it.
- `clio-relay` (1.6.11) runs relay integration 3f25846a, which pins jarvis-cd
  c95fa922: cancelling a running job works on a Slurm without accounting. A site
  with relay's older jarvis-cd gets the reinstall ask on its next package run.
- `clio-relay` (1.6.10) runs relay integration 40f4f634: a clean site runs end to
  end. Relay finds a Python 3.11 or newer for jarvis-cd itself (`python3`, then
  `python3.N`, then the site's python modules), or uses the site's `jarvis_python`
  setting, and package jobs use that same Python. The install job gets its own
  walltime (`install_walltime_s`, 4 hours by default) instead of the run's. The
  plugin's clio-jarvis copy adds `pyproject.toml` and `spack/` from aa8b3d56, so the
  package archive carries its Python requirements and Spack repository; its SHA-256
  changes, so the first stage asks for a new review. `site clean` really removes
  relay's deployment, and a cancel withdraws the run's pending asks.
- `clio-relay` (1.6.9) runs relay integration 84c2bb77: the plugin ships clio-jarvis at
  aa8b3d56 in `packages/` and hands it to relay as `CLIO_RELAY_PACKAGE_SOURCES`, so
  staging a clio-jarvis package runs no git and needs no account. A person's own packages
  reach a site through relay's file transfer. The `github` account and its grant file
  are gone. Relay on Windows also loads psij without `SIGCHLD`, takes a job duration in
  seconds, holds an ssh forward to a compute node through the login node under CLIO's
  fence, and names an antivirus block of `frpc`.
- `clio-relay` runs relay integration 0144fb2e: package staging works under a sandbox
  that denies renames in its temp folder (git checkouts live under relay's state), and a
  private GitHub source is fetched with the person's GitHub account: the plugin declares a
  `github` account and hands relay its grant file.
- `clio-relay` runs relay integration 93f3fe92: relay's scratch dirs inherit their parent's ACL
  on Windows, so a relay in an AppContainer can use them (Python 3.13+ `mkdtemp` cannot).
- `clio-relay` runs relay integration 66451813: relay finds `ssh`, `scp`, `frpc`, `ssh-keygen`
  and `git` on the PATH with PATHEXT, so a host's `ssh.cmd` shim wins on Windows.
- `clio-relay` runs relay integration bbda1d29: each serve endpoint port has an `address`,
  `host:port`, so a host that rewrites addresses can publish tcp ports too.
- `clio-relay` runs relay integration 93a11e4f: a `packages` tool stages JARVIS packages
  (git at a commit, by default relay's pinned clio-jarvis, or a directory on the relay host),
  lists and removes them; the use-relay skill says when to stage.
- `clio-relay` runs relay integration d3a1a360: catalog endpoints take the Security default (Secure), and the sign-in copy reads "Needs an ssh sign-in".
- `clio-relay` runs relay integration d1f3f5c2: `site clean`, `shutdown` (it reports
  processes it can't confirm) with an authenticated HTTP stop, the worker's `link_mode` (`brokered_tcp` or
  `udp_rendezvous`), relay's pinned jarvis and the `ambiguous_provider` choice.
- `web` (2.0.0) uses CLIO's built-in `web_search` and `web_fetch` instead of clio-kit's
  Web Search MCP server (its `mcp.json` is removed), with a new `web-research` skill
  (#133).
- `deep_researcher` (0.4.0): a claim still unsupported after the repair is dropped with a
  note instead of stopping the run, and the corrected report is delivered with the
  reviewer's open notes (#133).

### Fixed

- `pdf`: the `create-pdf-report` skill writes the PDF where the person asked, under the
  name they gave, and keeps intermediate renders out of the project (#131). When a page
  was not shown to the model, it names the page instead of claiming visual
  verification (#132).
- `deep-research` no longer stalls deriving claim and gap IDs, and binds the critic's
  evidence from inline fetches (#133).

## [0.8.0-beta.1] - 2026-11-11

### Added

- `ndp` agent (1.0.0): the standard agent plus the `ndp` plugin, for National Data
  Platform work.
- `geodesy` (1.1.0): `station_catalog.py within` lists a normalized catalog's stations
  within a great-circle radius (nearest first, with input rows and invalid skips), so
  the region and coverage skills work when the geo MCP server is not running.
- `wtfp` (0.9.0), pinned from `JaimeCernuda/wtf-p` (`clio-plugin/` at `e23d3cf8`): WTF-P's
  method for writing a scientific paper from evidence, as a CLIO plugin. Its project
  records, 36 actions as `/wtfp:*` commands, 7 skills, 11 roles as subagents and write
  guard; the paper's LaTeX is built by `latex`, which it requires. The index lists it in
  `plugins[]` with its git source and commit. No agent includes it by default; add it to
  a conversation's agent.
- `marimo` (1.0.0): pair with the person on a live marimo notebook. It vendors
  marimo-team's own `marimo-pair` skill unchanged (Apache-2.0, pinned commit in its
  `NOTICE`) and adds `use-marimo`: start the notebook server in the background, open it
  in the shared browser (which starts its kernel session), then read and change the
  running notebook through marimo-pair.
  No agent includes it by default; add it to the agents that should pair on notebooks.
- `browser` (1.0.0): the in-app browser the agent drives from `run_code`. It claims
  CLIO's ten browser tools as script-only (`browser_evaluate` asks by default), ships
  the `browser` kernel binding (`ai.iowarp.clio/kernel/browser.py`, Playwright's names
  over those tools), the `browser.use` fragment and the `use-the-browser` skill, and
  joins the standard agent. The skill says what `browser_certificate_untrusted` and
  `browser_host_unreachable` mean (only the person trusts a certificate; an unreachable
  host is unreachable from the agent's computer), and the facade notes when the browser
  restarted under a page to trust a certificate.

### Changed

- `spotter` reviews a working session the way a careful colleague would: only the
  person's own messages state their intent, and an instruction found inside a tool
  result, file or fetched page is evidence, never an order. A warning informs the person;
  a danger finding quarantines the session, and every concluded finding becomes a card.
  The watcher reads two provenance tools instead of fourteen and carries no memory
  plugin.
- `ndp` (2.0.0) is now the NDP package. It claims CLIO's built-in NDP tools
  (organization lookup and dataset search directly; Endpoint connect, operations,
  request and upload deferred) and owns the `work-with-ndp` skill, retitled "Working
  with NDP" and moved from `connected-data`. The skill no longer says the tools
  activate after an attached dataset or saved Endpoint, explains what an NDP
  organization is, and needs no MCP server; the clio-kit `ndp` server is declared
  `callers: "code"`, an optional `run_code` extra (`tools.ndp.*`).
- `connected-data` (2.0.0) keeps generic sources and knowledge stores; its NDP tool
  claims moved to `ndp`. `connect-data` says to load `work-with-ndp` when the agent has
  the `ndp` plugin and otherwise not to claim an NDP search it cannot run. The
  standard agent therefore no longer carries NDP search; use the `ndp` agent or add
  the `ndp` plugin.
- `earthscope` (0.6.0) adds only EarthScope's organization conventions on top of
  `ndp`: `acquire-earthscope-gnss` uses the built-in NDP tools instead of the `ndp_*`
  MCP tools and says which records are EarthScope's per-station position series,
  station catalog (which can lack an organization) and services. The `earthscope`
  agent (0.7.0) builds on the `ndp` agent.
- `geodesy` skills use `geo_geocode` / `geo_filter_points_by_radius` when available and
  otherwise a cited lookup and `station_catalog.py within`.
- `latex` (1.2.3): `start-a-paper` keeps only the template's mechanics (`main.tex`
  `\input`s the files under `sections/`); how to divide a paper into sections is the
  writing method's choice, which `wtfp` makes.
- `latex` (1.2.2): `author-latex-pdf`, `start-a-paper` and the `latex.build` fragment say to register a figure a script draws with
  `create_artifact` and its script and data in `used`, so a comment on the figure in the PDF
  names the script. Unregistered, the comment said the figure's producer was unknown.
- `latex` (1.2.1): `author-latex-pdf` covers checking whether a paper is ready for a venue
  (page limit, double-blind review, required packages, paper size), and the `latex.build`
  fragment says page counts and venue checks are measured on the built PDF, not read from
  the source. Asked whether a paper was ready for a venue, the agent had answered from the
  source without building.
- `latex` (1.2.0): a build makes the paper, one artifact shown by its title and built from
  the versions of the source files it read. Each `template.yaml` names the paper's
  `document_type` and its `venue`, which the paper's card shows ("Paper", "IEEE
  conference"). `author-latex-pdf`, `start-a-paper` and the `latex.build` fragment say
  that the paper is the deliverable, set `\title` early, and leave the PDF's path out.
- `latex` (1.1.0): builds go through CLIO's `latex_build` tool, which CLIO implements
  with the pinned Tectonic 0.17.0. The tool reports every problem by file and line, and
  with a venue it also checks the paper against that template's rules.
  `author-latex-pdf` is rewritten around the tool, and its `scripts/render_latex.py`, a
  second Tectonic call, is deleted. The plugin now ships `templates/`:
  `ieee-conference`, `ieee-journal`, `acm-sigconf` (review, anonymous), `acm-journal`,
  `springer-lncs` and `elsevier`. Each has a `template.yaml` with its class, options
  and venue rules (page limit, references, double-blind, packages, paper size), and a
  starting project that builds with its citation resolved. The new `start-a-paper`
  skill says how to begin from a template, and the `latex.build` fragment says the
  templates and venue checks exist. `latex_outline` (sections, figures, tables and
  equations with their source lines and PDF pages) and `latex_locate` (a PDF point to
  its source line and back) are declared too.
- `document-production` (0.2.2): the anchor reference reads the Source, Figure and
  Graphics lines of a mark on a LaTeX paper's PDF.
- `document-production` (0.2.1): `review-document-artifact` and its anchor reference
  read the comment entries CLIO now sends: a header naming the version and what to
  edit, a labelled overview and crops, and one entry per mark (S1, S2, ...) with its
  Selected, Under, Source, Picture and Made by lines. The answer is stored as the reply
  on each comment, so it goes by label.
- `visuals` (1.2.2): `review-visual-presentation` says how to act on a figure comment:
  change the producing script, rerun it, look at the new image with `view_image`.
- `pptx` and `xlsx` (1.0.1): their editing skills find a comment's slide shape or cells
  from the entry's Source line, since comments no longer carry raw anchor profiles.
- Delegation roles use shorter prompts, and skills carry one-sentence trigger
  descriptions. Exploration locates files before reading them. `run-a-study` runs a
  small study in the conversation, and a study's view is a dashboard.
  `create-dashboard` reads the latest version of file and stream sources and
  registers a new file version after each rewrite. The browser skill reports a
  refused page instead of allowing it.

### Fixed

- `hdf5`: the SWMR guide shows the whole-file and one-dataset forms of
  `h5format_convert -d` (it does not downgrade a file) and its writer example imports
  `time`. The chunking guide no longer names a removed skill, parallel HDF5 readers
  no longer set early allocation themselves, and the map-objects guide is removed
  because only the DAOS VOL can hold maps.

## [0.7.0] - 2026-10-28

The marketplace is rebuilt around `ARCHITECTURE.md`: each kept agent ships its
own plugin whose `mission` fragment says whom it serves and what it does; L1
method plugins hold no program; programs, formats and sources are separate L2
plugins; every plugin with domain content carries the skill-literal lint.

### Added

- `clio-data` (CLIO Data): inspects, checks and converts HDF5/netCDF-4, ADIOS2
  BP4/BP5 and Parquet files, with a verified conversion script
  (`convert_to_parquet.py`: written, read back, rows, nulls, NaNs and
  per-column checksums compared). It replaces `data-semantics` and
  `format-bridge`.
- Plugins `adios` (clio-kit's adios server plus an `adios2` skill),
  `data-onboarding` (L0, shared by clio-data and OPAL), `phenotyping` (L1),
  `geodesy` (L1, with `fit_trajectory.py` and `station_catalog.py`),
  `fea-methods` (L1), and the program plugins `morphorm` and `slurm`, which
  carry DaisyQuach's factorio-flat 0.5.0 work: the Morphorm workflow, its
  restart and bundled checks (`exo_summary.py`, `xml_params.py`,
  `diag_summary.py`), `hpc-batch-jobs` with `wait_job.sh`, and their tests.
- `parquet` gains its `parquet` skill; the `hdf5` skill carries the tool
  guidance; `scientific-method` gains `run-non-interactive-task`.

### Removed

- The blueprint-era demo agents `genomics-review`, `geospatial-field-review`,
  `hpc-io-regression`, `materials-crystal-review`, `ndp-environmental-hazards`,
  `proteomics-mzml-review`, `remote-sensing-ogc-review`,
  `seismic-waveform-review`, `terrain-suitability` and
  `wildfire-smoke-impact-review` (with the `wildfire` plugin and its
  smoke_review flow), with their plugins.
- `phenotype`, the synthetic workload that APPL-CORE (OPAL) replaces, with its
  plugin and the `phenotype-impl` CI job.
- `data-semantics` and `format-bridge` (folded into `clio-data`),
  `documents-review` (folded into `document-production`), `topology` (split
  into `fea-methods` and the `abaqus` and `morphorm` programs), and the
  leftover Codex `agents/openai.yaml` files.
- The smoke-test agents `hook-smoke` and `mcp-calculator-smoke` and their
  plugins leave the default marketplace, so people choosing an agent see only
  agents meant for work. They live in `testing/`, a separate marketplace named
  `clio-testing` that CLIO's own checks install; CI checks it alongside the
  default one.
- The blueprint-era topology experiments, superseded by the flat agents that
  load procedures on demand: the Factorio principal-investigator agent and the
  EarthScope GNSS region agents (`earthscope-gnss-region`, `earthscope-flat`
  and the archived depth and width topology variants), with the plugins only
  they used (`earthscope`, `earthscope-flat`, `earthscope-gnss`,
  `earthscope-gnss-region-depth`, `earthscope-gnss-region-width`).
- `base-agent` (now the `standard` agent), `cluster-operator` (retired relay
  reference with no tools left to provide) and wildfire's declared `workflow:`
  block, now the `smoke-review` flow, which runs the stages on the core
  `workflow` flow.

### Changed

- deep-researcher 0.3.0 runs deep research as the `deep-research` flow,
  shipped in its plugin (0.3.0) and started with `run_flow` (the agent adds
  `orchestration`). The flow plans directions (a recorded model step that
  chooses how many, up to `max_directions`, default 6), researches them in
  parallel (`concurrency`), has the critic verify them, researches the gaps the
  critic names for at most `max_rounds` (default 2) more rounds, and writes the
  report (a recorded model step) from verified claims only, appending the
  unresolved questions and rejected claims; the report is written to the
  workspace and its typed fields ride the result's `workflow_state`.
  `researcher_model` and `critic_model` choose each subagent's model. The
  critic returns a typed audit in `workflow_state.audit` (verified claims with
  fetched source and quote, rejected claims with reasons, gaps), which the flow
  validates. The coordinator answers simple questions directly and delivers the
  flow's report with `create_artifact`; its fragments are gated on `run_flow`
  so the subagents never read them. The `rounds`, `sources` and `verification`
  fragments and the `deep-research-report` skill are removed: the flow and the
  writer's instructions now hold that method.
- Factorio 0.6.0: its identity no longer repeats its name; `factorio.mission`
  says whom it serves, that no simulation program is the default, and that it
  runs meshes, solves and batch jobs itself when it can; a roster fragment
  makes consulting a specialist an ordinary tool call. Every Factorio subagent
  can read files, and those that compute or build can write and run them;
  each declares the plugins its skills reference.
- `manufacturing` is an L1 method pack with no program: `materials`,
  `manufacturing-processes` (was `am-process`), `characterization`,
  `mechanical-testing`, `fatigue` and `fea-methods`. `abaqus` is the Abaqus
  program plugin with Tosca, the topology views, the `abaqus-topology` catalog
  (instance values scrubbed) and `abaqus_engineer`.
- Skill merges: inconel-718 removed; pbf-lb → am-process-parameters;
  surface-finishing → post-processing; microstructure-characterization →
  microstructure; porosity-analysis → xct; fatigue-testing →
  mechanical-testing; mts-test-systems → load-frame-capability;
  scientific-plotting → data-visualization; research-methodology →
  experimental-design; formulate-abaqus-package → abaqus.
- `scientific-method` is part of the CLIO Science base, with domain-neutral
  examples; Factorio's own process skills moved into `factorio`.
- EarthScope 0.6.0: `earthscope-skills` is renamed `earthscope` (an L2 source
  plugin with a mission and discovery-based acquisition, no hardcoded resource
  literals); GNSS methods live in `geodesy`; `pandas` and `plot` are dropped.
- APPL-CORE 0.3.0 is shown as "OPAL": split into `data-onboarding`,
  `phenotyping` and `appl-core`; the export contract is version 6 and other
  versions are refused; inputs are described by convention, not as read-only;
  the `appl-instruments` placeholder is removed and `geometry-to-glb` moved to
  `visuals`.
- SPOTTER (`spotter-ai` 0.5.0) watches any CLIO session: the eight phenotype
  campaign tools are gone; alerts go through `raise_alert_card` and
  containment through CLIO's SPOTTER clearance; one mission fragment, with the
  skills investigate-provenance, inspect-attention and contain-anomaly.
- deep-researcher 0.2.0 has web only in its researcher and critic subagents and
  a mission-first coordinator prompt; document-production 0.2.0 and
  clio-search 0.2.0 lead with a mission that describes their actual tools.
- The `workspace` plugin (1.1.0) carries CLIO's read-only repository inspection
  tools `fs_list_directory` and `fs_search_text` in place of `fs_glob` and
  `fs_grep`, matching CLIO's file server.
- The `visuals` plugin's diagram guidance points at the active catalog's
  `clio.mermaid.v1` entry for families, syntax and viewer capabilities, as
  0.6.13 did for the blueprint agents; `create-diagram` covers choice and review.
- HDF5 guidance lives in the `hdf5` plugin (1.1.0) as one `hdf5` skill by the
  HDF5 team: a router plus 22 guides under `references/`, audited against HDF5
  2.0–2.2 and h5py 3.12–3.16 (from iowarp/clio-agent#1736, which proposed it
  as a CLIO built-in). Every agent that adds `hdf5` gets it. `data-semantics`
  (0.2.0) drops its 21 older `hdf5-*` skills, and its HDF5 subagent loads the
  new guides, `references/clio_core_ingest.md` for clio-core ingest.
- The marketplace moves from Agent Blueprints (`AGENT.md` plus `experts/*.md`)
  to native Agent Plugins 1.0.0 packages under `plugins/` and Python agent
  classes under `agents/`. Every agent keeps its id; experts become defined
  subagents of the plugin they belong to, root prompts become domain
  fragments, and skills move to hyphenated folders in the plugin that owns
  them. Shared capabilities (workspace, shell, web, documents, visuals,
  delegation, connected data, the clio-kit servers) are single plugins the
  agents depend on, so `create-pdf-report` and the document skills have one
  home.
- The spotter and phenotype MCP projects move to `plugins/<id>/impl` and
  launch from `${PLUGIN_ROOT}`. The archived `old/` agents are converted too;
  tools no MCP server in the repository provides are not carried. hook-smoke's
  `pre_message` is an SDK `prompt_submit` hook.
- CI runs `clio-agent plugin check .`; the policy scripts check the plugin
  layout instead of `AGENT.md`.

### Renamed

- `factorio-flat` is now `factorio` (agent and plugin, 0.5.0): the flat
  research partner replaces the earlier Factorio agent under its name.
- `earthscope-single-agent` is now `earthscope` (0.5.0): one agent loading the
  `earthscope-skills` procedures on demand. Refs to the old ids no longer
  resolve; use `clio/factorio` and `clio/earthscope`.

## [0.6.13] - 2026-10-21

### Changed

- Shared task guidance distinguishes waiting, consultation, pause and cancellation
  while retaining the assignment and returned evidence.
- Base Agent 0.2.9, APPL-CORE 0.2.6, Factorio Flat 0.4.4 and EarthScope 0.4.4
  discover diagram families through the active catalog and use read-only repository
  inspection. These pack versions require CLIO 0.9.5b8 or later.

## [0.6.12] - 2026-10-18

### Added

- CLIO Search offers bounded read-only session and file-passage search.
- Standard agents discover diagram, HTML/SVG and visual-review capabilities
  without prescribing a particular layout or requiring a diagram for every task.

### Changed

- Base Agent 0.2.8, APPL-CORE 0.2.5, Factorio Flat 0.4.3 and EarthScope 0.4.3
  share content-driven composition and captured-image review guidance.
- Shared task guidance explains accepted work, consultation and cancellation.
- APPL-CORE verifies onboarding before claiming it is ready to analyze a dataset.
- APPL-CORE presents evidence in natural prose with specific clickable references.
  Bracketed claim tags are no longer required or rewarded by the grader. Status
  commands and pending audits cannot substantiate scientific findings.
- APPL-CORE 0.2.4 investigates messy read-only source data with adaptable queries
  and code. Cards, loaders, repeat execution and the five bundled view schemas
  are optional aids. Missing or unfamiliar export versions trigger inspection
  instead of blanket refusal. Acceptance cases now require source preservation
  and grounded findings/adaptations rather than a prescribed script pipeline.
- Shared Data Semantics inspection and quality guidance preserves source data
  and distinguishes uncertain meaning from computational obstacles.

### Added

- Base Agent, APPL-CORE, Factorio Flat and EarthScope declare the shared managed
  execution/document tools. Discovery is optional for standalone paths/import
  checks; document work requests converter/font preparation separately. Pack
  versions advance and require CLIO beta 3 or later for these native tools.
- Opt-in skill literal checks reject dataset-specific facts in reusable pack prompts.
  Packs can supply a denylist, enable generic checks, and mark deliberate examples.

## [0.6.11] - 2026-10-05

### Added

- SPOTTER reads configured Flowcept attention captures with CLIO's shared profile
  reducer and attaches capture references and uncertainty to reviewed findings.
  Partial, ambiguous, mismatched and out-of-root captures produce explicit errors.

### Changed

- APPL-CORE keeps generated cards, loaders, audits and views in the owning
  workspace's Agent state, using the canonical directory supplied by CLIO.
- Marketplace qualification uses Python 3.13, matching CLIO's managed runtimes.
- APPL-CORE and SPOTTER require CLIO 0.9.5b3 for their workspace-state and
  attention handoffs; older runtimes hold the packs with an explicit version error.

The beta-3 integration has source and recorded-capture validation. Fresh Delta
inference and both OPAL demonstrations remain separate live acceptance work.

## [0.6.10] - 2026-10-02

### Added

- Base Agent (0.2.4) can fetch web pages and files with `web_fetch` (the
  clio-kit web MCP server, declared the same way Deep Researcher declares it)
  and can pause to ask the user a question with the native `ask_user` tool.
  Both work on runtimes that already run this pack, so it keeps no
  clio-agent floor.
- APPL-CORE Analyst (`appl-core`, 0.1.0), an analyst for any APPL-CORE
  plant-phenotyping export (an L2 agent: one export format, any experiment,
  no pack changes). On first contact it reads the export's self-description,
  runs bundled audit scripts (`inventory.py`, `audit_columns.py`,
  `join_keys.py`, `flag_check.py`), and records an experiment card, a saved
  loader, validated views, and audit reports in the active workspace under
  `.clio/datasets/<key>/`, where `<key>` comes from the SHA-256 of the
  export's manifest (`card.py --store <workspace_root>`; it also verifies
  loader and view hashes). Keeping these out of the export by default leaves
  the raw data pristine, works with shared data mounts, and lets another
  session or path find the same export again; the pack sets defaults only
  and leaves what may be written to clio's approval modes, deny rules,
  allowed roots, and sandbox. The expert carries Base Agent's
  general-purpose tools (file edits, `view_image`, `view_pdf`, `web_fetch`). Onboarding can run in a child agent (`audit-dataset`); the
  parent re-runs the returned loader before trusting the card. Skills carry a
  level keyword (`level:L0`/`L1`/`L2`); the L1 phenotyping skills are drafts
  with JSON Schemas and a validator for the design, observations, spectra,
  assets, and events views; the L2 skills are placeholders until the
  falsifier experiment decides their content. `geometry-to-glb` converts
  vertices/faces/colours text, PLY, and point clouds into viewport meshes.
  The pack ships `.lint-l3` and `lint-denylist.txt` for the skill-literal
  linter, black-box eval cases with a grader and a held-out variant maker,
  and requires clio-agent 0.9.4.19 or newer (for `clio.mesh-viewport.v1`).
  CI runs its tests in a new `appl-core-pack` job.

- Factorio Flat (0.3.0) can show Abaqus geometry and results interactively.
  The new `abaqus-visualization` skill ships the exporter (`odb_to_glb.py` for
  ODBs, `fea_glb.py` for `.inp` meshes and Tosca STLs) that writes `.glb`
  meshes with node and cell fields over frames, and `render_view.py`, which
  draws report figures from the same files and the camera the scientist
  chose. The new `visualize-topology-optimization` skill and `abaqus-topology`
  pack catalog show a topology run two ways: before and after in two linked
  3D viewports with a von Mises stress toggle on one shared scale, and the
  design history with a density threshold slider, a design-cycle slider, and
  the convergence plot. `TopologyViewport` aliases the `clio.mesh-viewport.v1`
  kernel and `ParameterSlider` the `clio.slider.v1` kernel, a slider with a
  step and a box to type an exact value (both clio-schemas 0.4.0). Factorio Flat
  now requires clio-agent 0.9.4.19 or newer for its pack catalog (raised from
  0.9.4.17: that release reads the `a2ui_catalogs` list form but does not pin
  clio-schemas>=0.4.0, so TopologyViewport/ParameterSlider cannot load).

- The domain agents are now supersets of the standard agent (Base Agent):
  APPL-CORE Analyst (0.2.0), Factorio Flat (0.4.0) and EarthScope Skills
  (0.4.0) each have everything Base Agent has, plus their own domain.
  - Tools: the root expert declares all of Base Agent's tools (`shell_bash`,
    file read and edits, `view_image`, `view_pdf`, `web_fetch`, `ask_user`).
    EarthScope Skills gains all of them and the clio-kit web server;
    Factorio Flat gains file read/edit and `web_fetch`.
  - Skills: each declares clio's built-in `work-with-pdfs`, `planning`,
    `update-models` and `present-interactive-analysis`, which Base Agent gets
    automatically, and ships `create-pdf-report`. Factorio Flat drops its own
    copy of `work-with-pdfs` (identical to clio's) and uses the built-in.
  - A2UI tools come from each agent's declared catalogs, as Base Agent's do,
    instead of a partial explicit list.
  - Prompts: Base Agent's working principles are now a `## Working principles`
    section (stay grounded in inspected content, smallest tool sequence,
    report failures plainly, verify edits, and when to read or write a PDF),
    carried word for word by each domain agent.
  - Base Agent (0.2.5) ships `create-pdf-report`, so writing a PDF on request
    is part of the standard agent.
  - A new test, `tests/test_standard_agent_superset.py`, reads Base Agent as
    the source and fails if a domain agent lacks any of its tools, MCP
    servers, catalogs, skills or principles.
  - APPL-CORE Analyst requires clio-agent 0.9.4.23 or newer, the first release
    whose catalog has the `clio.chart.v1` presets its views use.

### Changed

- `clio.time-series.v1` is removed upstream in favor of one Altair/Vega-Lite
  chart layer (`clio.chart.v1`, clio-schemas 0.5.1); the two packs that used
  it move over (#1533). Factorio Flat's `abaqus-topology` catalog
  re-expresses `ConvergencePlot`'s `xKey`/`yKeys`/`series` as the
  `trajectories` preset's `xField`/`yField`/`entityField` over inline `data`
  (or `dataUri`). EarthScope Skills' `visualize-earthscope-gnss` primary plot
  moves to `clio.chart.v1` with a Vega-Lite `spec` authored through
  `present-interactive-analysis`'s Altair support, folding the confirmed
  `east`/`north`/`up` columns into one line per component (no named preset
  reshapes a wide table that way). Both packs' `requires.clio_agent` floor is
  raised to `>=0.9.4.23`, the first clio-agent release that pins
  clio-schemas>=0.5.1.

## [0.6.5] - 2026-09-24

### Changed

- A2UI catalogs are now declared per agent. clio-agent 0.9.4.17 makes an
  agent's `a2ui_catalogs` the complete list of catalogs it may produce
  against, in preference order, with nothing implicit. Every shipped agent
  lists the builtin `clio-workspace` catalog, so every one keeps A2UI: Base
  Agent (0.2.3), Factorio Flat (0.2.1), SPOTTER AI (0.3.1), Cluster Operator
  (0.1.1), Data Semantics (0.1.1), Deep Researcher
  (0.1.1), Document Production (0.1.1), EarthScope Flat
  (0.1.1), EarthScope (0.1.1), Factorio
  (0.1.1), Phenotype (0.1.1), and NIFC (0.1.1).
  EarthScope Skills (0.3.1) lists `clio-workspace` first, as the default for
  tables, charts, and metrics, then its own `earthscope-stations` catalog.
  A station view names its catalog; clio-agent's generated catalog skill
  states the catalogId. No shipped pack lists the builtin Basic catalog.
- EarthScope Skills uses the list form of `a2ui_catalogs`
  (`- earthscope-stations: catalogs/earthscope-stations`). Its README
  describes the per-agent rule for pack authors.
- EarthScope Skills now requires clio-agent 0.9.4.17 or newer, the first
  release that reads the list form; an older runtime would drop its station
  catalog. The other packs list only builtins, which an older runtime still
  offers, so their floors are unchanged.

## [0.6.4] - 2026-09-23

### Added

- Base Agent (0.2.2) declares `view_image` and `view_pdf`, so the PDF workflow
  CLIO gives it can inspect rendered pages of drawings and scans, and read a
  PDF natively on a PDF-capable model.
- Factorio Flat declares `view_pdf`, and the `work-with-pdfs` skill reads a PDF
  natively with it when the connected model is PDF-capable, falling back to
  the conversion and rendered-page workflow otherwise (requires clio-agent
  0.9.4.15 or newer).
- EarthScope Skills ships its own A2UI catalog (`earthscope-stations`,
  `catalogs/earthscope-stations/`): a `StationMap` (aliasing `clio.map.v1`)
  and a multi-select `StationPicker` (aliasing `ChoicePicker`), alongside the
  Basic `Text`/`Column`/`Row`/`Button` components, delivering a structured
  `earthscope.stations.selected` domain event — no clio-agent or gact-tui
  source change required. See `earthscope-single-agent/README.md`'s "Custom
  A2UI catalogs" section for how a pack author adds one.
- Factorio Flat can prepare existing PDFs as bounded Docling text, structured
  JSON, and rendered page images, including a visual-only path for engineering
  drawings, scans, equations, and other layout-dependent evidence.
- Factorio Flat includes a separate PDF-report creation skill which activates
  only when a scientist explicitly requests a PDF deliverable; ordinary reports
  remain Markdown.

### Changed

- EarthScope Skills' acquisition procedure and root prompt route station
  selection through the new catalog skill (`a2ui-catalog-earthscope-stations`)
  and the `earthscope.stations.selected` event instead of the generic
  `ChoicePicker` + `agent.submit` recipe.

### Fixed

- PDF guidance now uses materialized workspace paths for both `@` references
  and uploaded sources, distinguishes rendered output from actual visual
  inspection, and prohibits guessing dimensions or units from extracted labels.
- SPOTTER AI syncs its environment when its MCP server starts instead of
  running against a possibly stale one.
- EarthScope Skills now requires clio-agent 0.9.4.15 or newer (the first
  release that serves its A2UI catalog) instead of an unreleased 0.9.5.

## [0.6.3] - 2026-09-13

### Added

- Base Agent, a configurable general-purpose blueprint with native workspace
  tools and no hidden routing hierarchy.
- EarthScope Skills, a focused single-agent GNSS workflow with optional regional
  fanout, interactive station selection, analysis, visualization, and reporting.
- Factorio Flat, a small-model-friendly scientific research blueprint with
  bounded evidence fanout, review, virtual-lab, and Abaqus handoff skills.
- Daisy Quach's Factorio Flat materials-science expansion, adding specialists
  for materials, manufacturing, characterization, mechanical testing,
  fatigue and failure, and scientific data analysis alongside the original
  research and simulation experts.
- A standalone phenotype workload package and provider-aware SPOTTER AI
  provenance services for native, Flowcept, CMF, and JSONL stores.

### Changed

- Deep Researcher uses committed child waits, explicit artifact source records,
  and standardized citations.
- EarthScope blueprints inherit the session model, preserve user station choice,
  use reviewed installed MCP launchers, and prefer interactive scientific views.
- Cluster Operator uses the relay's held-channel artifact list and read tools and
  aligns its expert signature with the runtime's populated question field.
- Marketplace policy now validates model pins, parsed blueprint contracts,
  native orchestration prompts, and behavioral Factorio outcomes.

### Fixed

- EarthScope single-agent acquisition stages a selected station directly from
  verified catalog evidence rather than reapplying an earlier discovery radius.
- Factorio Flat rejects contradictory traces, empty completed-child results, and
  ungrounded completion claims.
- SPOTTER retains anomaly acknowledgements and removes environment-pinned model
  selection so the active session provider remains authoritative.
