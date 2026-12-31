"""Workspace file tools: read, list, search, write and edit files, commit, view images."""

from clio import Plugin, Runtime, native_tool


class Workspace(Plugin):
    """Read, search and edit files in the session workspace, record changes in git, and view
    images."""

    title = "Workspace Files"
    version = "1.2.4"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["files", "workspace"]
    runtimes = [Runtime.ripgrep]
    tools = [
        native_tool("fs_read_file"),
        native_tool("fs_list_directory"),
        native_tool("fs_search_text"),
        native_tool("fs_glob"),
        native_tool("fs_write_file"),
        native_tool("fs_edit_file"),
        native_tool("fs_git_commit"),
        native_tool("view_image"),
    ]
