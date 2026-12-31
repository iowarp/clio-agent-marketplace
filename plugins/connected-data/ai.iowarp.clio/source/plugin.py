"""Connected data sources and knowledge stores.

The National Data Platform's own tools belong to the ndp plugin.
"""

from clio import Plugin, native_tool


class ConnectedData(Plugin):
    """Connect research data sources (folders, GitHub, Google Drive, Globus, NDP selections)
    and knowledge stores. National Data Platform discovery and Endpoint work come from the ndp
    plugin."""

    version = "2.1.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["data", "sources", "knowledge"]
    tools = [
        # Attaching and reading a source is listed (defer=False): it is how data from a
        # catalog reaches the workspace instead of the context. Indexing, writing and the
        # knowledge-store tools are deferred until a session needs them.
        native_tool("connected_data_status", defer=False),
        native_tool("connected_data_connect", defer=False),
        native_tool("connected_data_open", defer=False),
        native_tool("connected_data_download", defer=False),
        native_tool("connected_data_release", defer=False),
        native_tool("connected_data_index", defer=True),
        native_tool("connected_data_write", defer=True),
        native_tool("knowledge_open", defer=True),
        native_tool("knowledge_search", defer=True),
        native_tool("knowledge_related", defer=True),
        native_tool("knowledge_create", defer=True),
        native_tool("knowledge_edit", defer=True),
    ]
