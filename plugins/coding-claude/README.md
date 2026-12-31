# Claude Code (optional ACP peer)

Add `coding-claude` to a parent with `delegation` to make `claude-code`
available to `spawn_agent_task`. No shipped agent or pack selects it. This
does not add an agent type, change the Code view or select a model provider.
It works independently of `coding` and can coexist with it.

Install and sign in to the native `claude` CLI separately. Put it and an ACP
adapter on `PATH`. The [launcher](ai.iowarp.clio/source/launchers/claude.py) prefers
[`claude-agent-acp`](https://github.com/agentclientprotocol/claude-agent-acp)
and also accepts `claude-code-acp`. Missing either the CLI or an adapter makes
the peer unavailable. Discovery neither installs software nor starts a login.

The [peer](ai.iowarp.clio/source/peer.py) runs the adapter in an isolated
Git worktree, pointing `CLAUDE_CODE_EXECUTABLE` at the local CLI. It uses the
CLI's own sign-in under `~/.claude`, not CLIO's vault, model proxy, MCP bridge
or environment tokens. CLIO requests the adapter's `default` (manual) mode
before prompting and relays permission requests. Removing the plugin does not
delete the CLI's sign-in or change the `coder` role.
