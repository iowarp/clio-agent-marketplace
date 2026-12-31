"""LaTeX builds, implemented by CLIO: build a paper, read its outline, map PDF and source."""

from clio import Plugin, Runtime, native_tool


class Latex(Plugin):
    """Author LaTeX papers from venue templates, and build them to PDF with diagnostics and
    venue checks."""

    title = "LaTeX"
    version = "1.2.6"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["acm", "documents", "ieee", "latex", "pdf", "templates"]
    requires = ["document-runtime"]
    runtimes = [Runtime.tectonic]
    tools = [
        native_tool("latex_build"),
        native_tool("latex_outline"),
        native_tool("latex_locate"),
    ]
