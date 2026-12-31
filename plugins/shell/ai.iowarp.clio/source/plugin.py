"""The workspace shell and the managed execution runtime inventory."""

from clio import Plugin, Runtime, native_tool


class Shell(Plugin):
    """A shell in the session workspace, with CLIO's managed execution runtime."""

    version = "1.0.3"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["shell", "execution"]
    runtimes = [Runtime.github_cli]
    tools = [
        native_tool("shell_bash"),
        native_tool("prepare_execution_runtime"),
    ]
