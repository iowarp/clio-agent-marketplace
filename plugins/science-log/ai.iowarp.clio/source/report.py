"""The report of a study: a model writes it from the log, and the log fills in the checks.

It is work beside the conversation (``host.tasks``), so it goes on while the person and the agent
do something else, and says how far it is. The file is ``studies/<study>/report.md``, an artifact
with a version for each time it was written. A draft from entries that were rewound meanwhile is
thrown away.
"""

from __future__ import annotations

import json
from typing import Any

from clio import PluginHost
from clio.host import CompletionRequest, HostError, TaskHandle, TaskSort, TaskState

from .labels import human_entry_labels
from .log import Log, Reading, stops_of
from .report_text import (
    CHECKS_PLACEHOLDER,
    compile_study_report,
    parse_report_header,
    report_freshness,
    report_relpath,
)

#: The name of the work, which the Work list shows.
WORK = "Study report"
#: What it says it is doing, in order.
READING = "Read the study and its runs"
DRAFTING = "Draft the report with citations"
COMPILING = "Compile the Checks table from the log"
SAVING = "Save the study report"

_LONGEST = 1_200


async def start_report(host: PluginHost, study: str) -> TaskHandle:
    """Begin writing, or give the work that writes this study's report already."""

    return await host.tasks.background(f"{WORK} {study}", lambda: _write(host, study))


async def _write(host: PluginHost, study: str) -> dict[str, Any]:
    log = Log(host)
    await host.tasks.progress(READING)
    before = await host.session.rewound_at()
    reading = await log.read(study)
    if not reading.raw:
        raise RuntimeError("The study is not there any more.")
    await host.tasks.progress(DRAFTING)
    draft = await host.models.complete("report", CompletionRequest(prompt_for(reading)))
    if not draft.text.strip():
        raise RuntimeError("The model gave no report.")
    await host.tasks.progress(COMPILING)
    now = {entry["id"] for entry in (await log.read(study)).raw}
    if await host.session.rewound_at() != before or not {e["id"] for e in reading.raw} <= now:
        raise RuntimeError(
            "The study changed back while its report was written, so the draft was thrown away "
            "and the earlier report stays. Write it again for the study as it is now."
        )
    path = report_relpath(study)
    versions = await host.artifacts.query(path=path)
    text = compile_study_report(
        study,
        draft.text,
        version=max((row.version for row in versions), default=0) + 1,
        raw_entries=reading.raw,
        effective_entries=reading.entries,
        branches=reading.branches,
    )
    await host.tasks.progress(SAVING)
    saved = await host.artifacts.create(path, text, kind="report")
    return {"path": path, "version": saved.version, "artifact_id": saved.id}


def prompt_for(reading: Reading) -> str:
    """What the model gets: what a report is, and the whole study in short."""

    labels, study = human_entry_labels(reading.entries), reading.id
    rows = [
        {
            "link": f"science-entry://{study}/{entry['id']}",
            "called": labels.get(entry["id"], ""),
            "type": entry["type"],
            "status": entry["status"],
            **({"why": entry["status_reason"]} if entry.get("status_reason") else {}),
            "fields": _brief(entry["fields"]),
            "links": [
                {row["relation"]: labels.get(row["to"], row["to"])} for row in entry["links"]
            ],
        }
        for entry in reading.entries
        if entry["type"] != "view"
    ]
    return (
        f"Write a standalone Markdown report for study `{study}` for a reader who has not seen "
        "its log. Answer with the report and nothing else.\n\n"
        "1. Start with `# <the study's question or title>` and a lead paragraph: what was asked "
        "and the answer, or how far the study is when it has none.\n"
        "2. `## What was tried`: the ideas, methods and runs, and what changed on the way. Keep "
        "what was done apart from what is superseded, abandoned, withdrawn, planned or deferred, "
        "which is no finding.\n"
        "3. Each sentence that states a result has a link to the entry behind it, as "
        "`[Result 3](science-entry://...)`, with the `link` given below. Use the words under "
        "`called`; an id never stands in the text.\n"
        f"4. Put `{CHECKS_PLACEHOLDER}` on a line of its own where the table of the checks "
        "belongs. It is filled in from the log; do not write one.\n"
        "5. `## Not checked`: what was not validated, open gaps and disagreements, and methods "
        "that were not run.\n\n"
        "The study, in the order it was written:\n\n"
        + "\n".join(json.dumps(row, ensure_ascii=False, default=str) for row in rows)
        + "\n\nWhat the log refused and the person decided:\n\n"
        + (json.dumps(stops_of(reading.raw), ensure_ascii=False, default=str) or "nothing")
    )


def _brief(fields: dict[str, Any]) -> dict[str, Any]:
    """An entry's fields without the calls behind them, long texts cut."""

    kept = {
        k: v for k, v in fields.items() if k not in ("lineage", "artifacts", "from_calls") and v
    }
    return {
        key: value[:_LONGEST] + "…" if isinstance(value, str) and len(value) > _LONGEST else value
        for key, value in kept.items()
    }


async def report_status(
    host: PluginHost, reading: Reading, conversations: list[str]
) -> dict[str, Any]:
    """The report as it is on file, whether it is behind the log, and how far a new one is."""

    path = report_relpath(reading.id)
    work = await _last_work(host, reading.id, conversations)
    writing = work is not None and not work.state.ended
    versions = await host.artifacts.query(path=path)
    header: dict[str, Any] = {}
    if versions:
        try:
            text = (await host.artifacts.read(versions[-1].ref)).decode("utf-8", "replace")
            header = parse_report_header(text) or {}
        except HostError:
            versions = ()  # its bytes are gone
    last, newer, out_of_date = (
        report_freshness(
            reading.raw,
            entries_at_write=header.get("entries_at_write"),
            header_last_entry_id=header.get("last_entry_id"),
            header_written_at=header.get("written_at"),
            header_entries_digest=header.get("entries_digest"),
        )
        if versions
        else (None, 0, False)
    )
    return {
        "path": path,
        "exists": bool(versions),
        "writing": writing,
        "started_at": work.started_at if work is not None else None,
        "phase": work.progress if work is not None and writing else None,
        "error": work.error or None
        if work is not None and work.state in (TaskState.failed, TaskState.cancelled)
        else None,
        "version": versions[-1].version if versions else None,
        "artifact_id": versions[-1].id if versions else None,
        "entries_at_write": header.get("entries_at_write"),
        "last_entry_id": last,
        "current_entries": len(reading.raw),
        "newer_entries": newer,
        "out_of_date": out_of_date,
        "updated_at": header.get("written_at") if versions else None,
    }


async def _last_work(host: PluginHost, study: str, conversations: list[str]) -> TaskHandle | None:
    found = []
    for conversation in conversations:
        try:
            tasks = await host.tasks.query(sort=TaskSort.plugin, conversation=conversation)
        except HostError:
            continue
        found += [task for task in tasks if task.name == f"{WORK} {study}"]
    return max(found, key=lambda task: task.started_at, default=None)


__all__ = ["report_status", "start_report"]
