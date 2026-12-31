"""One isolated CLIO home with this checkout installed as the default ``clio`` marketplace,
the way a person's first start installs it. Set before clio_agent is imported."""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOME = Path(tempfile.mkdtemp(prefix="clio-home-", dir=os.environ.get("RUNNER_TEMP")))
# After the session, however it ends: a server a test started may still use it until then.
atexit.register(shutil.rmtree, HOME, ignore_errors=True)

for key in list(os.environ):
    if key.startswith(("CLIO_AGENT_", "CLIO_PLUGIN", "CLIO_DEFAULT_MARKETPLACE")):
        del os.environ[key]
os.environ.update(
    {
        "CLIO_AGENT_HOME": str(HOME / "home"),
        "CLIO_PLUGIN_STORE": str(HOME / "plugins"),
        "CLIO_DEFAULT_MARKETPLACE": str(ROOT),
        "CLIO_SECRET_STORE": "memory",
        "FASTMCP_SHOW_CLI_BANNER": "false",
    }
)


@pytest.fixture(scope="session")
def installed() -> tuple[Any, dict[str, Any]]:
    """``(PluginService, install summary)`` after the default-marketplace install."""

    from clio_agent.plugins.service import PluginService

    service = PluginService()
    summary = service.ensure_default_marketplace()
    assert summary is not None, "the default marketplace was not installed"
    # What the person gives where CLIO shows the plugin; no server reads CLIO's environment.
    from clio_agent.plugins.plugin_secrets import set_plugin_secret

    set_plugin_secret("clio", "hidden-law-bench", "BENCH_SECRET_SEED", "marketplace-ci")
    set_plugin_secret("clio", "wordle-demo", "WORDLE_SECRET_SEED", "marketplace-ci")
    return service, summary


@pytest.fixture(scope="session")
def records(installed: tuple[Any, dict[str, Any]]) -> dict[str, Any]:
    service, _ = installed
    return {
        r.id: r for r in service.store.installed_records() if r.marketplace == "clio"
    }
