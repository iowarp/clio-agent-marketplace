"""The study log's tools, built into CLIO: entries are written through its task history."""

from clio import native_tool

# Core study-log tools stay listed directly whenever science-log is active; exports stay deferred.
log_entry = native_tool("log_entry", defer=False)
link = native_tool("link", defer=False)
set_status = native_tool("set_status", defer=False)
query_log = native_tool("query_log", defer=False)
list_studies = native_tool("list_studies", defer=False)
export_measurements = native_tool("export_measurements")
