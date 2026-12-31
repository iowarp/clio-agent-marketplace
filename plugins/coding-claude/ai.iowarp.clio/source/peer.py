"""Opt-in native Claude Code peer, independent of CLIO's model providers."""

from clio import AcpExternalAgent, PeerWorkspace


class ClaudeCodeAgent(AcpExternalAgent):
    id = "claude-code"
    title = "Claude Code (ACP)"
    description = (
        "Delegate repository changes to the locally installed Claude Code CLI "
        "in an isolated Git worktree using its own sign-in and approval prompts."
    )
    launcher = {"module": "launchers/claude.py", "attr": "ClaudeLauncher"}
    workspace_mode = PeerWorkspace.worktree
    subagent = "claude-code"
