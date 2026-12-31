"""The study log. Its tools are built into CLIO: entries are written through its task history."""

from clio import Plugin, native_tool

from .study_recorded import study_recorded


class ScienceLog(Plugin):
    """Record a study as it happens, from the question to the conclusion. The Science log shows
    what was run, which checks held, where results disagree and the evidence behind each claim.
    """

    version = "1.5.3"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["science", "study", "hypotheses", "provenance"]
    requires = ["delegation", "orchestration"]
    tools = [
        # The log's own tools stay listed whenever science-log is active; exports stay deferred.
        native_tool("log_entry", defer=False),
        native_tool("link", defer=False),
        native_tool("set_status", defer=False),
        native_tool("query_log", defer=False),
        native_tool("list_studies", defer=False),
        native_tool("export_measurements"),
    ]
    hooks = [study_recorded]
