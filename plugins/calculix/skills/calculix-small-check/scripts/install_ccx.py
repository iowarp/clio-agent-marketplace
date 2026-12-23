"""Install CalculiX's solver (``ccx``) from conda-forge into this skill's own environment.

    python install_ccx.py [--check] [--package calculix] [--micromamba PATH]

The environment lives under the user's cache folder (``ccx_env.cache_dir()``,
or ``CLIO_CALCULIX_HOME``), never inside the plugin. It is made with
micromamba: one found on PATH, or one this script downloads into the same
cache folder. Only the solver is installed; CalculiX's own pre-processor is
not. Standard library only, so plain ``python`` runs it.

Prints JSON: where ``ccx`` is and its version, or what stopped the install.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ccx_env  # noqa: E402

MICROMAMBA_URL = "https://micro.mamba.pm/api/micromamba/%s/latest"


def conda_platform() -> str | None:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("linux"):
        return "linux-aarch64" if arm else "linux-64"
    if sys.platform == "darwin":
        return "osx-arm64" if arm else "osx-64"
    if sys.platform == "win32":
        return "win-64"
    return None


def ccx_version(ccx: str) -> str | None:
    try:
        done = subprocess.run([ccx, "-v"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    for line in (done.stdout + done.stderr).splitlines():
        if "Version" in line:
            return line.strip().split()[-1]
    return None


def get_micromamba(explicit: str | None) -> str:
    """A micromamba to use: the given one, one on PATH, or a download into the cache."""

    if explicit:
        return explicit
    found = shutil.which("micromamba")
    if found:
        return found
    name = "micromamba.exe" if sys.platform == "win32" else "micromamba"
    target = os.path.join(ccx_env.cache_dir(), "bin", name)
    if os.path.isfile(target):
        return target
    plat = conda_platform()
    if plat is None:
        raise RuntimeError("no micromamba build for %s" % sys.platform)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    member = "Library/bin/micromamba.exe" if sys.platform == "win32" else "bin/micromamba"
    with tempfile.TemporaryDirectory() as scratch:
        archive = os.path.join(scratch, "micromamba.tar.bz2")
        with urllib.request.urlopen(MICROMAMBA_URL % plat, timeout=120) as response:  # noqa: S310
            with open(archive, "wb") as handle:
                shutil.copyfileobj(response, handle)
        with tarfile.open(archive, "r:bz2") as tar:
            source = tar.extractfile(member)
            if source is None:
                raise RuntimeError("the micromamba archive has no %s" % member)
            with open(target, "wb") as handle:
                shutil.copyfileobj(source, handle)
    os.chmod(target, 0o755)
    return target


def install(package: str = "calculix", micromamba: str | None = None) -> dict:
    started = time.perf_counter()
    tool = get_micromamba(micromamba)
    env = dict(os.environ, MAMBA_ROOT_PREFIX=os.path.join(ccx_env.cache_dir(), "micromamba-root"))
    command = [tool, "create", "-y", "-q", "-p", ccx_env.env_dir(), "-c", "conda-forge", package]
    done = subprocess.run(command, capture_output=True, text=True, env=env)
    ccx = ccx_env.env_ccx()
    if done.returncode != 0 or not os.path.isfile(ccx):
        return {
            "installed": False,
            "command": " ".join(command),
            "detail": (done.stderr or done.stdout)[-2000:],
        }
    return {
        "installed": True,
        "ccx": ccx,
        "version": ccx_version(ccx),
        "environment": ccx_env.env_dir(),
        "micromamba": tool,
        "seconds": round(time.perf_counter() - started, 1),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="report only; install nothing")
    parser.add_argument("--package", default="calculix", help="conda-forge spec, e.g. calculix=2.23")
    parser.add_argument("--micromamba", help="a micromamba (or mamba/conda) executable to use")
    args = parser.parse_args(argv)
    ccx, origin = ccx_env.find_ccx()
    if ccx:
        report = {"installed": True, "ccx": ccx, "from": origin, "version": ccx_version(ccx)}
    elif args.check:
        report = {"installed": False, "would_install_to": ccx_env.env_dir()}
    else:
        try:
            report = install(args.package, args.micromamba)
        except (OSError, RuntimeError) as error:
            report = {"installed": False, "detail": str(error)}
    print(json.dumps(report, indent=2))
    return 0 if report["installed"] or args.check else 1


if __name__ == "__main__":
    sys.exit(main())
