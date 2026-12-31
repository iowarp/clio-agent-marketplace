"""The report of a study as Markdown: what the model wrote, with its citations in plain words and
a table of the checks that is made from the log."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any

from . import checks as _checks
from .labels import human_entry_labels, short
from .study import Study
from .unsettled import Branches, undecided_after_conclusion

#: HTML comment marker placed on line 1 of ``studies/<study>/report.md``.
_HEADER_PREFIX = "<!-- clio-study-report: "
_HEADER_SUFFIX = " -->"
_HEADER_RE = re.compile(r"^\s*<!--\s*clio-study-report:\s*(\{.*?\})\s*-->\s*\n*", re.DOTALL)

#: Placeholder marker the writer may place where ``## Checks`` belongs.
CHECKS_PLACEHOLDER = "<!-- checks-table -->"

#: Matches Markdown links targeting a science-log entry.
_SCIENCE_LINK_RE = re.compile(
    r"\[([^\]]*)\]\((science-entry:(?://[^/\s)]+/)?([er]_[0-9a-f]{6,}))\)"
)
#: Matches any raw entry id token (``e_...``) outside a Markdown link URL.
_RAW_ID_RE = re.compile(r"\b([er]_[0-9a-f]{6,})\b")
#: Matches a Markdown link so bare-id scrubbing never alters link URLs.
_ANY_LINK_RE = re.compile(r"\[[^\]]*\]\([^)]*\)")
#: Matches a model-authored ``## Checks`` section (replaced by the server table).
_CHECKS_SECTION_RE = re.compile(r"(?ms)^##\s+Checks\b[^\n]*\n.*?(?=^##\s+|\Z)")
#: Matches a ``## Not checked`` heading.
_NOT_CHECKED_HEADING_RE = re.compile(r"(?m)^##\s+Not checked\b")

#: SL1 human labels for ``check.fields.kind``.
CHECK_KIND_LABELS: dict[str, str] = {
    "invariant": "Invariant",
    "convergence": "Convergence",
    "known_case": "Known case",
    "independent_route": "Independent route",
    "held_out": "Held-out condition",
    "reference": "Reference",
}

#: Safe path segment for a study id.
_SAFE_STUDY_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def _escape_cell(text: str) -> str:
    return " ".join(str(text or "").replace("|", "\\|").split())


def report_relpath(study: str) -> str:
    """Workspace-relative path of a study's report (``studies/<study>/report.md``)."""

    clean = str(study or "").strip()
    if not clean or not _SAFE_STUDY_RE.match(clean) or clean in {".", ".."}:
        raise ValueError(f"invalid study id for report path: {study!r}")
    return f"studies/{clean}/report.md"


def parse_report_header(markdown: str) -> dict[str, Any] | None:
    """Parse the line-1 ``<!-- clio-study-report: {...} -->`` metadata comment."""

    match = _HEADER_RE.match(markdown or "")
    if match is None:
        return None
    try:
        parsed = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def entries_digest_of(entries: list[dict[str, Any]]) -> str:
    """Short deterministic digest over the ordered active study entry IDs."""

    ids = "\0".join(str(entry.get("id") or "") for entry in entries)
    return hashlib.sha256(ids.encode("utf-8")).hexdigest()[:16]


def _parse_utc_dt(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp into an aware UTC datetime, or None."""

    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = f"{raw[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_report_header(
    *,
    study: str,
    version: int,
    entries_at_write: int,
    last_entry_id: str,
    written_at: str,
    entries_digest: str | None = None,
) -> str:
    """Format the line-1 ``<!-- clio-study-report: {...} -->`` metadata comment."""

    payload: dict[str, Any] = {
        "study": study,
        "version": int(version),
        "entries_at_write": int(entries_at_write),
        "last_entry_id": last_entry_id,
        "written_at": written_at,
    }
    if entries_digest:
        payload["entries_digest"] = str(entries_digest)
    return f"{_HEADER_PREFIX}{json.dumps(payload, separators=(',', ':'))}{_HEADER_SUFFIX}"


def standing_conclusion(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Return the latest non-superseded conclusion entry, or the latest conclusion if all are."""

    conclusions = [e for e in entries if e.get("type") == "conclusion"]
    if not conclusions:
        return None
    active = [
        c for c in conclusions if str(c.get("status") or "") not in {"superseded", "withdrawn"}
    ]
    return active[-1] if active else conclusions[-1]


def active_target_ids(entries: list[dict[str, Any]]) -> set[str]:
    """Objective checks in scope of the active question / standing conclusion."""

    study_idx = _checks.Study(entries)
    conclusion = standing_conclusion(entries)
    if conclusion is not None:
        derived = conclusion.get("derived")
        if not isinstance(derived, dict):
            derived = _checks.conclusion_facts(study_idx, conclusion)
        raw_checks = derived.get("checks")
        if isinstance(raw_checks, list):
            return {
                str(item["id"])
                for item in raw_checks
                if isinstance(item, dict) and item.get("role") == "objective" and item.get("id")
            }
    questions = [e for e in entries if e.get("type") == "question"]
    active_questions = [
        q for q in questions if str(q.get("status") or "") not in {"superseded", "reframed"}
    ]
    q = active_questions[-1] if active_questions else (questions[-1] if questions else None)
    if q is None:
        return set()
    return {
        str(c["id"])
        for c in study_idx.scope(str(q["id"]), statuses=frozenset({"open", "waived"}))
        if str((c.get("fields") or {}).get("role") or "") == "objective"
    }


def check_kind_label(check: dict[str, Any], *, current_targets: set[str] | None = None) -> str:
    """SL1 human label for a check's ``Kind`` column."""

    fields = check.get("fields") or {}
    role = str(fields.get("role") or "evidence")
    if role == "objective":
        cid = str(check.get("id") or "")
        if current_targets is not None and current_targets and cid not in current_targets:
            return "Target, replaced"
        return "Target"
    raw_kind = str(fields.get("kind") or "").strip()
    if raw_kind in CHECK_KIND_LABELS:
        return f"Evidence ({CHECK_KIND_LABELS[raw_kind]})"
    if raw_kind:
        return f"Evidence ({raw_kind.replace('_', ' ').capitalize()})"
    return "Evidence"


def _observation_outcome_value(entry: dict[str, Any]) -> str:
    outcome = (entry.get("fields") or {}).get("outcome")
    if isinstance(outcome, dict):
        return str(outcome.get("value") or "")
    if isinstance(outcome, str):
        return outcome
    return ""


def _latest_failed_summary(entries: list[dict[str, Any]], check_id: str) -> str:
    """Short observed summary from the most recent failed observation on ``check_id``."""

    failed = [
        e
        for e in entries
        if e.get("type") == "observation"
        and any(
            lk.get("relation") == "check" and lk.get("to") == check_id
            for lk in e.get("links") or ()
        )
        and _observation_outcome_value(e) == "fail"
    ]
    if not failed:
        return ""
    latest = failed[-1]
    result = str((latest.get("fields") or {}).get("result") or "").strip()
    if result:
        return short(result, 80)
    measurements = (latest.get("fields") or {}).get("measurements") or []
    if measurements and isinstance(measurements[0], dict):
        m = measurements[0]
        unit = f" {m['unit']}" if m.get("unit") else ""
        return short(f"{m.get('name', '')}: {m.get('value', '')}{unit}".strip(": "), 80)
    return ""


def _resolved_check_outcome(
    entries: list[dict[str, Any]],
    check: dict[str, Any],
    derived: dict[str, Any],
    *,
    standing_targets: dict[str, dict[str, Any]],
) -> str:
    """Resolve ``passed | failed | mixed | inconclusive | pending`` for a non-waived check."""

    state = str(derived.get("state") or "unresolved")
    if state in {"unresolved", "pending", ""}:
        return "pending"

    role = str((check.get("fields") or {}).get("role") or "evidence")
    cid = str(check.get("id") or "")
    if role == "objective":
        if standing_conclusion(entries) is not None:
            target_info = standing_targets.get(cid)
            return (
                "passed" if isinstance(target_info, dict) and target_info.get("cited") else "failed"
            )
        return "passed" if int(derived.get("passes") or 0) > 0 else "failed"

    if state in {"pass", "passed"}:
        return "passed"
    if state in {"fail", "failed"}:
        return "failed"
    if state == "mixed":
        return "mixed"
    if state == "inconclusive":
        return "inconclusive"
    return "pending"


def actor_name(raw: Any) -> str:
    """Human label for a ``status_by`` / ``answered_by`` actor (dict or str)."""

    if isinstance(raw, dict):
        name = str(raw.get("name") or "").strip()
        if name:
            return name
        kind = str(raw.get("kind") or "").strip()
        actor_id = str(raw.get("id") or "").strip()
        if kind == "person" and (actor_id in {"", "local"} or actor_id.startswith("human:clio_")):
            return "person"
        if actor_id.startswith("human:"):
            return actor_id[6:]
        if actor_id:
            return actor_id
        return kind
    return str(raw or "").strip()


def check_result_label(
    entries: list[dict[str, Any]],
    check: dict[str, Any],
    *,
    derived: dict[str, Any] | None = None,
    standing_targets: dict[str, dict[str, Any]] | None = None,
) -> str:
    """SL1 human label for a check's ``Result`` column."""

    status = str(check.get("status") or "")
    fields = check.get("fields") or {}
    role = str(fields.get("role") or "evidence")
    cid = str(check.get("id") or "")

    if status == "waived":
        by = actor_name(check.get("status_by"))
        reason = str(check.get("status_reason") or "").strip()
        if by and reason:
            return f"Waived (by {by}: {reason})"
        if by:
            return f"Waived (by {by})"
        if reason:
            return f"Waived ({reason})"
        return "Waived"

    if isinstance(derived, dict):
        info = derived
    elif isinstance(check.get("derived"), dict):
        info = dict(check["derived"])
    else:
        info = _checks.check_facts(_checks.Study(entries), check)
    results_count = int(info.get("results") or 0)
    if results_count == 0 and str(info.get("state") or "unresolved") in {
        "unresolved",
        "pending",
        "",
    }:
        return "No result"

    resolved = _resolved_check_outcome(
        entries,
        check,
        info,
        standing_targets=standing_targets or {},
    )
    if resolved == "pending":
        return "No result"
    if resolved == "inconclusive":
        return "Inconclusive"
    if resolved == "mixed":
        passes = int(info.get("passes") or 0)
        failures = int(info.get("failures") or 0)
        return f"{passes} passed, {failures} failed"
    if resolved == "passed":
        return "Met" if role == "objective" else "Passed"
    summary = _latest_failed_summary(entries, cid)
    prefix = "Not met" if role == "objective" else "Failed"
    return f"{prefix} — {summary}" if summary else prefix


def _standing_target_map(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    conclusion = standing_conclusion(entries)
    if conclusion is None:
        return {}
    derived = conclusion.get("derived")
    if not isinstance(derived, dict):
        derived = _checks.conclusion_facts(_checks.Study(entries), conclusion)
    raw_targets = derived.get("targets")
    if isinstance(raw_targets, list):
        return {
            str(item["check"]): item
            for item in raw_targets
            if isinstance(item, dict) and item.get("check")
        }
    return {}


def criterion_text(fields: dict[str, Any]) -> str:
    """Where a check's criterion is from, and what it asks for."""

    asked = fields.get("criterion")
    spec = ""
    if isinstance(asked, dict):
        value = asked.get("expected", "")
        if "min" in asked or "max" in asked:
            value = f"{asked.get('min', '')}..{asked.get('max', '')}"
        spec = " ".join(f"{asked.get('field', '')} {asked.get('operator', '')} {value}".split())
    return "; ".join(filter(None, (str(fields.get("basis") or "").strip(), spec)))


def build_checks_markdown(entries: list[dict[str, Any]], *, basis: bool = False) -> str:
    """The ``## Checks`` section, from the study's effective ``entries``. ``basis`` adds where
    each check's criterion is from."""

    found = [entry for entry in entries if entry.get("type") == "check"]
    if not found:
        return "## Checks\n\n*Filled in from the log. No checks were declared in this study.*"
    study = Study(entries)
    current = active_target_ids(entries)
    standing = _standing_target_map(entries)
    lines = [
        "## Checks",
        "",
        "*Filled in from the log. The agent did not write this table.*",
        "",
        "| Check | Kind | Results | Result |" + (" Basis |" if basis else ""),
        "| --- | --- | ---: | --- |" + (" --- |" if basis else ""),
    ]
    for check in found:
        derived = check.get("derived") or _checks.check_facts(study, check)
        cells = (
            _escape_cell(str((check.get("fields") or {}).get("statement") or check["id"])),
            _escape_cell(check_kind_label(check, current_targets=current)),
            str(int(derived.get("results") or 0)),
            _escape_cell(
                check_result_label(entries, check, derived=derived, standing_targets=standing)
            ),
            *([_escape_cell(criterion_text(check.get("fields") or {}))] if basis else []),
        )
        lines.append(f"| {' | '.join(cells)} |")
    return "\n".join(lines)


def cited_in_words(body: str, study: str, labels: dict[str, str]) -> str:
    """Normalize ``science-entry://`` links and scrub bare ``e_...`` ids from visible prose."""

    def _replace_link(match: re.Match[str]) -> str:
        raw_label = match.group(1).strip()
        entry_id = match.group(3)
        canonical_url = f"science-entry://{study}/{entry_id}"
        if not raw_label or _RAW_ID_RE.fullmatch(raw_label):
            label = labels.get(entry_id, "Log entry")
        else:
            label = _RAW_ID_RE.sub(lambda m: labels.get(m.group(1), m.group(1)), raw_label)
        return f"[{label}]({canonical_url})"

    normalized = _SCIENCE_LINK_RE.sub(_replace_link, body)

    # Scrub any bare ``e_...`` tokens outside Markdown link URLs.
    parts: list[str] = []
    pos = 0
    for link_match in _ANY_LINK_RE.finditer(normalized):
        before = normalized[pos : link_match.start()]
        parts.append(_RAW_ID_RE.sub(lambda m: labels.get(m.group(1), m.group(1)), before))
        parts.append(link_match.group(0))
        pos = link_match.end()
    tail = normalized[pos:]
    parts.append(_RAW_ID_RE.sub(lambda m: labels.get(m.group(1), m.group(1)), tail))
    return "".join(parts)


def compile_study_report(
    study: str,
    draft_markdown: str,
    *,
    version: int,
    raw_entries: list[dict[str, Any]],
    effective_entries: list[dict[str, Any]],
    written_at: str | None = None,
    branches: Branches | None = None,
) -> str:
    """The model's draft with its citations in plain words, the table of the checks, and a first
    line that says of which entries it was made."""

    labels = human_entry_labels(effective_entries)
    entries_at_write = len(raw_entries)
    last_entry_id = str(raw_entries[-1]["id"]) if raw_entries else ""
    entries_digest = entries_digest_of(raw_entries)
    timestamp = written_at or datetime.now(UTC).isoformat()

    # Strip any prior header comment if the draft repeated one.
    body = _HEADER_RE.sub("", draft_markdown or "").strip()
    body = cited_in_words(body, study, labels)

    # Strip any model-authored ``## Checks`` section before inserting the authoritative table.
    had_placeholder = CHECKS_PLACEHOLDER in body
    body = _CHECKS_SECTION_RE.sub("", body).strip()

    checks_section = build_checks_markdown(effective_entries)
    if had_placeholder and CHECKS_PLACEHOLDER in body:
        body = body.replace(CHECKS_PLACEHOLDER, checks_section, 1)
    elif _NOT_CHECKED_HEADING_RE.search(body):
        match = _NOT_CHECKED_HEADING_RE.search(body)
        assert match is not None
        prefix = body[: match.start()].rstrip()
        suffix = body[match.start() :].lstrip()
        body = (
            f"{prefix}\n\n{checks_section}\n\n{suffix}"
            if prefix
            else f"{checks_section}\n\n{suffix}"
        )
    else:
        body = f"{body}\n\n{checks_section}" if body else checks_section

    # Append ``## Not checked`` from standing conclusion's ``unvalidated`` lines and any
    # pre-conclusion methods still left planned/running at report time.
    conclusion = standing_conclusion(effective_entries)
    unvalidated = (
        list((conclusion.get("fields") or {}).get("unvalidated") or []) if conclusion else []
    )
    unclosed_methods: list[tuple[str, str]] = []
    if conclusion is not None:
        open_rows = undecided_after_conclusion(
            effective_entries, str(conclusion.get("branch") or ""), branches=branches
        )
        for row in open_rows:
            if row.get("type") != "experiment":
                continue
            name = row.get("name") or "Method"
            meta = [row.get("status") or "planned"]
            if row.get("detail"):
                meta.append(row["detail"])
            if row.get("from_branch"):
                meta.append(f"from {row['from_branch']}")
            desc = f": {row['label']}" if row.get("label") else ""
            unclosed_methods.append(
                (name, f"Unclosed method at report time: {name} ({'; '.join(meta)}){desc}")
            )
    not_checked_match = _NOT_CHECKED_HEADING_RE.search(body)
    if not_checked_match is None:
        extra_lines = [*unvalidated, *(line for _, line in unclosed_methods)]
        if extra_lines:
            bullets = "\n".join(f"- {line}" for line in extra_lines)
            body = f"{body.rstrip()}\n\n## Not checked\n\n{bullets}"
    elif unclosed_methods:
        section_start = not_checked_match.start()
        next_heading = re.search(r"(?m)^##\s+", body[not_checked_match.end() :])
        section_end = (
            not_checked_match.end() + next_heading.start()
            if next_heading is not None
            else len(body)
        )
        section_text = body[section_start:section_end]
        missing_lines = [line for name, line in unclosed_methods if name not in section_text]
        if missing_lines:
            addition = "\n".join(f"- {line}" for line in missing_lines)
            prefix = body[:section_end].rstrip()
            suffix = body[section_end:].lstrip()
            body = f"{prefix}\n{addition}\n\n{suffix}" if suffix else f"{prefix}\n{addition}"

    # Collapse excessive blank lines while preserving clean LF endings.
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    header = format_report_header(
        study=study,
        version=version,
        entries_at_write=entries_at_write,
        last_entry_id=last_entry_id,
        written_at=timestamp,
        entries_digest=entries_digest,
    )
    return f"{header}\n\n{body}\n"


def report_freshness(
    raw_entries: list[dict[str, Any]],
    *,
    entries_at_write: int | None,
    header_last_entry_id: str | None,
    header_written_at: str | None,
    header_entries_digest: str | None,
) -> tuple[str | None, int, bool]:
    """Compute ``(exposed_last_entry_id, newer_entries, out_of_date)`` against active entries."""

    active_ids = [str(entry.get("id") or "") for entry in raw_entries]
    current_entries = len(active_ids)
    current_last_id = active_ids[-1] if active_ids else ""

    anchor_idx: int | None = None
    last_entry_missing = False
    exposed_last_entry_id = header_last_entry_id
    if header_last_entry_id:
        try:
            anchor_idx = active_ids.index(header_last_entry_id)
        except ValueError:
            last_entry_missing = True
            exposed_last_entry_id = None

    count_changed = entries_at_write is not None and current_entries != entries_at_write
    tail_changed = header_last_entry_id is not None and current_last_id != header_last_entry_id
    digest_changed = (
        bool(header_entries_digest) and entries_digest_of(raw_entries) != header_entries_digest
    )
    out_of_date = bool(last_entry_missing or count_changed or tail_changed or digest_changed)
    if not out_of_date:
        return exposed_last_entry_id, 0, False

    count_delta = max(0, current_entries - entries_at_write) if entries_at_write is not None else 0
    if anchor_idx is not None:
        return exposed_last_entry_id, max(current_entries - 1 - anchor_idx, count_delta), True

    if last_entry_missing:
        written_dt = _parse_utc_dt(header_written_at)
        if written_dt is not None:
            after_written = sum(
                1
                for entry in raw_entries
                if (entry_dt := _parse_utc_dt(entry.get("created_at"))) is not None
                and entry_dt > written_dt
            )
            return exposed_last_entry_id, max(after_written, count_delta), True

    return exposed_last_entry_id, count_delta, True
