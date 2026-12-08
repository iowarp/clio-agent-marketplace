"""Pin plugins/clio-relay to a released relay and bring relay's plugin files with it.

    python scripts/repin_clio_relay.py <relay version> <section> <changelog text> [--reviewed]

e.g. ``python scripts/repin_clio_relay.py 2.0.1 0.10.2 "Compute's Saved table."``

Relay's repository carries the plugin as ``plugin/``. Its files fall in two groups:

- Relay's own (``RELAY_OWNED``: the A2UI catalogs and instructions under
  ``ai.iowarp.clio/``) must match relay's tag byte for byte, because relay's server
  draws against them. They are copied from the tag, files relay dropped are
  removed, and every one is checked against the tag's git blob afterwards.
- The marketplace's own (the manifests, README, skills and ``server/``) are kept
  here. For each one relay also ships, the blob relay had when the marketplace
  last merged it is recorded in ``server/pyproject.toml`` under
  ``[tool.marketplace.relay-sync]``. When relay's blob at the tag differs, the
  script stops and names the files: merge relay's change into the marketplace's
  copy by hand, then run again with ``--reviewed`` to record the new blobs.

Any file in relay's ``plugin/`` that is in neither group also stops the script.
Then it points ``server/`` at the tag's wheel (checked against the release's
assets), runs ``uv lock``, bumps ``plugin.json``'s patch version, and adds a line
at the top of ``### Changed`` in the CHANGELOG's ``[section]``. It does not commit.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = "iowarp/clio-relay"
ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "clio-relay"
PYPROJECT = PLUGIN / "server" / "pyproject.toml"
RELAY_OWNED = ("ai.iowarp.clio/",)
MARKETPLACE_OWNED = ("plugin.json", "mcp.json", "README.md", "skills/", "server/")
SYNC_TABLE = "[tool.marketplace.relay-sync]"


def gh(*args: str) -> str:
    return subprocess.run(
        ["gh", *args], capture_output=True, text=True, check=True
    ).stdout


def owned(path: str, prefixes: tuple[str, ...]) -> bool:
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in prefixes)


def blob_sha(path: Path) -> str:
    return subprocess.run(
        ["git", "hash-object", "--no-filters", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def write_lf(path: Path, text: str) -> None:
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def relay_plugin_tree(tag: str) -> dict[str, str]:
    tree = json.loads(gh("api", f"repos/{REPO}/git/trees/{tag}?recursive=1"))
    if tree.get("truncated"):
        sys.exit(f"relay's tree at {tag} came back truncated")
    return {
        e["path"].removeprefix("plugin/"): e["sha"]
        for e in tree["tree"]
        if e["type"] == "blob" and e["path"].startswith("plugin/")
    }


def sync_files(tag: str, reviewed: bool) -> list[str]:
    relay = relay_plugin_tree(tag)
    stray = [
        p
        for p in relay
        if not owned(p, RELAY_OWNED) and not owned(p, MARKETPLACE_OWNED)
    ]
    if stray:
        sys.exit(
            f"relay's plugin/ at {tag} has files this script does not place: {stray}"
        )

    changed = []
    for path, sha in sorted(relay.items()):
        if not owned(path, RELAY_OWNED):
            continue
        target = PLUGIN / path
        if target.exists() and blob_sha(target) == sha:
            continue
        data = base64.b64decode(
            json.loads(gh("api", f"repos/{REPO}/git/blobs/{sha}"))["content"]
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        changed.append(path)
    for target in sorted(p for p in PLUGIN.rglob("*") if p.is_file()):
        path = target.relative_to(PLUGIN).as_posix()
        if owned(path, RELAY_OWNED) and path not in relay:
            target.unlink()
            changed.append(f"{path} (removed)")

    recorded = tomllib.loads(PYPROJECT.read_text("utf-8")).get("tool", {})
    recorded = recorded.get("marketplace", {}).get("relay-sync", {}).get("reviewed", {})
    shared = {p: s for p, s in relay.items() if owned(p, MARKETPLACE_OWNED)}
    moved = sorted(p for p, s in shared.items() if recorded.get(p) != s)
    if moved and not reviewed:
        sys.exit(
            f"relay changed files the marketplace keeps since they were last merged: {moved}. "
            f"Merge relay's change from {tag} into plugins/clio-relay by hand, then run again "
            "with --reviewed."
        )
    if moved:
        record_reviewed(tag, shared)

    mismatched = [
        p
        for p, s in relay.items()
        if owned(p, RELAY_OWNED)
        and (not (PLUGIN / p).exists() or blob_sha(PLUGIN / p) != s)
    ]
    extra = [
        p.relative_to(PLUGIN).as_posix()
        for p in PLUGIN.rglob("*")
        if p.is_file()
        and owned(p.relative_to(PLUGIN).as_posix(), RELAY_OWNED)
        and p.relative_to(PLUGIN).as_posix() not in relay
    ]
    if mismatched or extra:
        sys.exit(f"still differs from relay {tag}: {mismatched + extra}")
    return changed


def record_reviewed(tag: str, shared: dict[str, str]) -> None:
    text = PYPROJECT.read_text("utf-8").replace("\r\n", "\n")
    start = text.find(SYNC_TABLE)
    if start != -1:
        text = text[:start].rstrip("\n") + "\n"
    lines = [
        "",
        SYNC_TABLE,
        "# Relay's blobs of the plugin files the marketplace keeps, as last merged here",
        "# (scripts/repin_clio_relay.py stops when relay's differ).",
        f'tag = "{tag}"',
        "",
        f"{SYNC_TABLE[:-1]}.reviewed]",
        *(f'"{p}" = "{s}"' for p, s in sorted(shared.items())),
        "",
    ]
    write_lf(PYPROJECT, text + "\n".join(lines))


def pin(version: str, tag: str) -> None:
    wheel = f"clio_relay-{version}-py3-none-any.whl"
    release = json.loads(
        gh("release", "view", tag, "-R", REPO, "--json", "assets,isDraft")
    )
    if release["isDraft"] or wheel not in [a["name"] for a in release["assets"]]:
        sys.exit(f"relay {tag} is a draft or has no {wheel}")
    url = f"https://github.com/{REPO}/releases/download/{tag}/{wheel}"
    text = PYPROJECT.read_text("utf-8")
    pattern = re.compile(
        rf"https://github\.com/{REPO}/releases/download/v[^/]+/clio_relay-[^\"]+\.whl"
    )
    if len(pattern.findall(text)) != 1:
        sys.exit("server/pyproject.toml should name exactly one relay wheel")
    write_lf(PYPROJECT, pattern.sub(url, text))
    subprocess.run(["uv", "lock", "--project", str(PYPROJECT.parent)], check=True)
    lock = PYPROJECT.parent / "uv.lock"
    write_lf(lock, lock.read_text("utf-8"))


def bump_and_log(version: str, section: str, summary: str) -> str:
    manifest = PLUGIN / "plugin.json"
    text = manifest.read_text("utf-8")
    m = re.search(r'"version": "(\d+)\.(\d+)\.(\d+)"', text)
    if not m:
        sys.exit("plugin.json has no version")
    new = f"{m[1]}.{m[2]}.{int(m[3]) + 1}"
    write_lf(manifest, text[: m.start()] + f'"version": "{new}"' + text[m.end() :])

    changelog = ROOT / "CHANGELOG.md"
    log = changelog.read_text("utf-8").replace("\r\n", "\n")
    start = log.index(f"## [{section}]")
    end = log.find("\n## [", start + 1)
    heading = "### Changed\n\n"
    at = log.find(heading, start)
    if at == -1 or (end != -1 and at > end):
        sys.exit(f"CHANGELOG [{section}] has no ### Changed")
    at += len(heading)
    entry = f"- clio-relay {new}: server: relay {version}. {summary}\n"
    write_lf(changelog, log[:at] + entry + log[at:])
    return new


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--reviewed"]
    if len(args) != 3:
        sys.exit(__doc__)
    version, section, summary = args
    tag = f"v{version}"
    changed = sync_files(tag, "--reviewed" in sys.argv)
    pin(version, tag)
    new = bump_and_log(version, section, summary)
    print(
        f"clio-relay {new} pins relay {version}; relay's files placed: {changed or 'none changed'}"
    )


if __name__ == "__main__":
    main()
