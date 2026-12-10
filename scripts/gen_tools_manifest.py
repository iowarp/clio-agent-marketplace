#!/usr/bin/env python3
"""Generate or verify ``plugins/<p>/tools.json`` from live MCP ``tools/list`` responses.

For every plugin under ``plugins/`` that declares an ``mcp.json``, this script starts
each stdio MCP server the same way CLIO launches it, runs ``initialize`` + ``tools/list``
over stdio JSON-RPC, and writes ``plugins/<p>/tools.json`` with::

    {
      "plugin_version": "<version from plugin.json>",
      "tools": [
        {
          "name": ...,
          "title": ...,          # omitted if the server did not declare one
          "description": ...,    # omitted if the server did not declare one
          "inputSchema": ...,
          "annotations": ...     # omitted if the server did not declare any
        }
      ]
    }

Titles and annotations are kept verbatim from the server's ``tools/list`` response;
nothing is invented or added.

Usage:
    python scripts/gen_tools_manifest.py --clio-kit-version 2.14.0
    python scripts/gen_tools_manifest.py --clio-kit-version 2.14.0 --check
    python scripts/gen_tools_manifest.py clio-relay   # non-clio-kit plugin(s)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PLUGINS_DIR = ROOT / "plugins"
TOOL_FIELDS = ("name", "title", "description", "inputSchema", "annotations")
VAR_PATTERN = re.compile(r"\$\{([A-Za-z0-9_]+)(?::-(.*?))?\}")
PROTOCOL_VERSION = "2025-06-18"


class ServerLaunchError(RuntimeError):
    """Raised when an MCP server cannot be started or does not answer tools/list."""


def _substitute(value: str, variables: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key, default = match.group(1), match.group(2)
        if key in variables:
            return variables[key]
        if key in os.environ:
            return os.environ[key]
        return default if default is not None else ""

    return VAR_PATTERN.sub(replace, value)


def _probe_stdio_server(
    command: list[str],
    env: dict[str, str],
    *,
    cwd: Path,
    timeout: float,
) -> list[dict[str, Any]]:
    try:
        proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(cwd),
            env=env,
        )
    except OSError as exc:
        raise ServerLaunchError(f"could not start {command[0]!r}: {exc}") from exc

    assert proc.stdin is not None
    assert proc.stdout is not None
    assert proc.stderr is not None

    stderr_chunks: list[str] = []

    def _drain_stderr() -> None:
        try:
            for chunk in iter(lambda: proc.stderr.read(4096), ""):  # type: ignore[union-attr]
                stderr_chunks.append(chunk)
        except Exception:
            pass

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()

    result_box: dict[str, Any] = {}

    def _communicate() -> None:
        non_json_lines: list[str] = []

        def send(msg: dict[str, Any]) -> None:
            assert proc.stdin is not None
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()

        def recv_id(target_id: int) -> dict[str, Any]:
            assert proc.stdout is not None
            while True:
                line = proc.stdout.readline()
                if not line:
                    hint = f" ({non_json_lines[0]})" if non_json_lines else ""
                    raise ServerLaunchError(f"EOF before response id={target_id}{hint}")
                stripped = line.strip()
                if not stripped.startswith("{"):
                    if stripped:
                        non_json_lines.append(stripped)
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict) and obj.get("id") == target_id:
                    return obj

        try:
            send(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": "gen-tools-manifest", "version": "1.0"},
                    },
                }
            )
            init_res = recv_id(1)
            if "error" in init_res:
                raise ServerLaunchError(f"initialize failed: {init_res['error']}")
            send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            list_res = recv_id(2)
            if "error" in list_res:
                raise ServerLaunchError(f"tools/list failed: {list_res['error']}")
            tools = (list_res.get("result") or {}).get("tools")
            if not isinstance(tools, list):
                raise ServerLaunchError("tools/list returned no tools array")
            result_box["tools"] = tools
        except Exception as exc:  # noqa: BLE001
            result_box["error"] = exc

    worker = threading.Thread(target=_communicate, daemon=True)
    worker.start()
    worker.join(timeout=timeout)

    try:
        proc.stdin.close()
    except Exception:
        pass
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
    stderr_thread.join(timeout=2)

    stderr_text = "".join(stderr_chunks).strip()
    if worker.is_alive():
        detail = f"; stderr: {stderr_text[-400:]}" if stderr_text else ""
        raise ServerLaunchError(f"timed out after {timeout:.0f}s{detail}")
    if "error" in result_box:
        err = result_box["error"]
        detail = f"; stderr: {stderr_text[-400:]}" if stderr_text else ""
        raise ServerLaunchError(f"{err}{detail}") from err

    raw_tools: list[dict[str, Any]] = result_box["tools"]
    return [
        {field: tool[field] for field in TOOL_FIELDS if field in tool and tool[field] is not None}
        for tool in raw_tools
    ]


def _uses_clio_kit(plugin_dir: Path) -> bool:
    mcp_json = json.loads((plugin_dir / "mcp.json").read_text(encoding="utf-8"))
    servers: dict[str, Any] = mcp_json.get("mcpServers") or {}
    return any(str(cfg.get("command", "")) == "clio-kit" for cfg in servers.values())


def _collect_plugin_tools(
    plugin_dir: Path,
    scratch_dir: Path,
    *,
    timeout: float,
    clio_kit_version: str | None,
) -> dict[str, Any]:
    plugin_json = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
    mcp_json = json.loads((plugin_dir / "mcp.json").read_text(encoding="utf-8"))
    servers: dict[str, Any] = mcp_json.get("mcpServers") or {}
    if not servers:
        raise ServerLaunchError("mcp.json declares no mcpServers")

    plugin_scratch = scratch_dir / plugin_dir.name
    plugin_data = plugin_scratch / "data"
    plugin_data.mkdir(parents=True, exist_ok=True)
    provenance_cfg = plugin_scratch / "clio-config.yaml"
    provenance_cfg.write_text(
        "provenance:\n"
        "  agentic:\n"
        "    jsonl:\n"
        "      path: provenance.jsonl\n"
        "  artifacts:\n"
        "    native:\n"
        "      workspace_root: .\n",
        encoding="utf-8",
    )

    variables = {
        "PLUGIN_ROOT": str(plugin_dir),
        "PLUGIN_DATA": str(plugin_data),
        "CLIO_PROVENANCE_CONFIG": str(provenance_cfg),
        "CLIO_SECRET_BENCH_SEED": "gen-tools-manifest-seed",
        "CLIO_SECRET_WORDLE_SEED": "gen-tools-manifest-seed",
        "CLIO_SOURCE_RANGE_ORIGIN": "",
        "CLIO_ACCOUNT_GLOBUS_FILE": str(plugin_scratch / "globus.json"),
        "CLIO_SAVED_SSH_CONFIG": "",
    }

    collected: list[dict[str, Any]] = []
    for server_name, server_cfg in servers.items():
        if server_cfg.get("type") != "stdio":
            raise ServerLaunchError(
                f"server {server_name!r} has unsupported transport {server_cfg.get('type')!r}"
            )
        raw_cmd = _substitute(str(server_cfg["command"]), variables)
        raw_args = [_substitute(str(arg), variables) for arg in server_cfg.get("args", [])]
        env = {
            **os.environ,
            "FASTMCP_SHOW_CLI_BANNER": "false",
        }
        env.setdefault("UV_PYTHON", "3.13")
        for key, val in (server_cfg.get("env") or {}).items():
            env[str(key)] = _substitute(str(val), variables)
        if raw_cmd == "clio-kit":
            if not clio_kit_version:
                raise ServerLaunchError(
                    "--clio-kit-version is required for clio-kit plugins"
                )
            command = [
                "uvx",
                "--python",
                env["UV_PYTHON"],
                f"clio-kit=={clio_kit_version}",
                *raw_args,
            ]
        else:
            command = [raw_cmd, *raw_args]
        tools = _probe_stdio_server(command, env, cwd=plugin_scratch, timeout=timeout)
        collected.extend(tools)

    return {
        "plugin_version": str(plugin_json["version"]),
        "tools": collected,
    }


def _mcp_plugins(selected: list[str]) -> list[Path]:
    all_plugins = sorted(path.parent for path in PLUGINS_DIR.glob("*/mcp.json"))
    if not selected:
        return all_plugins
    wanted = set(selected)
    found = [p for p in all_plugins if p.name in wanted]
    missing = sorted(wanted - {p.name for p in found})
    if missing:
        raise SystemExit(f"Unknown or non-MCP plugin(s): {', '.join(missing)}")
    return found


def _render(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "plugins",
        nargs="*",
        help="Optional plugin names to process (default: all plugins with mcp.json).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether plugins/<p>/tools.json is missing or stale instead of writing.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat unlaunchable MCP servers as failures instead of skipping them.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=90.0,
        help="Per-server startup + tools/list timeout in seconds (default: 90).",
    )
    parser.add_argument(
        "--clio-kit-version",
        help=(
            "Explicit clio-kit version to launch via `uvx clio-kit==<version>` "
            "(required whenever any selected plugin runs clio-kit, so PATH never decides it)."
        ),
    )
    args = parser.parse_args(argv)

    plugins = _mcp_plugins(args.plugins)
    needs_clio_kit = any(_uses_clio_kit(p) for p in plugins)
    if needs_clio_kit and not args.clio_kit_version:
        parser.error(
            "--clio-kit-version is required when processing clio-kit plugins "
            "(e.g. --clio-kit-version 2.14.0)"
        )

    if args.clio_kit_version:
        print(f"clio-kit version: {args.clio_kit_version} (via uvx)", flush=True)

    scratch_dir = ROOT / ".tmp-gen-tools-manifest"
    if scratch_dir.exists():
        shutil.rmtree(scratch_dir, ignore_errors=True)
    scratch_dir.mkdir(parents=True, exist_ok=True)

    stale_or_missing: list[str] = []
    skipped: list[tuple[str, str]] = []
    ok_count = 0

    try:
        for plugin_dir in plugins:
            name = plugin_dir.name
            target = plugin_dir / "tools.json"
            try:
                payload = _collect_plugin_tools(
                    plugin_dir,
                    scratch_dir,
                    timeout=args.timeout,
                    clio_kit_version=args.clio_kit_version,
                )
            except ServerLaunchError as exc:
                reason = str(exc).splitlines()[0]
                skipped.append((name, reason))
                print(f"SKIP   {name}: {reason}", flush=True)
                continue

            rendered = _render(payload)
            if args.check:
                if not target.is_file():
                    stale_or_missing.append(name)
                    print(f"MISSING {name}: {target.relative_to(ROOT)}", flush=True)
                elif target.read_text(encoding="utf-8") != rendered:
                    stale_or_missing.append(name)
                    print(f"STALE   {name}: {target.relative_to(ROOT)}", flush=True)
                else:
                    ok_count += 1
                    print(f"OK      {name} ({len(payload['tools'])} tools)", flush=True)
            else:
                target.write_text(rendered, encoding="utf-8")
                ok_count += 1
                print(f"WROTE   {name} ({len(payload['tools'])} tools)", flush=True)
    finally:
        shutil.rmtree(scratch_dir, ignore_errors=True)

    version_note = f" (clio-kit=={args.clio_kit_version})" if args.clio_kit_version else ""
    print(
        f"\nSummary{version_note}: {ok_count} ok, {len(stale_or_missing)} stale/missing, "
        f"{len(skipped)} skipped.",
        flush=True,
    )
    if stale_or_missing:
        return 1
    if args.strict and skipped:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
