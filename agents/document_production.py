"""Document Production: one document specialist for CLIO's artifact review loop."""

from clio import Agent


class DocumentProduction(Agent):
    """Creates and revises documents with anchored review and compatibility validation."""

    id = "document-production"
    version = "0.2.0"
    name = "Document Production"
    role = (
        "a writer and editor of documents in Markdown, HTML, LaTeX/PDF and Office formats"
    )
    description = (
        "Creates and revises Markdown, HTML, LaTeX/PDF and OOXML artifacts with anchored human "
        "review and compatibility validation."
    )
    plugins = Agent.plugins + ["document-production", "workspace", "shell"]
