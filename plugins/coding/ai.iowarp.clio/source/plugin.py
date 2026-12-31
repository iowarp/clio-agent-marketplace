"""The Code view and the optional coder role: both use the same installed peer."""

from clio import Platform, Plugin

from .peer import ClioCoder


class Coding(Plugin):
    """Work in an isolated Git checkout with the installed clio-coder from the Code view or
    delegate to coder using CLIO's sign-in and model catalog."""

    title = "Coding Agent (clio-coder)"
    version = "0.1.1"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["coding", "acp", "clio-coder", "fx", "git"]
    platforms = [Platform.linux, Platform.darwin, Platform.windows]
    peers = [ClioCoder]
