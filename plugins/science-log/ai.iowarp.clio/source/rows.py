"""A study as rows, for ``study://<study>/<source>`` in a chart or table and for the agent.

* ``measurements``: one row per measured value, with the observation's status and time and the
  branch's title; when the study has a current law, the rows of its measured metric gain
  ``law_value`` and every row ``law``.
* ``entries``: one row per entry.
* ``checks``: one row per check, with its state, how many results it has and how they came out.
* ``records/<view>``: the rows plugins' tools gave for that view in the study's conversations.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .formula import FormulaError, evaluate_formula, parse_formula

STUDY_URI = re.compile(
    r"^study://(?P<study>[A-Za-z0-9_-]+)/(?P<source>measurements|entries|checks|records/(?P<view>[A-Za-z0-9_.-]+))$"
)
#: Hypothesis statuses that no longer stand as the study's law.
_SET_ASIDE = frozenset({"refuted", "superseded", "withdrawn"})
#: Field names that summarize an entry, in the order they are tried.
_SUMMARY_FIELDS = (
    "answer",
    "statement",
    "claim",
    "method",
    "result",
    "interpretation",
    "description",
    "title",
)


def measurement_rows(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per measurement of each Observation: its id, branch, metric, value, unit
    and each condition as ``condition.<key>``."""

    out = []
    for entry in entries:
        if entry.get("type") != "observation":
            continue
        for measurement in entry["fields"].get("measurements") or []:
            row: dict[str, Any] = {
                "observation": entry["id"],
                "branch": entry["branch"],
                "metric": measurement.get("metric", ""),
                "value": measurement.get("value"),
                "unit": measurement.get("unit", ""),
            }
            for key, value in (measurement.get("conditions") or {}).items():
                row[f"condition.{key}"] = value
            out.append(row)
    return out


def summary_of(entry: dict[str, Any]) -> str:
    fields = entry.get("fields") or {}
    for name in _SUMMARY_FIELDS:
        value = fields.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    claims = fields.get("claims")
    if isinstance(claims, list) and claims and isinstance(claims[0], dict):
        return str(claims[0].get("text") or "")
    return ""


def current_law(
    entries: list[dict[str, Any]], metrics: set[str], conditions: set[str]
) -> dict[str, Any] | None:
    """The study's current law: the newest hypothesis whose ``formula`` parses, whose
    status still stands, whose left side is a measured metric and whose right side uses
    only condition names. ``None`` when no hypothesis qualifies."""

    hypotheses = [e for e in entries if e.get("type") == "hypothesis"]
    for entry in sorted(hypotheses, key=lambda e: str(e.get("created_at")), reverse=True):
        if str(entry.get("status") or "").strip() in _SET_ASIDE:
            continue
        text = str((entry.get("fields") or {}).get("formula") or "")
        if not text.strip():
            continue
        try:
            formula = parse_formula(text)
        except FormulaError:
            continue
        if formula.target in metrics and set(formula.names) <= conditions:
            claim = summary_of(entry)
            short = claim if len(claim) <= 60 else claim[:59] + "…"
            return {"formula": formula, "label": f"{entry['id']}: {short}: {text.strip()}"}
    return None


def rows_of_measurements(
    entries: list[dict[str, Any]], titles: Mapping[str, str]
) -> list[dict[str, Any]]:
    """Each measured value with its observation, its branch and what the study's law gives."""

    observations = {e["id"]: e for e in entries if e.get("type") == "observation"}
    out = measurement_rows(list(observations.values()))
    for row in out:
        entry = observations.get(row["observation"], {})
        row["observation_status"] = entry.get("status", "")
        row["recorded_at"] = entry.get("created_at", "")
        row["branch_title"] = titles.get(row["branch"], row["branch"])
    metrics = {str(row["metric"]) for row in out}
    conditions = {
        key[len("condition.") :] for row in out for key in row if key.startswith("condition.")
    }
    law = current_law(entries, metrics, conditions)
    if law is not None:
        formula = law["formula"]
        for row in out:
            row["law"] = law["label"]
            if row["metric"] != formula.target:
                continue
            values: dict[str, float] = {}
            for name in formula.names:
                value = row.get(f"condition.{name}")
                if isinstance(value, bool) or not isinstance(value, int | float):
                    break
                values[name] = float(value)
            else:
                row["law_value"] = evaluate_formula(formula, values)
    return out


def rows_of_entries(
    entries: list[dict[str, Any]], titles: Mapping[str, str]
) -> list[dict[str, Any]]:
    """One row for each entry."""

    return [
        {
            "id": entry["id"],
            "type": entry["type"],
            "branch": entry["branch"],
            "branch_title": titles.get(entry["branch"], entry["branch"]),
            "status": entry.get("status", ""),
            "created_at": entry.get("created_at", ""),
            "summary": summary_of(entry),
        }
        for entry in entries
    ]


def rows_of_checks(
    entries: list[dict[str, Any]], titles: Mapping[str, str]
) -> list[dict[str, Any]]:
    """One row for each check, with what the log derives for it."""

    rows = []
    for entry in entries:
        if entry.get("type") != "check":
            continue
        fields = entry.get("fields") or {}
        derived = entry.get("derived") or {}
        rows.append(
            {
                "id": entry["id"],
                "statement": str(fields.get("statement") or ""),
                "role": str(fields.get("role") or ""),
                "kind": str(fields.get("kind") or ""),
                "method": str(fields.get("method") or ""),
                "basis": str(fields.get("basis") or ""),
                "status": entry.get("status", ""),
                "state": derived.get("state", ""),
                "results": int(derived.get("results") or 0),
                "passes": int(derived.get("passes") or 0),
                "failures": int(derived.get("failures") or 0),
                "inconclusive": int(derived.get("inconclusive") or 0),
                "declared_after_run": bool(derived.get("declared_after_run")),
                "changed_after_outcome": bool(derived.get("changed_after_outcome")),
                "approved_in_plan": bool(derived.get("approved_in_plan")),
                "serves": ", ".join(
                    row["to"] for row in entry.get("links") or () if row["relation"] == "serves"
                ),
                "ideas": ", ".join(
                    str(idea.get("hypothesis") or "") for idea in derived.get("ideas") or ()
                ),
                "branch": entry["branch"],
                "branch_title": titles.get(entry["branch"], entry["branch"]),
                "newest_outcome": str(derived.get("newest_outcome") or ""),
                "resolved_at": str(derived.get("resolved_at") or ""),
            }
        )
    return rows


__all__ = [
    "STUDY_URI",
    "measurement_rows",
    "rows_of_checks",
    "rows_of_entries",
    "rows_of_measurements",
    "summary_of",
]
