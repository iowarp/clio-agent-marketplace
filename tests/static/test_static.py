"""Exact static checks that need no clio-agent: manifests against their schemas, pins,
locks and the files they name. A failure here is a real break, never a wording change."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / "plugins"
SCHEMAS = ROOT / "schemas"
AGENT_PLUGINS = SCHEMAS / "agent-plugins" / "1.0.0"
CLIO = "ai.iowarp.clio"

#: Keys of the ``ai.iowarp.clio`` extension clio-agent reads; it refuses a plugin with
#: another key.
EXTENSION_FIELDS = {
    "kind",
    "requires",
    "members",
    "model",
    "prefers",
    "workflow_state",
    "catalogs",
    "connections",
    "defer",
    "servers",
    "kernel_bindings",
    "follows",
    "tabs",
    "mentions",
    "accounts",
    "elicitation",
    "title",
    "platforms",
    "category",
    "navigation",
    "setup",
    "viewers",
    "data",
    "network",
    "capabilities",
    "requirements",
    "runtimes",
    "roles",
    "settings",
    "sign_ins",
}
#: Top-level keys outside agent-plugins 1.0.0 that clio-agent still reads.
#: Exact, so a new one fails until it is reviewed.
OFF_SCHEMA: dict[str, set[str]] = {}
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
SKILL_NAME = re.compile(r"^[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9]))*$")
RELAY_WHEEL = re.compile(
    r"^clio-relay\[tapis\] @ https://github\.com/iowarp/clio-relay/releases/download/"
    r"v(?P<v>[0-9][^/]*)/clio_relay-(?P=v)-py3-none-any\.whl$"
)


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(path: Path) -> Draft202012Validator:
    return Draft202012Validator(_json(path))


def _errors(validator: Draft202012Validator, data: object) -> list[str]:
    return [
        f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}"
        for e in validator.iter_errors(data)
    ]


def _ids(paths: list[Path]) -> list[str]:
    return [p.relative_to(ROOT).as_posix() for p in paths]


MANIFESTS = sorted(ROOT.glob("plugins/*/plugin.json")) + sorted(
    ROOT.glob("testing/**/plugin.json")
)
MCP_CONFIGS = sorted(ROOT.glob("plugins/*/mcp.json")) + sorted(
    ROOT.glob("testing/**/mcp.json")
)
TOOL_MANIFESTS = sorted(PLUGINS.glob("*/tools.json"))
SHIPPED = {p.parent.name for p in PLUGINS.glob("*/plugin.json")}
MARKETPLACE = _json(ROOT / CLIO / "marketplace.json")["name"]
PLUGIN_NAMES = (
    SHIPPED | {f"{MARKETPLACE}/{name}" for name in SHIPPED} | {"core", "orchestration"}
)


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    head = text.split("---", 2)[1]
    return {
        key.strip(): value.strip()
        for key, value in (
            line.split(":", 1) for line in head.splitlines() if ":" in line
        )
        if not key.startswith((" ", "\t", "-"))
    }


@pytest.mark.parametrize("path", MANIFESTS, ids=_ids(MANIFESTS))
def test_plugin_manifest(path: Path) -> None:
    data = _json(path)
    plugin = path.parent.name
    extra = set(OFF_SCHEMA.get(plugin, ()))
    assert extra <= set(data), f"{plugin}: OFF_SCHEMA lists keys it no longer has"
    errors = _errors(
        _validator(AGENT_PLUGINS / "plugin.schema.json"),
        {k: v for k, v in data.items() if k not in extra},
    )
    assert not errors, errors
    assert data["name"] == plugin
    assert SEMVER.match(data.get("version", "")), data.get("version")
    assert str(data.get("description", "")).strip()
    ext = (data.get("extensions") or {}).get(CLIO) or {}
    assert set(ext) <= EXTENSION_FIELDS, set(ext) - EXTENSION_FIELDS
    if path.is_relative_to(PLUGINS):
        for ref in [*ext.get("requires", []), *ext.get("members", [])]:
            assert ref.split("@", 1)[0] in PLUGIN_NAMES, ref
    if ext.get("kind") == "pack":
        assert ext.get("members")
        assert not (path.parent / "skills").exists()
        assert not (path.parent / "mcp.json").exists()


@pytest.mark.parametrize("path", MCP_CONFIGS, ids=_ids(MCP_CONFIGS))
def test_mcp_config(path: Path) -> None:
    data = _json(path)
    errors = _errors(_validator(AGENT_PLUGINS / "mcp.schema.json"), data)
    assert not errors, errors
    for name, server in data["mcpServers"].items():
        assert re.match(r"^[A-Za-z0-9][A-Za-z0-9-]*$", name), name
        args = server.get("args", [])
        if server.get("command") == "uv" and "--project" in args:
            # A uv-run server installs its lock and never resolves on the person's computer.
            assert {"--locked", "--frozen"} & set(args), (name, args)
            project = args[args.index("--project") + 1].replace(
                "${PLUGIN_ROOT}", str(path.parent)
            )
            assert (Path(project) / "uv.lock").is_file(), project


def test_every_stdio_plugin_ships_a_tools_manifest() -> None:
    stdio = {
        p.parent.name
        for p in PLUGINS.glob("*/mcp.json")
        if any(s.get("type") == "stdio" for s in _json(p)["mcpServers"].values())
    }
    assert stdio == {p.parent.name for p in TOOL_MANIFESTS}


@pytest.mark.parametrize("path", TOOL_MANIFESTS, ids=_ids(TOOL_MANIFESTS))
def test_tools_manifest(path: Path) -> None:
    data = _json(path)
    errors = _errors(_validator(SCHEMAS / "tools.schema.json"), data)
    assert not errors, errors
    assert data["plugin_version"] == _json(path.parent / "plugin.json")["version"]
    names = [tool["name"] for tool in data["tools"]]
    assert names and len(names) == len(set(names)), names


def test_skill_names_match_their_folders_and_are_unique() -> None:
    seen: dict[str, str] = {}
    bad = []
    for skill in sorted(PLUGINS.glob("*/skills/*/SKILL.md")):
        name, plugin = skill.parent.name, skill.parents[2].name
        meta = _frontmatter(skill)
        if (
            not SKILL_NAME.match(name)
            or meta.get("name") != name
            or not meta.get("description")
        ):
            bad.append(f"{plugin}/{name}")
        if name in seen:
            bad.append(f"{plugin}/{name} also in {seen[name]}")
        seen[name] = plugin
    assert not bad, bad


SCHEMA_FILES = sorted(
    p
    for p in ROOT.rglob("*.schema.json")
    if not {".git", ".venv", "node_modules"} & set(p.parts)
)


@pytest.mark.parametrize("path", SCHEMA_FILES, ids=_ids(SCHEMA_FILES))
def test_schema_files_are_valid_json_schema(path: Path) -> None:
    Draft202012Validator.check_schema(_json(path))


def test_clio_relay_server_pins_a_released_wheel_and_builds_nothing() -> None:
    project = tomllib.loads(
        (PLUGINS / "clio-relay" / "server" / "pyproject.toml").read_text("utf-8")
    )
    (source,) = project["project"]["dependencies"]
    assert RELAY_WHEEL.match(source), source
    assert project["tool"]["uv"]["no-build"] is True


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): _sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def test_home_assistant_vendored_skill_matches_its_lock() -> None:
    plugin = PLUGINS / "home-assistant"
    lock = _json(plugin / "import-lock.json")
    assert re.match(r"^[0-9a-f]{40}$", lock["revision"])
    vendored = plugin / "skills" / "home-assistant-best-practices"
    assert _tree(vendored) == lock["files"]
    assert (vendored / lock["license_file"]).is_file()


def test_weather_vendored_ecmwf_skills_match_their_lock() -> None:
    plugin = PLUGINS / "weather"
    lock = _json(plugin / "import-lock.json")
    assert re.match(r"^[0-9a-f]{40}$", lock["revision"])
    for name, entry in lock["skills"].items():
        folder = plugin / "skills" / name
        assert _tree(folder) == entry["files"], name
        assert (folder / entry["license_file"]).is_file(), name


PINS = sorted(PLUGINS.glob("*/fork-skills.json")) + sorted(
    PLUGINS.glob("*/pinned-skills.json")
)


@pytest.mark.parametrize("path", PINS, ids=_ids(PINS))
def test_pinned_skill_copies_match_their_pin(path: Path) -> None:
    """Skills copied from another repository are byte for byte what the pin lists.

    A pin names the repository and the 40-hex commit and hashes every copied file under
    ``files``. A folder holds those files and nothing else, except the files the plugin
    wrote itself, which the pin lists under ``own_files`` (kicad has none).
    """
    plugin = path.parent
    pin = _json(path)
    assert pin["repository"]
    assert re.match(r"^[0-9a-f]{40}$", pin["commit"])
    own = set(pin.get("own_files", []))
    folders = {name.split("/")[1] for name in [*pin["files"], *own]}
    present = {
        f"skills/{folder}/{rel}": digest
        for folder in sorted(folders)
        for rel, digest in _tree(plugin / "skills" / folder).items()
    }
    assert own <= set(present), own - set(present)
    copied = {name: digest for name, digest in present.items() if name not in own}
    assert copied == pin["files"]


def test_teardown_upstream_licence_is_verbatim() -> None:
    plugin = PLUGINS / "teardown"
    recorded = _json(plugin / "upstream.json")["files"]["LICENSE"]
    licence = (plugin / "LICENSE.upstream").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(licence).hexdigest() == recorded
