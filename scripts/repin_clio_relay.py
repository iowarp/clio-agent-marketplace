"""Pin plugins/clio-relay to a released relay and bring relay's plugin files with it.

    python scripts/repin_clio_relay.py <relay version> <section> <changelog text> [--reviewed]
    python scripts/repin_clio_relay.py --check <relay ref>

e.g. ``python scripts/repin_clio_relay.py 2.0.1 0.10.2 "Compute's Saved table."``

Relay's repository carries ``plugin/`` with only the files relay owns; the
marketplace's ``plugins/clio-relay/`` holds the only copies of the rest.

- Relay's own (``RELAY_OWNED``: the A2UI catalogs and instructions under
  ``ai.iowarp.clio/``) must match relay's tag byte for byte, because relay's server
  draws against them. They are copied from the tag, files relay dropped are
  removed, and every one is checked against the tag's git blob afterwards.
- ``plugin/README.md`` is relay's note that the marketplace owns the rest. It is
  neither copied nor compared.
- The marketplace's own (the manifests, README, skills and ``server/``) are kept
  here, and relay not shipping them is expected. Should relay ship one again, the
  script stops and names it: merge relay's change into the marketplace's copy by
  hand, then run again with ``--reviewed``, which records relay's blob under
  ``[tool.marketplace.relay-sync.reviewed]`` in ``server/pyproject.toml`` so the
  next run stops only if it changes again.

Any other file in relay's ``plugin/`` also stops the script. Then it points
``server/`` at the tag's wheel (checked against the release's assets), runs
``uv lock``, bumps ``plugin.json``'s patch version, and adds a line at the top of
``### Changed`` in the CHANGELOG's ``[section]``. It does not commit.

``--check <ref>`` writes nothing: it compares relay's ``plugin/`` at any ref
(a tag, branch or sha) with ``plugins/clio-relay`` and exits non-zero on a
difference.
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
RELAY_NOTE = ("README.md",)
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


def relay_plugin_tree(ref: str) -> dict[str, str]:
    tree = json.loads(gh("api", f"repos/{REPO}/git/trees/{ref}?recursive=1"))
    if tree.get("truncated"):
        sys.exit(f"relay's tree at {ref} came back truncated")
    return {
        e["path"].removeprefix("plugin/"): e["sha"]
        for e in tree["tree"]
        if e["type"] == "blob" and e["path"].startswith("plugin/")
    }


def local_relay_owned() -> dict[str, str]:
    return {
        path: blob_sha(target)
        for target in sorted(PLUGIN.rglob("*"))
        if target.is_file()
        and owned(path := target.relative_to(PLUGIN).as_posix(), RELAY_OWNED)
    }


def compare(ref: str) -> tuple[dict[str, str], dict[str, str], list[str], list[str]]:
    """Relay's own files at ``ref``, the marketplace's files relay ships, strays, moved."""
    relay = relay_plugin_tree(ref)
    mine = {p: s for p, s in relay.items() if owned(p, RELAY_OWNED)}
    shipped = {
        p: s
        for p, s in relay.items()
        if owned(p, MARKETPLACE_OWNED) and not owned(p, RELAY_NOTE)
    }
    stray = sorted(set(relay) - set(mine) - set(shipped) - set(RELAY_NOTE))
    moved = sorted(p for p, s in shipped.items() if recorded_reviewed().get(p) != s)
    return mine, shipped, stray, moved


def differing(mine: dict[str, str]) -> list[str]:
    local = local_relay_owned()
    return sorted(p for p in set(mine) | set(local) if mine.get(p) != local.get(p))


def recorded_reviewed() -> dict[str, str]:
    table = tomllib.loads(PYPROJECT.read_text("utf-8")).get("tool", {})
    return table.get("marketplace", {}).get("relay-sync", {}).get("reviewed", {})


def check(ref: str) -> None:
    mine, _, stray, moved = compare(ref)
    diff = differing(mine)
    print(f"relay {ref}: {len(mine)} relay-owned files; differ: {diff or 'none'}")
    print(f"marketplace-kept files relay ships and changed: {moved or 'none'}")
    print(f"files no rule places: {stray or 'none'}")
    if diff or moved or stray:
        sys.exit(1)


def sync_files(tag: str, reviewed: bool) -> list[str]:
    mine, shipped, stray, moved = compare(tag)
    if stray:
        sys.exit(
            f"relay's plugin/ at {tag} has files this script does not place: {stray}"
        )
    if moved and not reviewed:
        sys.exit(
            f"relay ships files the marketplace keeps, changed since last merged: {moved}. "
            f"Merge relay's change from {tag} into plugins/clio-relay by hand, then run "
            "again with --reviewed."
        )

    changed = []
    for path in differing(mine):
        target = PLUGIN / path
        if path not in mine:
            target.unlink()
            changed.append(f"{path} (removed)")
            continue
        blob = json.loads(gh("api", f"repos/{REPO}/git/blobs/{mine[path]}"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(blob["content"]))
        changed.append(path)
    if left := differing(mine):
        sys.exit(f"still differs from relay {tag}: {left}")
    record_sync(tag, shipped)
    return changed


def record_sync(tag: str, shipped: dict[str, str]) -> None:
    text = PYPROJECT.read_text("utf-8").replace("\r\n", "\n")
    start = text.find(SYNC_TABLE)
    if start != -1:
        text = text[:start].rstrip("\n") + "\n"
    lines = [
        "",
        SYNC_TABLE,
        "# The relay tag whose plugin/ files plugins/clio-relay last took",
        "# (scripts/repin_clio_relay.py).",
        f'tag = "{tag}"',
        "",
    ]
    if shipped:
        lines[-1:] = [
            "",
            "# Relay's blobs of files the marketplace keeps that relay ships again,",
            "# as last merged here; the script stops when relay's differ.",
            f"{SYNC_TABLE[:-1]}.reviewed]",
            *(f'"{p}" = "{s}"' for p, s in sorted(shipped.items())),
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
    if sys.argv[1:2] == ["--check"] and len(sys.argv) == 3:
        check(sys.argv[2])
        return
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
