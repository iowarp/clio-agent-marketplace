"""D1: the marketplace installs into a real clio-agent the way a person gets it, the
auto-trusted default ``clio`` marketplace, and every plugin and agent loads."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / "plugins"
SHIPPED = sorted(p.parent.name for p in PLUGINS.glob("*/plugin.json"))


def _manifest() -> dict[str, Any]:
    return json.loads((ROOT / "ai.iowarp.clio" / "marketplace.json").read_text("utf-8"))


def _federated() -> list[str]:
    return [entry["name"] for entry in _manifest().get("plugins", [])]


def _agent_ids() -> list[str]:
    ids = []
    for path in sorted((ROOT / "agents").glob("*.py")):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if not isinstance(node, ast.ClassDef):
                continue
            for stmt in node.body:
                if (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and stmt.targets[0].id == "id"
                ):
                    ids.append(ast.literal_eval(stmt.value))
    return sorted(ids)


def _errors(diagnostics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [d for d in diagnostics if d.get("severity") == "error"]


def test_this_running_clio_accepts_the_marketplace_floor() -> None:
    from clio_agent.plugins.marketplace_updates import (
        clio_version_compatible,
        read_manifest_min_clio_version,
    )

    floor = read_manifest_min_clio_version(ROOT)
    assert floor == _manifest()["min_clio_version"]
    assert clio_version_compatible(floor), floor


def test_default_install_is_trusted_and_loads_every_plugin_and_agent(installed) -> None:
    _, summary = installed
    assert summary["marketplace"] == "clio"
    assert summary["trusted"] is True
    assert summary["pending_trust"] == []
    assert not _errors(summary["diagnostics"]), _errors(summary["diagnostics"])
    assert sorted(summary["plugins"]) == sorted([*SHIPPED, *_federated()])
    assert sorted(summary["agents"]) == _agent_ids()


def test_federated_git_subdir_plugins_are_fetched_and_load(records) -> None:
    for entry in _manifest().get("plugins", []):
        assert entry["source"]["source"] == "git-subdir", entry
        record = records[entry["name"]]
        assert not record.errors, record.errors
        assert record.skills, f"{entry['name']} loaded no skills"


def _skill_dirs(plugin: Path) -> list[str]:
    return sorted(p.parent.name for p in plugin.glob("skills/*/SKILL.md"))


def _servers(plugin: Path) -> list[str]:
    """``mcp.json`` servers plus the connector connections ``plugin.json`` names."""

    path = plugin / "mcp.json"
    servers = (
        list(json.loads(path.read_text("utf-8"))["mcpServers"])
        if path.is_file()
        else []
    )
    manifest = json.loads((plugin / "plugin.json").read_text("utf-8"))
    clio = (manifest.get("extensions") or {}).get("ai.iowarp.clio") or {}
    return sorted([*servers, *(clio.get("connections") or {})])


def _catalogs(plugin: Path) -> list[str]:
    return sorted(
        p.parent.name for p in plugin.glob("ai.iowarp.clio/a2ui/*/catalog.json")
    )


def test_every_plugin_record_carries_its_skills_servers_and_catalogs(records) -> None:
    wrong = {}
    for plugin in SHIPPED:
        record = records[plugin]
        root = PLUGINS / plugin
        got = {
            "skills": sorted(s.id for s in record.skills),
            "servers": sorted(record.mcp_servers),
            "catalogs": sorted(c.id for c in record.catalogs if c.path),
            "errors": list(record.errors),
        }
        want = {
            "skills": _skill_dirs(root),
            "servers": _servers(root),
            "catalogs": _catalogs(root),
            "errors": [],
        }
        for part, loaded in got.items():
            if loaded != want[part]:
                wrong[f"{plugin} {part}"] = {
                    "loaded": loaded,
                    "shipped": want[part],
                    "diagnostics": [d.message for d in record.diagnostics],
                }
    assert not wrong, json.dumps(wrong, indent=2)


def test_every_agent_spec_resolves(installed) -> None:
    from clio_agent.plugins.check import check

    service, _ = installed
    report = check(installed="clio", service=service)
    assert report.ok, report.render()


def test_claude_peer_requires_opt_in(installed, records) -> None:
    from clio import PluginRef

    service, _ = installed
    for spec in service.store.agent_specs().values():
        assert "coding-claude" not in {p.ref.id for p in spec.plugins}, spec.id
    for record in records.values():
        for ref in (*record.requires, *record.members):
            assert PluginRef.parse(ref).id != "coding-claude", record.id


def test_the_checkout_and_the_smoke_marketplace_pass_plugin_check() -> None:
    from clio_agent.plugins.check import check

    for path in (ROOT, ROOT / "testing"):
        report = check(path)
        assert report.ok, report.render()
