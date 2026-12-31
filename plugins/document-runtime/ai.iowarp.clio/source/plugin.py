"""Managed document runtime preparation and bounded document inspection."""

from clio import Plugin, Runtime, native_tool


class DocumentRuntime(Plugin):
    """CLIO's managed document toolchain: converters, fonts and bounded document inspection."""

    version = "1.0.4"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["documents", "runtime"]
    requires = ["shell"]
    runtimes = [Runtime.documents]
    tools = [
        native_tool("prepare_document_runtime"),
        native_tool("prepare_document"),
    ]
