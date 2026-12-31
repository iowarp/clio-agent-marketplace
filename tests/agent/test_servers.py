"""D2: each plugin's MCP servers start through clio-agent's own spawn path (the same
expansion, provisioning and client the agent uses) and offer exactly the tools the
plugin ships in ``tools.json``.

``CLIO_D2_SERVERS=all`` starts every server; otherwise the servers this marketplace
owns plus one clio-kit canary (clio-kit's own CI smokes the rest on every kit change).
A mismatch writes the live manifest to ``$CLIO_TOOLS_ARTIFACT_DIR/<plugin>/tools.json``.
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / "plugins"
TOOL_FIELDS = ("name", "title", "description", "inputSchema", "annotations")
KIT_CANARY = "grids"
START_TIMEOUT_S = 300.0


def _mcp(plugin: str) -> dict[str, Any]:
    return json.loads((PLUGINS / plugin / "mcp.json").read_text("utf-8"))["mcpServers"]


def _selected() -> list[str]:
    plugins = sorted(p.parent.name for p in PLUGINS.glob("*/mcp.json"))
    if os.environ.get("CLIO_D2_SERVERS", "").strip() == "all":
        return plugins
    own = [
        p
        for p in plugins
        if any(s.get("command") != "clio-kit" for s in _mcp(p).values())
    ]
    return sorted({*own, KIT_CANARY})


def _specs(record: Any, scratch: Path) -> dict[str, Any]:
    """``{server: MCPServerSpec}`` exactly as the agent builds them for a session."""

    from clio_agent.gact.agents.resolution import supplied_server_values
    from clio_agent.plugins.server_rows import server_row
    from clio_agent.plugins.servers import server_declarations
    from clio_agent.tools.mcp_config import specs_from_mapping

    rows = {
        name: server_row(record, name, spec)
        for name, spec in record.mcp_servers.items()
        if spec.get("type") != "clio-connection"
    }
    # The running app's seams a server value is read from: its API port and the
    # native provenance journal the CLIO_PROVENANCE_CONFIG handoff names.
    journal = SimpleNamespace(replay_paths=(scratch / "journal",))
    app = SimpleNamespace(
        state=SimpleNamespace(api_port=8799, semantic_trace_backend=journal)
    )
    supplied = supplied_server_values(app, rows, workspace_root=scratch)
    grouped = server_declarations(rows, supplied)
    return {
        name: spec
        for group in grouped.values()
        for name, spec in specs_from_mapping(
            group, source=f"plugin:{record.id}"
        ).items()
    }


async def _list_tools(name: str, spec: Any, scratch: Path) -> list[dict[str, Any]]:
    from clio_agent.tools.mcp_config import transport_for
    from clio_agent.tools.mcp_runtime import make_mcp_client

    client = make_mcp_client(
        transport_for(spec, cwd=str(scratch)),
        server_id=name,
        initialization_timeout=START_TIMEOUT_S,
    )
    async with client:
        tools = await client.list_tools()
    rows = [
        tool.model_dump(by_alias=True, exclude_none=True, mode="json") for tool in tools
    ]
    return [{key: row[key] for key in TOOL_FIELDS if key in row} for row in rows]


def _render(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


@pytest.fixture
def scratch(plugin: str) -> Iterator[Path]:
    with tempfile.TemporaryDirectory(
        prefix=f"d2-{plugin}-",
        dir=os.environ.get("RUNNER_TEMP"),
        ignore_cleanup_errors=True,
    ) as folder:
        yield Path(folder)


@pytest.mark.parametrize("plugin", _selected())
def test_servers_start_and_offer_exactly_the_shipped_tools(
    plugin: str, scratch: Path, records
) -> None:
    from clio_agent.tools import mcp_prepare

    record = records[plugin]
    specs = _specs(record, scratch)
    declared = list(_mcp(plugin))
    assert sorted(specs) == sorted(declared)

    tools: list[dict[str, Any]] = []
    for name in declared:
        spec = specs[name]
        assert spec.usable and spec.transport == "stdio", (name, spec)
        mcp_prepare.provision(name, spec, cwd=str(scratch))
        tools += asyncio.run(_list_tools(name, spec, scratch))

    shipped_path = PLUGINS / plugin / "tools.json"
    live = {"plugin_version": record.version, "tools": tools}
    shipped = (
        json.loads(shipped_path.read_text("utf-8")) if shipped_path.is_file() else {}
    )
    if live != shipped and os.environ.get("CLIO_TOOLS_ARTIFACT_DIR"):
        out = Path(os.environ["CLIO_TOOLS_ARTIFACT_DIR"]) / plugin / "tools.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(_render(live), encoding="utf-8")
    assert [t["name"] for t in tools] == [t["name"] for t in shipped.get("tools", [])]
    assert live == shipped, f"{plugin}: tools.json differs from the live servers"
