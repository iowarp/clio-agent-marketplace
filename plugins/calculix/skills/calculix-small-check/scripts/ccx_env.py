"""Where this skill keeps CalculiX: its own environment under the user's cache folder.

Imported by ``install_ccx.py``, ``run_ccx.py`` and ``ccx_estimate.py``; standard library only.
"""

from __future__ import annotations

import os
import shutil
import sys

NAME = "clio-calculix"


def cache_dir() -> str:
    """The per-user cache folder for this skill (never inside the plugin's folder)."""

    override = os.environ.get("CLIO_CALCULIX_HOME")
    if override:
        return override
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
        return os.path.join(base, NAME, "Cache")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Caches", NAME)
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(home, ".cache"), NAME)


def env_dir() -> str:
    return os.path.join(cache_dir(), "env")


def env_ccx() -> str:
    """Path the solver has inside this skill's environment (it may not exist yet)."""

    if sys.platform == "win32":
        return os.path.join(env_dir(), "Library", "bin", "ccx.exe")
    return os.path.join(env_dir(), "bin", "ccx")


def find_ccx(explicit: str | None = None) -> tuple[str | None, str]:
    """``(path, where it came from)``: the given one, this skill's own, or one on PATH."""

    if explicit:
        return (explicit, "given") if os.path.isfile(explicit) else (None, "given path not found")
    own = env_ccx()
    if os.path.isfile(own):
        return own, "this skill's environment"
    for name in ("ccx", "ccx_2.23", "ccx_2.22", "ccx_2.21"):
        found = shutil.which(name)
        if found:
            return found, "PATH"
    return None, "not installed"
