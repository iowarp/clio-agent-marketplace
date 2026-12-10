"""Dependency-free layout policy for the native plugin marketplace.

``clio-agent plugin check .`` is the authoritative validator (it loads every
plugin and resolves every agent exactly as install does). These checks run
without clio-agent so a plain interpreter catches layout drift early: plugin
manifests, skill folder names, fragment ids, agent classes, and that no
retired Agent Blueprint file comes back.
"""

from __future__ import annotations

import ast
import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "plugins"
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
MANIFEST_FIELDS = {
    "$schema",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "category",
    "extensions",
}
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
    "accounts",
    "elicitation",
    "title",
    "navigation",
    "setup",
}
SKILL_NAME = re.compile(r"^[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9]))*$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def _frontmatter(path: Path) -> dict[str, str]:
    """Top-level ``key: value`` pairs of a Markdown file's frontmatter."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    head = text.split("---", 2)[1]
    return {
        key.strip(): value.strip()
        for key, value in (line.split(":", 1) for line in head.splitlines() if ":" in line)
        if not key.startswith((" ", "\t", "-"))
    }


def _plugins() -> list[Path]:
    return sorted(path.parent for path in PLUGINS.glob("*/plugin.json"))


class PluginManifestTests(unittest.TestCase):
    def test_every_plugin_manifest_is_agent_plugins_1_0_0(self) -> None:
        for plugin in _plugins():
            with self.subTest(plugin=plugin.name):
                data = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
                self.assertEqual(data["$schema"], SCHEMA)
                self.assertEqual(data["name"], plugin.name)
                self.assertRegex(data["version"], SEMVER)
                self.assertTrue(data["description"].strip())
                self.assertLessEqual(set(data), MANIFEST_FIELDS)
                ext = (data.get("extensions") or {}).get("ai.iowarp.clio") or {}
                self.assertLessEqual(set(ext), EXTENSION_FIELDS)
                if ext.get("kind") == "pack":
                    self.assertTrue(ext.get("members"))
                    self.assertFalse((plugin / "skills").exists())
                    self.assertFalse((plugin / "mcp.json").exists())

    def test_requirements_and_members_name_shipped_plugins(self) -> None:
        shipped = {plugin.name for plugin in _plugins()} | {"core", "orchestration"}
        for plugin in _plugins():
            data = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
            ext = (data.get("extensions") or {}).get("ai.iowarp.clio") or {}
            for ref in [*ext.get("requires", []), *ext.get("members", [])]:
                with self.subTest(plugin=plugin.name, ref=ref):
                    self.assertIn(ref.split("@", 1)[0], shipped)

    def test_mcp_configs_are_stdio_or_remote_and_never_blueprint_relative(self) -> None:
        for path in sorted(PLUGINS.glob("*/mcp.json")):
            with self.subTest(plugin=path.parent.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(set(data), {"$schema", "mcpServers"})
                self.assertEqual(data["$schema"], MCP_SCHEMA)
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("CLIO_BLUEPRINT_DIR", text)
                self.assertNotIn("agent-blueprints", text)
                for name, server in data["mcpServers"].items():
                    self.assertRegex(name, r"^[A-Za-z0-9][A-Za-z0-9-]*$")
                    self.assertIn(server["type"], ("stdio", "streamable-http", "sse"))


    def test_uv_run_servers_install_only_their_lock(self) -> None:
        # A server run with ``uv run --project`` installs from its lock and never resolves
        # again on the person's computer: ``--locked`` also fails when the lock is out of
        # date; ``--frozen`` (clio-relay, spack) installs the lock as it stands.
        for path in sorted(PLUGINS.glob("*/mcp.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for name, server in data["mcpServers"].items():
                args = server.get("args", [])
                if server.get("command") != "uv" or "--project" not in args:
                    continue
                with self.subTest(plugin=path.parent.name, server=name):
                    self.assertTrue({"--locked", "--frozen"} & set(args), args)
                    project = args[args.index("--project") + 1]
                    folder = project.replace("${PLUGIN_ROOT}", str(path.parent))
                    self.assertTrue((Path(folder) / "uv.lock").is_file(), folder)


class SkillAndFragmentTests(unittest.TestCase):
    def test_skill_names_match_their_hyphenated_folders(self) -> None:
        seen: dict[str, str] = {}
        for skill in sorted(PLUGINS.glob("*/skills/*/SKILL.md")):
            name = skill.parent.name
            with self.subTest(skill=f"{skill.parents[2].name}/{name}"):
                self.assertRegex(name, SKILL_NAME)
                self.assertEqual(_frontmatter(skill).get("name"), name)
                self.assertTrue(_frontmatter(skill).get("description"))
                self.assertNotIn(name, seen, f"also shipped by {seen.get(name)}")
                seen[name] = skill.parents[2].name

    def test_fragments_carry_their_plugin_id_and_a_known_section(self) -> None:
        for fragment in sorted(PLUGINS.glob("*/ai.iowarp.clio/prompt/**/*.md")):
            meta = _frontmatter(fragment)
            if "section" not in meta:
                continue
            plugin = fragment.relative_to(PLUGINS).parts[0]
            with self.subTest(fragment=fragment.relative_to(PLUGINS).as_posix()):
                self.assertTrue(meta["id"].startswith(f"{plugin}."))
                self.assertIn(meta["section"], ("capabilities", "domain"))

    def test_subagent_prompt_files_exist(self) -> None:
        for module in sorted(PLUGINS.glob("*/ai.iowarp.clio/subagents/*.py")):
            clio = module.parents[1]
            for match in re.findall(r'PromptFile\("([^"]+)"\)', module.read_text("utf-8")):
                with self.subTest(subagent=module.relative_to(PLUGINS).as_posix()):
                    self.assertTrue((clio / match).is_file())


class ClioRelayPluginTests(unittest.TestCase):
    """The clio-relay plugin's manifest and launch, which the marketplace alone keeps.

    Relay's ``plugin/`` ships only its A2UI catalog; these checks moved here from
    relay's ``tests/relay_next/test_plugin.py`` with the files they cover.
    """

    PLUGIN = PLUGINS / "clio-relay"
    WHEEL = (
        r"clio-relay\[tapis\] @ https://github\.com/iowarp/clio-relay/releases/download/"
        r"v(?P<v>[0-9][^/]*)/clio_relay-(?P=v)-py3-none-any\.whl"
    )

    def _clio(self) -> dict:
        manifest = json.loads((self.PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        self.assertNotIn("title", manifest)
        return manifest["extensions"]["ai.iowarp.clio"]

    def _server(self) -> dict:
        mcp = json.loads((self.PLUGIN / "mcp.json").read_text(encoding="utf-8"))
        servers = mcp["mcpServers"]
        self.assertEqual(list(servers), ["relay"])
        return servers["relay"]

    def test_the_manifest_names_the_compute_page_and_its_sign_ins(self) -> None:
        clio = self._clio()
        self.assertEqual(clio["title"], "Relay")
        # Compute is a page in CLIO's left bar, not a tab; its id must not be a tab's.
        self.assertNotIn("tabs", clio)
        page = clio["navigation"]
        self.assertEqual(
            (page["id"], page["title"], page["resource"]),
            ("compute", "Compute", "a2ui://clio-relay/compute"),
        )
        self.assertNotIn("server", page)  # mcp.json has a single server
        self.assertEqual([row["provider"] for row in clio["accounts"]], ["globus"])
        self.assertEqual(
            clio["elicitation"], {"loopback": True, "origins": ["https://tacc.tapis.io"]}
        )

    def test_the_setup_file_is_the_sites_file_relay_writes(self) -> None:
        clio = self._clio()
        self.assertEqual(clio["setup"]["files"], ["config/sites.yaml"])
        config = self._server()["env"]["CLIO_RELAY_CONFIG_DIR"]
        self.assertEqual(f"${{PLUGIN_DATA}}/{clio['setup']['files'][0]}", f"{config}/sites.yaml")

    def test_the_launch_runs_the_locked_relay_with_its_folders_and_globus_grant(self) -> None:
        server = self._server()
        args = server["args"]
        self.assertEqual(server["command"], "uv")
        self.assertEqual(args[:4], ["run", "--project", "${PLUGIN_ROOT}/server", "--frozen"])
        self.assertEqual(args[-2:], ["clio-relay", "serve"])
        env = server["env"]
        launched = {
            "CLIO_RELAY_CONFIG_DIR": "${PLUGIN_DATA}/config",
            "CLIO_RELAY_STATE_DIR": "${PLUGIN_DATA}/state",
            "CLIO_RELAY_GRANT_FILE_GLOBUS": "${CLIO_ACCOUNT_GLOBUS_FILE}",
        }
        self.assertEqual({key: env.get(key) for key in launched}, launched)

    def test_the_server_pins_a_released_wheel_and_builds_nothing(self) -> None:
        server = tomllib.loads(
            (self.PLUGIN / "server" / "pyproject.toml").read_text(encoding="utf-8")
        )
        (source,) = server["project"]["dependencies"]
        # The tapis extra brings tapipy; without it every Tapis call under CLIO refuses.
        self.assertRegex(source, f"^{self.WHEEL}$")
        self.assertIs(server["tool"]["uv"]["no-build"], True)

    def test_use_relay_points_at_describe_for_the_site_guide(self) -> None:
        text = (self.PLUGIN / "skills" / "use-relay" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nname: use-relay\n"))
        self.assertIn("describe(site=...)", text)
        self.assertIn("second text block", text)
        self.assertIn("`files` refuses `relay://` URIs", text)


class AgentClassTests(unittest.TestCase):
    def _classes(self) -> list[tuple[Path, ast.ClassDef]]:
        out = []
        for path in sorted((ROOT / "agents").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            out.extend((path, node) for node in tree.body if isinstance(node, ast.ClassDef))
        return out

    def test_every_agent_has_a_unique_id_and_inherits_core(self) -> None:
        ids: set[str] = set()
        for path, node in self._classes():
            fields = {
                target.id: stmt.value
                for stmt in node.body
                if isinstance(stmt, ast.Assign)
                for target in stmt.targets
                if isinstance(target, ast.Name)
            }
            with self.subTest(agent=f"{path.name}:{node.name}"):
                agent_id = ast.literal_eval(fields["id"])
                self.assertNotIn(agent_id, ids)
                ids.add(agent_id)
                if "version" in fields:
                    self.assertRegex(ast.literal_eval(fields["version"]), SEMVER)
                self.assertTrue(ast.literal_eval(fields["role"]))
                plugins = fields.get("plugins")
                if plugins is None:  # inherits its parent's list unchanged
                    continue
                # Agent.plugins + [...] keeps "core"; a literal list must name it.
                if isinstance(plugins, ast.BinOp):
                    self.assertIsInstance(plugins.left, ast.Attribute)
                    self.assertEqual(plugins.left.attr, "plugins")
                else:
                    self.assertIn("core", ast.literal_eval(plugins))

    def test_no_agent_blueprint_files_remain(self) -> None:
        leftovers = [
            path.relative_to(ROOT).as_posix()
            for pattern in ("**/AGENT.md", "**/clio-pack.yaml", "*/experts/*.md")
            for path in ROOT.glob(pattern)
            if ".git" not in path.parts
        ]
        self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
