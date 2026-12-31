"""Weather and climate: CLIO's own forecast lookup, and clio-kit's weather server."""

from clio import McpServer, Plugin, Setting, native_tool


class Weather(Plugin):
    """Weather and climate science: forecasts for a place, ensemble probabilities, reanalysis
    thresholds and extremes, atmospheric rivers and cyclone tracks, cross-sections and
    soundings with a skew-T chart, forecast scores, AI forecasts with their checkpoint
    licences, and climate-model evaluation, through clio-kit's weather server and ECMWF's own
    weather skills (Apache-2.0, vendored unchanged)."""

    title = "Weather and Climate"
    version = "2.1.4"
    author = "IoWarp Team"
    license = "BSD-3-Clause AND Apache-2.0"
    keywords = ["weather", "climate", "forecast", "ensemble", "era5", "ecmwf"]
    tools = [
        native_tool("get_weather_forecast"),
    ]
    mcp = [
        McpServer.stdio(
            "weather",
            "clio-kit",
            ["mcp-server", "weather"],
            env={
                "TEMPESTEXTREMES_BIN": "${TEMPESTEXTREMES_BIN}",
                "WEATHER_MCP_WORKER_ENVS": "${WEATHER_MCP_WORKER_ENVS}",
            },
            optional=True,
        )
    ]
    settings = [
        Setting(
            "TEMPESTEXTREMES_BIN",
            "TempestExtremes folder",
            "",
            description="The folder with the TempestExtremes programs, where they are not on the "
            "search path.",
        ),
        Setting(
            "WEATHER_MCP_WORKER_ENVS",
            "AI forecast folder",
            "",
            description="Where the large environment of the AI forecast models is kept. Empty: the "
            "temp folder.",
        ),
    ]
