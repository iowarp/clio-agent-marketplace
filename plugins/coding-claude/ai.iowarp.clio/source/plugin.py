"""Claude Code as a peer, with the person's own installation and sign-in."""

from clio import Platform, Plugin

from .peer import ClaudeCodeAgent


class CodingClaude(Plugin):
    """Use Claude Code as an optional ACP peer with your installed Claude CLI, native sign-in
    and permission prompts."""

    title = "Claude Code (ACP)"
    version = "0.1.1"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["coding", "acp", "claude-code", "git"]
    platforms = [Platform.linux, Platform.darwin, Platform.windows]
    peers = [ClaudeCodeAgent]
