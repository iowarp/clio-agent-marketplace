"""Launch an installed ACP adapter with the user's native Claude Code sign-in."""

import os
import shutil
from pathlib import Path

_ENV_KEYS = {
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "HOME",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "USER",
    "USERNAME",
    "SHELL",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TERM",
    "TMP",
    "TEMP",
    "TMPDIR",
}


class ClaudeLauncher:
    """Native paths need no translation or disposable login state."""

    def check_availability(self) -> dict:
        cli = shutil.which("claude")
        if not cli:
            return {
                "available": False,
                "reason": "claude_cli_not_found",
                "message": "Claude Code CLI (claude) is not on PATH.",
                "fix": "Install Claude Code and sign in with the CLI.",
            }
        adapter = shutil.which("claude-agent-acp") or shutil.which("claude-code-acp")
        if not adapter:
            return {
                "available": False,
                "reason": "claude_adapter_not_found",
                "message": "Neither claude-agent-acp nor claude-code-acp is on PATH.",
                "fix": "Install @agentclientprotocol/claude-agent-acp.",
            }
        return {
            "available": True,
            "details": {
                "binary": os.path.abspath(adapter),
                "cli": os.path.abspath(cli),
                "requires_host_fence": True,
            },
        }

    def prepare_launch(self, *, cwd: str, **kwargs: object) -> dict:
        status = self.check_availability()
        if not status["available"]:
            raise FileNotFoundError(status["message"])
        binaries = status["details"]
        env = {k: v for k, v in os.environ.items() if k.upper() in _ENV_KEYS}
        env["CLAUDE_CODE_EXECUTABLE"] = binaries["cli"]
        # Claude writes its own sessions here. Never copy or read login material.
        config = Path.home() / ".claude"
        return {
            "argv": [binaries["binary"]],
            "cwd": cwd,
            "agent_cwd": cwd,
            "env": env,
            "extra_write_roots": [str(config)] if config.is_dir() else [],
            "metadata": {"inherit_env": False, "ask_mode": "default"},
        }

    def map_path_to_agent(self, host_path: str, **kwargs: object) -> str:
        return host_path

    def map_path_from_agent(self, agent_path: str, **kwargs: object) -> str:
        return agent_path

    def cleanup_session(self, session_id: str, **kwargs: object) -> None:
        """The adapter owns its native session history and credentials."""
