"""The browser's tools, built into CLIO: reached from run_python scripts through the binding."""

from clio import Plugin, Runtime, native_tool


class Browser(Plugin):
    """A web browser the agent drives from Python in run_python and the person sees live: pages
    shared with the person, sites granted per host, sign-ins kept in the profile."""

    version = "1.1.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["browser", "web", "pages", "playwright", "run_python"]
    runtimes = [Runtime.chromium]
    tools = [
        native_tool("browser_open", callers="code"),
        native_tool("browser_pages", callers="code"),
        native_tool("browser_close", callers="code"),
        native_tool("browser_navigate", callers="code"),
        native_tool("browser_snapshot", callers="code"),
        native_tool("browser_read", callers="code"),
        native_tool("browser_act", callers="code"),
        native_tool("browser_wait", callers="code"),
        native_tool("browser_screenshot", callers="code"),
        # A page script runs with the page's origin and the person's sign-ins, so it asks.
        native_tool("browser_evaluate", callers="code", permission="ask"),
    ]
