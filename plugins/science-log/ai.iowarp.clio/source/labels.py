"""What people call the entries of a study: Idea 2, Result 3, Target."""

from __future__ import annotations

from typing import Any


def short(text: str, limit: int = 56) -> str:
    """``text`` on one line, cut at ``limit`` characters."""

    clean = " ".join(str(text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: max(1, limit - 1)].rstrip() + "…"


def human_entry_labels(entries: list[dict[str, Any]]) -> dict[str, str]:
    """Map every entry id in a study to its SL1 plain-language label (no raw ids)."""

    labels: dict[str, str] = {}
    counts: dict[str, int] = {}
    ordered = sorted(
        entries, key=lambda e: (str(e.get("created_at") or ""), str(e.get("id") or ""))
    )
    conclusions = [e for e in ordered if e.get("type") == "conclusion"]
    reframes = [e for e in ordered if e.get("type") == "reframe"]
    stops = [e for e in ordered if e.get("type") == "stop"]

    for entry in ordered:
        eid = str(entry.get("id") or "")
        etype = str(entry.get("type") or "")
        if not eid or not etype:
            continue
        fields = entry.get("fields") or {}
        counts[etype] = counts.get(etype, 0) + 1
        n = counts[etype]
        if etype == "question":
            labels[eid] = "Study question" if n == 1 else f"Question {n}"
        elif etype == "hypothesis":
            labels[eid] = f"Idea {n}"
        elif etype == "experiment":
            labels[eid] = f"Method {n}"
        elif etype == "observation":
            labels[eid] = f"Result {n}"
        elif etype == "evidence":
            labels[eid] = f"Evidence {n}"
        elif etype == "check":
            role = str(fields.get("role") or "evidence")
            stmt = short(str(fields.get("statement") or ""), 44)
            if role == "objective":
                labels[eid] = f"Target: {stmt}" if stmt else f"Target {n}"
            else:
                labels[eid] = f"Evidence: {stmt}" if stmt else f"Evidence check {n}"
        elif etype == "conclusion":
            labels[eid] = "Answer" if len(conclusions) <= 1 else f"Answer {n}"
        elif etype == "reframe":
            labels[eid] = "Question changed" if len(reframes) <= 1 else f"Question changed {n}"
        elif etype == "conflict":
            labels[eid] = f"Conflict {n}"
        elif etype == "stop":
            labels[eid] = "Stopped here" if len(stops) <= 1 else f"Stopped here {n}"
        elif etype == "view":
            title = short(str(fields.get("title") or ""), 40)
            labels[eid] = title or f"View {n}"
        else:
            labels[eid] = f"Entry {n}"
    return labels


__all__ = ["human_entry_labels", "short"]
