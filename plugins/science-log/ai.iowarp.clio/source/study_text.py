"""A study as Markdown, for the reader of an exported conversation who cannot open the page."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .labels import human_entry_labels
from .report_text import actor_name, build_checks_markdown, cited_in_words
from .runs import run_count

#: A status that says nothing: it is what the entry began with.
_AS_WRITTEN = frozenset({"", "active", "open", "recorded"})


def text_of_study(study: dict[str, Any]) -> str:
    """The answer, the checks and what was tried, in the words people use for the entries."""

    entries = study["entries"]
    labels = human_entry_labels(entries)
    parts = [
        f"## {_line(_title(entries))}",
        _counts(study),
        *(_answer(entry, labels) for entry in reversed(_of(entries, "conclusion"))),
        build_checks_markdown(entries, basis=True),
        *_tried(study, labels),
    ]
    return cited_in_words("\n\n".join(filter(None, parts)), study["study"], labels)


def _of(entries: Iterable[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [entry for entry in entries if entry["type"] == kind]


def _line(text: Any) -> str:
    return " ".join(str(text or "").split())


def _title(entries: list[dict[str, Any]]) -> str:
    questions = _of(entries, "question")
    asked = [entry for entry in questions if entry["status"] not in ("superseded", "reframed")]
    return next((entry["fields"].get("statement") for entry in reversed(asked or questions)), "")


def _counts(study: dict[str, Any]) -> str:
    entries = study["entries"]
    counts = [
        (len(_of(entries, "hypothesis")), "idea"),
        (run_count(entries), "run"),
        (len(_of(entries, "observation")), "result"),
        (len(_of(entries, "check")), "check"),
        (len(_of(entries, "conclusion")), "conclusion"),
    ]
    if study["stops"]:
        counts.append((len(study["stops"]), "stop"))
    return ", ".join(f"{count} {word}{'' if count == 1 else 's'}" for count, word in counts)


def _status(entry: dict[str, Any], labels: dict[str, str]) -> str:
    """The status an entry got, with why; a check that took its place by its name."""

    if entry["status"] in _AS_WRITTEN:
        return ""
    why = _line(entry.get("status_reason"))
    if why in labels:
        why = f"replaced by {labels[why]}"
    return f" ({entry['status']}{f': {why}' if why else ''})"


def _answer(entry: dict[str, Any], labels: dict[str, str]) -> str:
    fields, derived = entry["fields"], entry.get("derived") or {}
    lines = [f"## {labels[entry['id']]}{_status(entry, labels)}", str(fields.get("answer") or "")]
    claims = []
    for claim in fields.get("claims") or ():
        cites = [labels[name] for name in claim.get("cites") or () if name in labels]
        claims.append(f"- {_line(claim.get('text'))}{f' ({", ".join(cites)})' if cites else ''}")
    lines.append("\n".join(claims))
    scope = [labels[row["id"]] for row in derived.get("checks") or () if row["id"] in labels]
    if scope:
        lines.append(f"Checks in scope: {', '.join(scope)}")
    unchecked = [_line(text) for text in fields.get("unvalidated") or ()]
    for row in derived.get("open_items") or ():
        if row.get("type") == "experiment":
            facts = [row.get("status") or "planned", row.get("detail")]
            facts.append(f"from {row['from_branch']}" if row.get("from_branch") else "")
            name = row.get("name") or labels.get(str(row.get("id")), "Method")
            said = f": {_line(row['label'])}" if row.get("label") else ""
            unchecked.append(f"Unclosed method: {name} ({'; '.join(filter(None, facts))}){said}")
    if unchecked:
        lines += ["### Not checked", "\n".join(f"- {text}" for text in dict.fromkeys(unchecked))]
    return "\n\n".join(filter(None, lines))


def _tried(study: dict[str, Any], labels: dict[str, str]) -> list[str]:
    entries = study["entries"]
    questions, changes = _of(entries, "question"), _of(entries, "reframe")
    asked = []
    if len(questions) > 1 or changes:
        asked = [_row(entry, "statement", labels) for entry in questions]
        asked += [_row(entry, "rationale", labels) for entry in changes]
    stops = []
    for stop in study["stops"]:
        by = actor_name(stop.get("answered_by"))
        head = "Decision" if stop["kind"] == "decision" else "Stopped here"
        said = _line(stop.get("message") or stop.get("reason"))
        stops.append(f"- **{head}**{f' (by {by})' if by else ''}: {said}")
    found = {
        "Questions": asked,
        "Ideas": [_row(entry, "claim", labels) for entry in _of(entries, "hypothesis")],
        "Results": [_row(entry, "result", labels) for entry in _of(entries, "observation")],
        "Stops and decisions": stops,
    }
    parts = [f"### {title}\n\n{'\n'.join(rows)}" for title, rows in found.items() if rows]
    return ["## What was tried", *parts] if parts else []


def _row(entry: dict[str, Any], field: str, labels: dict[str, str]) -> str:
    fields = entry["fields"]
    outcome = fields.get("outcome")
    verdict = outcome.get("value") if isinstance(outcome, dict) else outcome
    checks = [
        labels[link["to"]]
        for link in entry["links"]
        if link["relation"] == "check" and link["to"] in labels
    ]
    about = "; ".join(filter(None, (str(verdict or ""), ", ".join(checks))))
    if entry["type"] != "observation":
        about = ""
    name = f"**{labels[entry['id']]}**"
    return f"- {name}{f' [{about}]' if about else ''}: {_line(fields.get(field))}{_status(entry, labels)}"


__all__ = ["text_of_study"]
