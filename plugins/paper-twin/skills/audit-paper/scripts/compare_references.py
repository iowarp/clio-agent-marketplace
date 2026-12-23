# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Compare the entries of a reference list with the published records found for them.

The script reads nothing from the network. The agent collects, for each entry,
the records the literature tools returned for it (a lookup by the identifier the
entry prints, or a search by its title), and this script decides each entry::

    uv run --no-project SCRIPT --entries ENTRIES.json --records RECORDS.json \
        --fields title,authors,year,venue --out RESULT.json

``ENTRIES.json`` is a list of objects with ``n`` (the entry's number or label),
and whichever of ``title``, ``authors`` (a list of names as printed), ``year``,
``venue``, ``doi`` and ``arxiv`` the entry prints. ``RECORDS.json`` maps each
``n`` to the list of records found for it, each with ``title``, ``ids``,
``authors``, ``year`` and ``venue`` as the literature tools return them.

A record is the entry's work when it agrees with the entry on an identifier,
on the title, or on the first author, the year and the venue together. Each
entry then gets one status:

- ``matching``: a record is the entry's work and agrees on every field in ``--fields``
  that both the entry and the record carry;
- ``differences``: a record is the entry's work and ``differs`` names the fields that
  do not agree, with both values;
- ``no matching work``: none of the records is the entry's work.

How fields are compared: titles and venues without case, accents or punctuation;
a venue also agrees with its abbreviation, word by word (a word agrees with a
word it begins); authors by the first author's family name; years exactly.
``--fields`` says which fields decide ``matching``; the others are still reported.
The result's ``pass`` is true when every entry is ``matching``, and
``by_entry.<n>.matching`` is each entry's own verdict. Exit status: 0 the
comparison ran (or passed with ``--fail-on-diff``), 1 a checked entry or list
did not match under ``--fail-on-diff``, 2 the input could not be used.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

FIELDS = ("title", "authors", "year", "venue")
_VENUE_FILLER = frozenset({"of", "the", "and", "on", "in", "for", "a", "an", "proceedings", "proc"})


def _plain(text: object) -> str:
    """Lower case, without accents or punctuation, single spaces."""

    folded = unicodedata.normalize("NFKD", str(text or ""))
    kept = "".join(c for c in folded if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", kept).split())


def _identifier(value: object) -> str:
    text = str(value or "").strip().casefold()
    text = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", text)
    text = re.sub(r"^(https?://)?arxiv\.org/(abs|pdf)/", "", text)
    return re.sub(r"^(doi|arxiv):", "", text).removesuffix(".pdf")


def _author_name(author: object) -> str:
    """Extract an author's name from a string or mapping record."""

    if isinstance(author, Mapping):
        for key in ("name", "display_name", "full_name"):
            value = author.get(key)
            if value:
                return str(value)
        return ""
    return str(author or "")


def _family(name: object) -> str:
    """The family name in a printed author name, as plain text.

    ``Family, Given`` puts it before the comma. Otherwise it is the last word
    that is not an initial.
    """

    text = _author_name(name)
    if "," in text:
        return _plain(text.split(",", 1)[0])
    words = [w for w in _plain(text).split() if len(w) > 1]
    return words[-1] if words else _plain(text)


def _first_author_agrees(entry_authors: Sequence[object], record_authors: Sequence[object]) -> bool:
    if not entry_authors or not record_authors:
        return False
    family = _family(entry_authors[0])
    record_first = _plain(_author_name(record_authors[0]))
    return bool(family) and (
        family in record_first.split() or family.replace(" ", "") in record_first.replace(" ", "")
    )


def _venue_words(text: object) -> list[str]:
    return [w for w in _plain(text).split() if w not in _VENUE_FILLER and not w.isdigit()]


def _venue_agrees(printed: object, recorded: object) -> bool:
    first, second = _venue_words(printed), _venue_words(recorded)
    if not first or not second:
        return False
    if first == second:
        return True
    if len(first) == len(second):
        return all(a.startswith(b) or b.startswith(a) for a, b in zip(first, second, strict=True))
    # An acronym on one side: the initials of the other side's words.
    short, long = sorted((first, second), key=len)
    return len(short) == 1 and short[0] == "".join(w[0] for w in long)


def compare(entry: Mapping[str, Any], record: Mapping[str, Any]) -> dict[str, Any]:
    """Field by field agreement between one entry and one record."""

    ids = record.get("ids") or {}
    fields: dict[str, Any] = {}
    for key in ("doi", "arxiv"):
        if entry.get(key) and ids.get(key):
            fields[key] = {
                "entry": entry[key],
                "record": ids[key],
                "agrees": _identifier(entry[key]) == _identifier(ids[key]),
            }
    if entry.get("title") and record.get("title"):
        fields["title"] = {
            "entry": entry["title"],
            "record": record["title"],
            "agrees": _plain(entry["title"]) == _plain(record["title"]),
        }
    if entry.get("authors") and record.get("authors"):
        fields["authors"] = {
            "entry": list(entry["authors"])[:1],
            "record": list(record["authors"])[:1],
            "agrees": _first_author_agrees(entry["authors"], record["authors"]),
        }
    if entry.get("year") and record.get("year"):
        fields["year"] = {
            "entry": entry["year"],
            "record": record["year"],
            "agrees": str(entry["year"]).strip() == str(record["year"]).strip(),
        }
    if entry.get("venue") and record.get("venue"):
        fields["venue"] = {
            "entry": entry["venue"],
            "record": record["venue"],
            "agrees": _venue_agrees(entry["venue"], record["venue"]),
        }
    return fields


def _is_the_work(fields: Mapping[str, Any]) -> bool:
    def agrees(key: str) -> bool:
        return bool(fields.get(key, {}).get("agrees"))

    return (
        agrees("doi")
        or agrees("arxiv")
        or agrees("title")
        or (agrees("authors") and agrees("year") and agrees("venue"))
    )


def decide(
    entry: Mapping[str, Any], records: Sequence[Mapping[str, Any]], deciding: Sequence[str]
) -> dict[str, Any]:
    """One entry's status against the records found for it."""

    best: tuple[int, Mapping[str, Any], dict[str, Any]] | None = None
    for record in records:
        fields = compare(entry, record)
        if not _is_the_work(fields):
            continue
        agreeing = sum(1 for f in fields.values() if f["agrees"])
        if best is None or agreeing > best[0]:
            best = (agreeing, record, fields)
    row: dict[str, Any] = {"n": entry.get("n"), "records_searched": len(records)}
    if best is None:
        row["status"] = "no matching work"
        return row
    _, record, fields = best
    differs = [k for k in deciding if k in fields and not fields[k]["agrees"]]
    row.update(
        status="differences" if differs else "matching",
        differs=differs,
        not_compared=[k for k in deciding if k not in fields],
        fields=fields,
        record={"title": record.get("title"), "ids": record.get("ids") or {}},
    )
    return row


def audit(
    entries: Sequence[Mapping[str, Any]],
    records: Mapping[str, Sequence[Mapping[str, Any]]],
    deciding: Sequence[str],
) -> dict[str, Any]:
    """Every entry's status, counts by status, and ``pass`` when all are matching."""

    unknown = [f for f in deciding if f not in FIELDS]
    if unknown or not deciding:
        raise ValueError(f"--fields takes {', '.join(FIELDS)}; got {list(deciding)}")
    rows = [decide(e, records.get(str(e.get("n")), []), deciding) for e in entries]
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {
        "fields": list(deciding),
        "entries": rows,
        "by_entry": {str(r["n"]): {"matching": r["status"] == "matching"} for r in rows},
        "counts": counts,
        "pass": bool(rows) and all(r["status"] == "matching" for r in rows),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--entries", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--fields", required=True, help="which of title,authors,year,venue decide")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--entry", help="entry label N to evaluate when --fail-on-diff is set")
    parser.add_argument(
        "--fail-on-diff",
        action="store_true",
        help="exit 0 when matching and 1 when differences or no matching work are found",
    )
    args = parser.parse_args(argv)
    try:
        result = audit(
            json.loads(args.entries.read_text(encoding="utf-8")),
            json.loads(args.records.read_text(encoding="utf-8")),
            [f.strip() for f in args.fields.split(",") if f.strip()],
        )
        if args.entry is not None and str(args.entry) not in result["by_entry"]:
            raise ValueError(f"entry {args.entry!r} is not in the reference list")
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    if args.fail_on_diff:
        if args.entry is not None:
            return 0 if result["by_entry"][str(args.entry)]["matching"] else 1
        return 0 if result["pass"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
