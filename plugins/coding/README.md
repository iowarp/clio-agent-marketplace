# Coding (`clio-coder`)

Open **Code** on a Git repository to work directly with the installed
`clio-coder acp`. No parent agent, delegation tools or Claude installation are
needed. [ClioCoder](ai.iowarp.clio/peers/clio_coder.py) is the only peer that
claims this view. If it is unavailable, Code does not switch to another peer.

Sign in once in CLIO. Its first-party coding engine, `clio-coder`, uses that
vault sign-in to call the session's selected provider directly, without a
loopback model proxy. This requires the matching CLIO runtime and installed
engine. Other ACP plugins do not gain access to the sign-in.

The trusted plugin loads `clio_coder.launcher:CoderLauncher` on demand. It checks
the installed executable and platform prerequisites; a separate `fx` binary is
not a substitute. CLIO still provides the MCP bridge and handles approval
requests. The peer's ACP configuration options appear in External Agent Settings.

For delegation, add `coding` to a parent that has `delegation`. When `coder`
is available, use the existing `spawn_agent_task` tool with `agent="coder"`.
The same peer accepts a `clio.CodeTask` with a task, constraints and acceptance
commands. Check the `clio.CodeReport` status, session link, changed files and
recorded commands before claiming success. Each task works in an isolated Git
worktree, not on uncommitted edits in the original checkout.

Removing `coding` from the parent removes its `coder` role, not direct Code
access. Removing the plugin itself makes the peer unavailable for new sessions.
