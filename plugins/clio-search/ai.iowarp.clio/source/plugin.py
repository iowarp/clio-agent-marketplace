"""Read-only search over the connected service's conversations and workspace files."""

from clio import Plugin, native_tool


class ClioSearch(Plugin):
    """Search and read the connected CLIO service's conversations, message passages and
    workspace files, with real navigable source links."""

    title = "CLIO Search"
    version = "0.2.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["search", "conversations", "workspace"]
    tools = [
        native_tool("clio_search"),
        native_tool("clio_search_read"),
    ]
