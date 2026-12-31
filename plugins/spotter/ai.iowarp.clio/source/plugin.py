"""SPOTTER review tools: what the watched session did, and what its answers attended to."""

from clio import Plugin, native_tool


class Spotter(Plugin):
    """SPOTTER's forensic watcher: provider-aware execution and artifact lineage across
    Flowcept, CMF and CLIO's native journal, captured-attention inspection, and skills for
    investigating and alerting on unexplained deviations in a watched CLIO session."""

    title = "SPOTTER"
    version = "0.5.5"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["provenance", "forensics", "lineage", "attention"]
    tools = [
        # The watched session's requests, answers, tool calls, writes and model calls since a cursor.
        native_tool("review_activity"),
        # Labelled sources and hottest excerpts behind an answer (all of it, or a quoted passage).
        native_tool("attention_sources"),
    ]
