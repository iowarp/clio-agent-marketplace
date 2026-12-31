"""The Code view and the optional coder role use the same installed peer."""

from clio import AcpExternalAgent, CodeReport, CodeTask, PeerWorkspace


class ClioCoder(AcpExternalAgent):
    id = "clio-coder"
    title = "CLIO Coder"
    description = (
        "Implement repository changes in an isolated Git worktree and report "
        "the changed files and verification commands."
    )
    command = "clio-coder"
    args = ("acp",)
    launcher = {"module": "clio_coder.launcher", "attr": "CoderLauncher"}
    profile = "clio-coder"
    mcp_bridge = True
    workspace_mode = PeerWorkspace.worktree
    surfaces = ("code",)
    subagent = "coder"
    task_type = CodeTask
    report_type = CodeReport
