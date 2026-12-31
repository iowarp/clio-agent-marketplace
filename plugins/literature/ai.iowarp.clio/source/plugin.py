"""CLIO's built-in scholarly search and lookup (the in-process ``literature`` server)."""

from clio import Plugin, native_tool


class Literature(Plugin):
    """Find papers, preprints, reports and datasets across scholarly sources, and follow a
    work's references, citations and versions, with CLIO's built-in literature tools."""

    version = "1.0.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["literature", "papers", "citations", "research"]
    tools = [
        native_tool("literature_search"),
        native_tool("literature_lookup"),
    ]
