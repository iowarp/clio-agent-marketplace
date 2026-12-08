CLIO Marketplace 0.10.2 gives the `clio-relay` plugin (1.6.286) relay 2.0.1's Compute page in full.

### Compute's Saved table
An agent on clio-schemas 0.9.1 draws the Compute page's Saved table again. 0.10.1 moved the server to relay 2.0.1 but kept 2.0.0's A2UI catalog, so the agent refused the table ("'cells' was unexpected"). The catalog and instructions under `ai.iowarp.clio/` are now relay 2.0.1's, byte for byte.

### What the agent knows about relay
The `use-relay` skill now says that `exec_read` reads a node's state (lscpu, free, uptime, numactl, numastat, ip, ss, /proc and /sys). It also says that `install` on a new site sets the site's root up first and is then called again for the software, and that a stale pinned digest is refused with the current one named.

### Re-pinning relay
`scripts/repin_clio_relay.py` re-pins the plugin to a relay release. It copies relay's own files from the tag and checks them against it. It stops when relay changed a file the marketplace keeps, so a re-pin can no longer leave relay's files behind.

The server is unchanged at relay 2.0.1. See the [CHANGELOG](CHANGELOG.md).
