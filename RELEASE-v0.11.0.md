CLIO Marketplace 0.11.0 gives every plugin and tool a readable name, lists each MCP plugin's tools up front, and lets CLIO hold back an update it cannot run yet.

### Plugins and tools with readable names
Every plugin manifest now carries a display title, and the MCP servers kept in this repository declare a human title for each tool. CLIO shows these names on the plugin and tool pages instead of raw identifiers.

### Each MCP plugin lists its tools
The owned MCP plugins and the clio-kit 2.14.0 plugins ship a `tools.json` that lists their tools, so CLIO can show what a plugin offers before its server starts.

### Updates CLIO can follow safely
The marketplace declares the oldest CLIO it supports (`min_clio_version`, now 0.9.7). A CLIO older than that keeps its last compatible marketplace revision instead of loading plugins it cannot run.

### Changed
The `run_code` tool is now `run_python` in every plugin's prompts and skills, matching CLIO 0.9.7.4. The `connect-data` skill signs in through the connect card. wtfp is re-pinned to 0.9.1 with tool titles, and the clio-relay re-pin script expects relay to ship only its own catalog files.

See the [CHANGELOG](CHANGELOG.md).
