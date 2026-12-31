"""Native PDF viewing for models that accept PDF input."""

from clio import Plugin, native_tool


class Pdf(Plugin):
    """Read, review and produce PDF documents."""

    title = "PDF"
    version = "1.0.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["pdf", "documents"]
    requires = ["document-runtime"]
    tools = [
        native_tool("view_pdf"),
    ]
