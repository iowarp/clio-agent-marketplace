"""What the Science log's page, the charts of a study and an export of its conversation read.
Nothing here changes anything."""

from typing import Any

from clio import PluginHost, view_data
from clio.host import CallRecord, ConversationInfo, ConversationOrigin, HostError, TaskSort

from .labels import human_entry_labels
from .log import Log, Reading, dashboards, stops_of
from .report import report_status
from .rows import STUDY_URI, rows_of_checks, rows_of_entries, rows_of_measurements, summary_of
from .study_text import text_of_study

_RELATIONS = {
    ConversationOrigin.fork: "fork",
    ConversationOrigin.branch: "branch",
    ConversationOrigin.step: "step",
}


@view_data("study")
async def study(request: dict, host: PluginHost) -> dict[str, Any]:
    """The study of the conversation: its entries, conversations, views, report and what waits."""

    return await _study(host)


async def _study(host: PluginHost) -> dict[str, Any]:
    log, here = Log(host), host.session.id
    name = await log.study_of()
    if not name:
        return {"session_id": here, "in_study": False}
    reading = await log.read(name)
    root = reading.root["branch"]
    ids = list(dict.fromkeys([root, *reading.branches, here]))
    about = {**reading.branches, here: await host.session.about(here)}
    return {
        "session_id": here,
        "in_study": True,
        "study": name,
        "root_session_id": root,
        "branches": [_branch(about[one], root) for one in ids if one in about],
        "entries": reading.entries,
        "views": await _views(host, reading),
        "stops": stops_of(reading.raw),
        "builds_on": await _builds_on(host, reading),
        "questions": await _waiting(host, [one for one in ids if one in about]),
        "report": await report_status(host, reading, ids),
    }


def _branch(info: ConversationInfo, root: str) -> dict[str, Any]:
    return {
        "session_id": info.id,
        "title": info.title,
        "agent": info.agent,
        "relation": "root" if info.id == root else _RELATIONS.get(info.origin, "delegated"),
        "parent_session_id": info.parent,
        "fork_of_session_id": info.parent if info.origin is ConversationOrigin.fork else "",
        "workflow_step": info.step,
        "node_folder": info.folder,
        "handle": info.task,
        "task_status": str(info.state or ""),
        "note": info.note,
    }


async def _views(host: PluginHost, reading: Reading) -> list[dict[str, Any]]:
    """The dashboards attached to the study, the first conversation's first."""

    rows, published = [], {}
    root = reading.root["branch"]
    for entry in reading.entries:
        if entry["type"] != "view" or entry["status"] != "recorded":
            continue
        owner, fields = entry["branch"], entry["fields"]
        if owner not in published:
            published[owner] = await dashboards(host, owner)
        found = published[owner].get(str(fields.get("dashboard_id") or ""))
        rows.append(
            {
                "entry": entry["id"],
                "session_id": owner,
                "title": fields.get("title", ""),
                "purpose": fields.get("purpose", ""),
                "serves": [row["to"] for row in entry["links"]],
                "created_at": entry["created_at"],
                "dashboard_id": fields.get("dashboard_id", ""),
                "artifact_id": found.id if found else "",
            }
        )
    return sorted(rows, key=lambda row: (row["session_id"] != root, row["created_at"]))


async def _builds_on(host: PluginHost, reading: Reading) -> list[dict[str, Any]]:
    """What the study's questions start from in earlier studies of the workspace."""

    rows = []
    for entry in reading.entries:
        for link in entry["links"]:
            if link["relation"] != "builds_on":
                continue
            try:
                target = await host.records.get(link["to"])
                first = await host.records.get(target.group)
            except HostError:
                continue  # it was rewound
            rows.append(
                {
                    "from": entry["id"],
                    "entry": target.id,
                    "type": target.kind,
                    "study": target.group,
                    "session_id": first.conversation,
                    "question": str(first.body.get("statement") or ""),
                    "summary": summary_of({"fields": dict(target.body)}),
                }
            )
    return rows


async def _waiting(host: PluginHost, conversations: list[str]) -> list[dict[str, Any]]:
    """The questions from the study's conversations that wait for the person."""

    rows = []
    for conversation in conversations:
        try:
            tasks = await host.tasks.query(
                sort=TaskSort.question, running=True, conversation=conversation
            )
        except HostError:
            tasks = await host.tasks.query(sort=TaskSort.question, running=True)
        rows += [
            {
                "handle": task.id,
                "session_id": task.conversation,
                "prompt": task.question,
                "options": [{"label": option, "value": option} for option in task.options],
                "check": next(iter(task.about), ""),
                "asked_at": task.started_at,
            }
            for task in tasks
            if task.conversation == conversation
        ]
    return sorted(rows, key=lambda row: row["asked_at"])


@view_data("call")
async def call(request: dict, host: PluginHost) -> dict[str, Any]:
    """What a cited call ran and where, with the files it read and made."""

    ref, conversation = str(request["ref"]), str(request.get("conversation") or "")
    for found in await host.calls.query(conversation=conversation):
        if found.ref == ref or found.ref.endswith("/" + ref):
            return _facts(found)
    raise LookupError("The call is not in the conversation any more.")


def _facts(call: CallRecord) -> dict[str, Any]:
    return {
        "environment": dict(call.environment),
        "files": [
            {
                "direction": str(use.edge),
                "artifact_id": use.artifact,
                "path": use.path,
                "sha256": use.sha256,
                "command": use.command,
            }
            for use in call.artifacts
        ],
    }


@view_data("calls")
async def calls(request: dict, host: PluginHost) -> dict[str, Any]:
    """`call` for every call the study cites, by its id: what a saved copy of the page reads."""

    return await _cited(host, (await _study(host)).get("entries") or [])


async def _cited(host: PluginHost, entries: list[dict[str, Any]]) -> dict[str, Any]:
    wanted: dict[str, set[str]] = {}
    for entry in entries:
        fields = entry["fields"]
        named = [(row.get("call_id"), row.get("session")) for row in fields.get("lineage") or ()]
        named += [(row.get("analysis_call"), "") for row in (fields, *(fields.get("claims") or ()))]
        for name, where in named:
            conversation, _, one = str(name or "").removeprefix("call:").rpartition("/")
            if one:
                wanted.setdefault(conversation or where or entry["branch"], set()).add(one)
    found = {}
    for conversation, names in wanted.items():
        try:
            ran = await host.calls.query(conversation=conversation)
        except HostError:
            continue  # the conversation is gone, and what it wrote is read all the same
        by_id = {call.ref.rpartition("/")[2]: call for call in ran}
        found |= {name: _facts(by_id[name]) for name in names if name in by_id}
    return found


@view_data("export")
async def export(request: dict, host: PluginHost) -> dict[str, Any] | None:
    """What an exported conversation has of its study: the text to read, and all of it as data."""

    found = await _study(host)
    if not found["in_study"]:
        return None
    return {
        "text": text_of_study(found),
        "data": {**found, "calls": await _cited(host, found["entries"])},
    }


@view_data("rows")
async def study_rows(request: dict, host: PluginHost) -> list[dict[str, Any]]:
    """The rows of a study, by its address: `study://<study>/measurements`, `/entries`, `/checks` or
    `/records/<view>`."""

    uri = str(request["uri"])
    match = STUDY_URI.match(uri)
    if match is None:
        raise ValueError(
            f"{uri} is no source of a study: give study://<study>/measurements, /entries, /checks "
            "or /records/<view>"
        )
    reading = await Log(host).read(match["study"])
    if not reading.raw:
        raise LookupError(f"There is no study {match['study']} in this workspace.")
    names = human_entry_labels(reading.entries) if match["source"] == "entries" else {}
    titles = {name: info.title or name for name, info in reading.branches.items()}
    if match["source"] == "measurements":
        return rows_of_measurements(reading.entries, titles)
    if match["source"] == "checks":
        return rows_of_checks(reading.entries, titles)
    if match["source"] == "entries":
        rows = rows_of_entries(reading.entries, titles)
        return [{**row, "name": names.get(row["id"], "")} for row in rows]
    newest: dict[tuple[str, str], Any] = {}
    for conversation in reading.branches:
        for given in await host.calls.view_rows(match["view"], conversation=conversation):
            item = (given.group or conversation, given.key)
            if item not in newest or given.at >= newest[item][0].at:
                newest[item] = (given, conversation)
    return [
        {
            **row,
            "group": group,
            "key": key,
            "session_id": conversation,
            "branch": titles.get(conversation, conversation),
            "recorded_at": given.at,
        }
        for (group, key), (given, conversation) in newest.items()
        for row in given.rows
    ]


__all__ = ["call", "calls", "export", "study", "study_rows"]
