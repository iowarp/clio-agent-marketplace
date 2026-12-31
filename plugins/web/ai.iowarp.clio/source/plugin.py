"""CLIO's built-in web search and page reading (the in-process ``web`` server)."""

from clio import Plugin, native_tool


class Web(Plugin):
    """Search the web through the person's hosted search sources and read pages as Markdown,
    with CLIO's built-in web tools."""

    title = "Web Search"
    version = "2.0.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["web", "search", "fetch"]
    tools = [
        native_tool("web_search"),
        native_tool("web_fetch"),
    ]
