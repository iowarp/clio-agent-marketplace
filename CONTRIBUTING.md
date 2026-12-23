# Contributing

## Layout

This marketplace uses the native Agent Plugins 1.0.0 format with CLIO's
`ai.iowarp.clio` namespace (see clio-agent's
`docs/design/sdk/plugins-and-composition.md` and `agent-sdk.md`):

- `ai.iowarp.clio/marketplace.json` names the marketplace (`clio`) and declares
  `min_clio_version`, the oldest CLIO version compatible with this marketplace
  revision. When a newer commit raises `min_clio_version` above a user's
  installed CLIO, CLIO keeps the last compatible version instead of breaking.
- `plugins/<id>/` is one plugin: `plugin.json`, portable `skills/<name>/SKILL.md`
  (the `name` equals the folder: lowercase letters, digits and hyphens) and
  `mcp.json`, plus `ai.iowarp.clio/` for CLIO parts: `tools/` (built-in tool
  claims), `prompt/` (fragments with `id: <plugin>.<name>` and a `section`;
  files without a section are plain prompts such as `prompt/subagents/<id>.md`),
  `subagents/`, `peers/`, `hooks/` and `a2ui/<catalog>/`. MCP launchers reference the
  plugin folder as `${PLUGIN_ROOT}`.
- `agents/*.py` holds one Python class per agent (`clio.Agent`, or
  `StandardAgent`/`ScienceAgent` from `agents/standard.py`). An agent owns only
  its identity (`id`, `version`, `name`, `role`, `description`) and its plugin
  list, which extends a parent's list so it carries `core`. An agent that drops
  a parent plugin replaces the list with a literal one that names `core`
  (`plugins = ["core", "spotter"]`).

An external ACP peer is a plugin capability, not an `agents/*.py` entry.
Define one `clio.AcpExternalAgent` subclass in `ai.iowarp.clio/peers/*.py`
with literal identity and subagent alias attributes for SDK generation. Keep
only metadata such as title and platforms in `plugin.json`. Launchers resolve
executables at use time, never while importing a declaration. A plugin-local
launcher path is relative to `ai.iowarp.clio/`. See [coding](plugins/coding/)
and [coding-claude](plugins/coding-claude/). When advancing clio-agent's
marketplace pin, regenerate its SDK names with `scripts/generate_marketplace_module.py`
in that repository; do not maintain a second declaration here.

Put a capability in the plugin that owns it and depend on shared plugins
(`workspace`, `shell`, `web`, `pdf`, `documents`, `visuals`, `delegation`, the
clio-kit server plugins such as `pandas` or `ndp`, ...) instead of copying their
skills or redeclaring their servers: a tool, skill, server or subagent name
exposed by two plugins of one agent is a resolution error.

## Checks

CI (`.github/workflows/ci.yml`) has two jobs. `static` needs no clio-agent:

```sh
pytest tests/static          # manifests, tools.json, schemas, pins, vendored locks
python scripts/check_model_pins.py .
python scripts/check_skill_literals.py .
```

plus ruff and the end-to-end tests of the plugin MCP server packages
(`plugins/*/impl`), and `scripts/repin_clio_relay.py --check` when
`plugins/clio-relay/` changes.

`agent` runs against a real clio-agent:

```sh
pytest tests/agent           # install, MCP servers and A2UI catalogs
pytest plugins/*/tests       # one end-to-end run per skill script
```

`tests/agent` installs this checkout as the default `clio` marketplace and loads
every plugin and agent. It starts the plugin MCP servers through clio-agent's spawn
path and requires each one's live tools to equal the plugin's `tools.json`; set
`CLIO_D2_SERVERS=all` to start the clio-kit ones too. On a mismatch, CI uploads the
live `tools.json` as the `tools-json` artifact. It also checks each A2UI catalog
against the Basic and clio-workspace kernels its components implement, and the
examples in its `instructions.md`.

### No unjustified model pins

Agents and subagents inherit the session's provider and model.
`check_model_pins.py` reports any `Prefers(model=...)` or `Prefers(provider=...)`
in `agents/*.py` or plugin Python, and any `prefers` in a plugin.json extension,
unless an adjacent `# model-pin-justification: <reason>` comment explains it.

### No dataset facts in skills

Skills and prompts carry checks, not facts about one dataset or experiment.
A station id, a row count, or a measured ratio ("values are ~40× too small")
copied from a run the plugin was tuned on is L3 leakage: the agent then asserts
it for every other dataset.

`check_skill_literals.py` scans each plugin's `ai.iowarp.clio/prompt/` Markdown
(fragment bodies and subagent prompts) and every text file under `skills/`
(SKILL.md, bundled scripts and references). It skips `tests/`, `evals/` and
`fixtures/` directories.

- `plugins/<id>/lint-denylist.txt`: one literal per line, `#` comment lines.
  Any occurrence is an error. Add the ids and numbers from the data you tuned on.
- `plugins/<id>/.lint-l3`: an empty marker file that opts the plugin into the
  generic rules: ISO dates, measured magnitudes (`~40×`, `40x too`, `30–50×`),
  sample keys (`12__345__678`), and concrete dataset file names with a digit
  (`P475.CI.LY_.20.csv`; templated names such as `<station>.csv` pass). New
  domain plugins should add it. Try it on a plugin without the marker with
  `--strict-pack NAME`.
- A line containing `lint: allow-literal` is exempt, for a deliberate example.

Findings print as `path:line: rule: excerpt`, and the script exits 1.
