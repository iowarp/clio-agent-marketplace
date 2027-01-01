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

    found = {d.id: d for d in manager.discover_declarations().values()}
    coder = found["clio-coder"]
    claude = found["claude-code"]
    assert coder.subagent_id == "coder" and claude.subagent_id == "claude-code"
    assert coder.surfaces == ("code",) and not claude.surfaces
    assert coder.workspace_mode == claude.workspace_mode == "worktree"
    assert not coder.model_proxy and coder.mcp_bridge
    assert not claude.model_proxy and not claude.mcp_bridge
    assert manager.get_agent("clio-coder").declaration == coder
    assert [d for d in found.values() if d.subagent_id == "coder"] == [coder]

    store.uninstall(removed)
    assert manager.get_declaration(remaining) == found[remaining]
    assert not manager.check_availability_sync(peer).available
    assert role not in {d.subagent_id for d in manager.discover_declarations().values()}


@pytest.fixture
def claude_peer(peers, monkeypatch):
    store, manager = peers
    store.install(str(PLUGINS / "coding-claude"), name="coding-claude")
    store.trust("coding-claude")
    binaries = {}
    monkeypatch.setattr(shutil, "which", binaries.get)
    return manager, binaries


def test_native_adapter_availability_and_launch_plan(
    claude_peer, tmp_path, monkeypatch
):
    from clio_agent.gact.external_agents.acp import load_launcher
    from clio_agent.gact.external_agents.types import (
        coerce_availability,
        coerce_launch_plan,
    )

    manager, binaries = claude_peer
    launcher = load_launcher(manager.get_declaration("claude-code"))
    assert launcher is not None
    binaries["claude"] = str(tmp_path / "claude")
    binaries["claude-code-acp"] = str(tmp_path / "legacy")
    discovered = coerce_availability(launcher.check_availability())
    assert discovered.available
    assert discovered.details["binary"] == binaries["claude-code-acp"]
    assert discovered.details["requires_host_fence"] is True

    binaries["claude-agent-acp"] = str(tmp_path / "preferred")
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


def test_claude_delegation_requires_live_host_fence(claude_peer, tmp_path, monkeypatch):
    from clio_agent.gact import sandbox_setup
    from clio_agent.runtime import sandbox

    manager, binaries = claude_peer
    monkeypatch.setattr(sandbox_setup, "setup_in_progress", lambda: False)
    monkeypatch.setattr(sandbox, "current_state", lambda: None)
    availability = manager.check_availability_sync
    assert availability("claude-code").reason == "claude_cli_not_found"
    binaries["claude"] = str(tmp_path / "claude")
    assert availability("claude-code").reason == "claude_adapter_not_found"
    binaries["claude-agent-acp"] = str(tmp_path / "preferred")
    refused = availability("claude-code")
    assert not refused.available
    assert refused.reason == sandbox.REASON_NOT_INSTALLED

    fence = sandbox.SandboxResult(
        mechanism=sandbox.MECHANISM_LANDLOCK,
        active=True,
        reason=sandbox.REASON_FENCE_ACTIVE,
    )
    monkeypatch.setattr(sandbox, "current_state", lambda: fence)
    ready = availability("claude-code")
    assert ready.available
    assert ready.details["binary"] == binaries["claude-agent-acp"]
    declared = manager.get_declaration("claude-code")
    assert (declared.plugin_id, declared.subagent_id) == ("coding-claude", "claude-code")
