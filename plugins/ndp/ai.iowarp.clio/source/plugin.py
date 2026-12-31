"""The National Data Platform tools built into CLIO, claimed by the ndp plugin.

Discovery is credential-free and needs no MCP server. Endpoint operations follow a
search or a saved Endpoint; they are deferred (named in the prompt, loaded with
search_tools) so a session that never reaches an Endpoint does not carry them.
"""

from clio import Plugin, native_tool


class Ndp(Plugin):
    """Work with the National Data Platform (NDP) through CLIO's own NDP source: find
    organizations, datasets and resources (filtered by resource format, with each resource's
    own description), find data for a place and topic across organizations with coverage
    checked from each record or its own service, select the tiles of a multi-tile dataset that
    cover a region, attach and download the selected resources as workspace sources, query NDP
    Endpoints and publish results."""

    title = "National Data Platform"
    version = "3.2.3"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["ndp", "national-data-platform", "datasets", "catalog"]
    requires = ["connected-data", "geospatial"]
    tools = [
        # Discovery is listed (defer=False). A tool that declares nothing is deferred with
        # every other built-in (tools.defer_builtins); these were, and an agent given the ndp
        # connector used its MCP tools instead, reading the catalog anonymously into context.
        native_tool("connected_data_search_ndp", defer=False),
        native_tool("connected_data_ndp_organizations", defer=False),
        native_tool("connected_data_ndp_tiles_covering", defer=False),
        native_tool("connected_data_ndp_endpoint_connect", defer=True),
        native_tool("connected_data_ndp_endpoint_operations", defer=True),
        native_tool("connected_data_ndp_upload_artifact", defer=True),
        native_tool("connected_data_ndp_endpoint_request", defer=True),
    ]
