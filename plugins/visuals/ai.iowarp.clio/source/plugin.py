"""A2UI surface producers, capture and dashboard publishing."""

from clio import Plugin, native_tool


class Visuals(Plugin):
    """Interactive analysis, dashboards, diagrams, 3D geometry for the mesh viewport
    (geometry-to-glb), finite-element meshes with their load case and results (fe-mesh-view)
    and rendered visual review in CLIO's side panel."""

    title = "Interactive Visuals"
    version = "1.3.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["a2ui", "visuals", "dashboards", "diagrams", "3d"]
    tools = [
        # Building a surface is listed; inspecting, capturing, deleting and publishing one are
        # deferred: named in the prompt and loaded with search_tools when a surface exists.
        # defer=False is needed: a tool that declares nothing is deferred with every other
        # built-in (tools.defer_builtins), and then neither it nor the guidance gated on it
        # reaches the agent, which falls back to static images.
        native_tool("create_a2ui_surface", defer=False),
        native_tool("update_a2ui_components", defer=False),
        native_tool("update_a2ui_data_model", defer=False),
        native_tool("delete_a2ui_surface", defer=True),
        native_tool("inspect_a2ui_surface", defer=True),
        native_tool("capture_a2ui_surface", defer=True),
        native_tool("publish_dashboard_report", defer=True),
    ]
