"""Exercise real plugin snapshots and ACP discovery without running either CLI."""

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

PLUGINS = Path(__file__).resolve().parents[2] / "plugins"


@pytest.fixture
def peers(tmp_path):
    from clio_agent.gact.external_agents.manager import ExternalAgentManager
    from clio_agent.plugins.service import PluginService
    from clio_agent.plugins.store import PluginStore

    store = PluginStore(tmp_path / "store")
    app = SimpleNamespace(state=SimpleNamespace(plugin_service=PluginService(store)))
    return store, ExternalAgentManager(app)


@pytest.mark.parametrize(
    ("removed", "peer", "role", "remaining"),
    [
        ("coding", "clio-coder", "coder", "claude-code"),
        ("coding-claude", "claude-code", "claude-code", "clio-coder"),
    ],
)
def test_peer_install_trust_coexistence_and_removal(
    peers, removed, peer, role, remaining
):
    store, manager = peers
    for plugin in ("coding-claude", "coding"):
        store.install(str(PLUGINS / plugin), name=plugin)
        assert plugin not in {
            d.plugin_id for d in manager.discover_declarations().values()
        }
        store.trust(plugin)

    found = manager.discover_declarations()
    coder = found["clio-coder"]
    claude = found["claude-code"]
    assert coder.subagent_id == "coder" and claude.subagent_id == "claude-code"
    assert coder.surfaces == ("code",) and not claude.surfaces
    assert coder.workspace_mode == claude.workspace_mode == "worktree"
    assert not coder.model_proxy and coder.mcp_bridge
    assert not claude.model_proxy and not claude.mcp_bridge
    assert manager.get_agent("clio-coder").declaration == coder
    assert manager.find_subagent_declaration("coder") == coder

    store.uninstall(removed)
    assert manager.get_declaration(remaining) == found[remaining]
    assert not manager.check_availability_sync(peer).available
    assert manager.find_subagent_declaration(role) is None


def test_native_adapter_availability_and_launch_plan(peers, tmp_path, monkeypatch):
    from clio_agent.gact.external_agents.acp import load_launcher
    from clio_agent.gact.external_agents.types import coerce_launch_plan

    store, manager = peers
    store.install(str(PLUGINS / "coding-claude"), name="coding-claude")
    store.trust("coding-claude")
    binaries = {}
    monkeypatch.setattr(shutil, "which", binaries.get)
    availability = manager.check_availability_sync
    assert availability("claude-code").reason == "claude_cli_not_found"
    binaries["claude"] = str(tmp_path / "claude")
    assert availability("claude-code").reason == "claude_adapter_not_found"
    binaries["claude-code-acp"] = str(tmp_path / "legacy")
    assert availability("claude-code").details["binary"] == binaries["claude-code-acp"]
    assert not manager.delegable_external_subagents(allowed_plugins={"delegation"})
    roles = manager.delegable_external_subagents(allowed_plugins={"coding-claude"})
    assert [role["id"] for role in roles] == ["claude-code"]

    binaries["claude-agent-acp"] = str(tmp_path / "preferred")
    launcher = load_launcher(manager.discover_declarations()["claude-code"])
    assert launcher is not None
    for name in (
        "ANTHROPIC_API_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "CLIO_MODEL_PROXY_TOKEN",
    ):
        monkeypatch.setenv(name, "not-for-the-child")
    plan = coerce_launch_plan(
        launcher.prepare_launch(
            session_id="example",
            instance_home=str(tmp_path / "home"),
            cwd=str(tmp_path / "checkout"),
            proxy_token="not-for-the-child",
            extra_env={"UNRELATED": "not-for-the-child"},
        )
    )
    assert plan.argv == (binaries["claude-agent-acp"],)
    assert plan.env["CLAUDE_CODE_EXECUTABLE"] == binaries["claude"]
    assert "not-for-the-child" not in plan.env.values()
    assert plan.metadata["inherit_env"] is False
    assert plan.metadata["ask_mode"] == "default"
    assert plan.agent_cwd == plan.cwd == str(tmp_path / "checkout")
