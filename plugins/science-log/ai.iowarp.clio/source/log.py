"""The study log, on ``host.records``.

An entry is a record: its type is the ``kind``, its fields the ``body``, its study the ``group``,
which has the id of the study's first question. Nothing is edited: a change of status is a
``status`` record, a relation added later a ``link``, and a write the log refused or the person
said no to a ``stop``. A decision that rests on what the study holds is written with the
revision it was read at, so nothing can come between.

Every conversation of a study reads the whole of it and writes its own entries. A conversation is
in the study it first wrote to, else in that of its tree, else in that of the one it was forked
from.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any

from clio import PluginHost
from clio.host import (
    OWN_GROUP,
    AnsweredBy,
    ArtifactEdge,
    ArtifactVersion,
    CallRecord,
    CallStatus,
    ConversationInfo,
    HostError,
    HostReason,
    NewRecord,
    PlanStatus,
    Record,
    RecordLink,
    RecordScope,
    TaskHandle,
    TaskState,
)

from .checks import derive, gate_conclusion
from .entries import (
    CROSS_STUDY_RELATIONS,
    DEFAULT_STATUS,
    LATER_RELATIONS,
    LINKS,
    META_TYPES,
    RAN_RELATION,
    STATUSES,
    EntryRejected,
    normalize_links,
    validate_fields,
)
from .runs import ACTIVE, ENDED, NOT_A_RUN, UNKNOWN

type Entry = dict[str, Any]

#: Links of a record that are not links of the entry: what it needs to still be there.
_NEEDS = frozenset({"call", "names"})
#: How often a decision is made again when another branch wrote meanwhile.
_TRIES = 8


def entry_of(record: Record) -> Entry:
    """A record as an entry, the form the rules and the page read."""

    body = dict(record.body)
    links = [
        {"relation": link.relation, "to": link.to}
        for link in record.links
        if record.kind not in META_TYPES and link.relation not in _NEEDS
    ]
    # An earlier study is named in the body: a rewind there takes nothing from this one.
    links += [
        {"relation": relation, "to": to}
        for relation in CROSS_STUDY_RELATIONS
        for to in body.pop(relation, ())
    ]
    return {
        "id": record.id,
        "study": record.group,
        "branch": record.conversation,
        "session": record.conversation,
        "type": record.kind,
        "fields": body,
        "links": links,
        "status": DEFAULT_STATUS.get(record.kind, "recorded"),
        "created_at": record.created_at,
        "invocation": record.call.rpartition("/")[2],
    }


def applied(entries: list[Entry]) -> list[Entry]:
    """The findings among ``entries`` with changes of status and later links applied."""

    by_id = {entry["id"]: entry for entry in entries}
    status: dict[str, Entry] = {}
    later: dict[str, list[dict[str, str]]] = {}
    runs: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        fields = entry["fields"]
        if entry["type"] == "status":
            target = by_id.get(fields["entry"])
            of_runs = target is not None and target["type"] == "experiment"
            if not of_runs or fields.get("status") in STATUSES["experiment"]:
                status[fields["entry"]] = entry
        elif entry["type"] == "link" and fields["relation"] == RAN_RELATION:
            runs.setdefault(fields["from"], []).append(
                {"call": fields["to"], "by": entry["id"], **(fields.get("run") or {})}
            )
        elif entry["type"] == "link":
            later.setdefault(fields["from"], []).append(
                {"relation": fields["relation"], "to": fields["to"], "by": entry["id"]}
            )
    out = []
    for entry in entries:
        if entry["type"] in META_TYPES:
            continue
        found = {**entry, "links": [*entry["links"], *later.get(entry["id"], [])]}
        if entry["id"] in runs:
            found["runs"] = runs[entry["id"]]
        if (change := status.get(entry["id"])) is not None:
            fields = change["fields"]
            found |= {
                "status": fields["status"],
                "status_reason": fields["reason"],
                "status_at": change["created_at"],
                "status_branch": change["branch"],
            }
            if fields.get("answered_by"):
                found["status_by"] = fields["answered_by"]
        out.append(found)
    return out


def stops_of(entries: list[Entry]) -> list[dict[str, Any]]:
    """The writes the log refused and the decisions about checks, in order."""

    rows = []
    for entry in entries:
        fields = entry["fields"]
        by = fields.get("answered_by")
        if entry["type"] != "stop" and not (entry["type"] == "status" and by):
            continue
        refused = entry["type"] == "stop"
        rows.append(
            {
                "id": entry["id"],
                "kind": "decision" if by else "stop",
                "attempted": fields.get("attempted" if refused else "decision", ""),
                "reason": fields.get("reason", ""),
                "message": fields.get("message", "") if refused else "",
                "checks": list(fields.get("checks") or []) if refused else [fields["entry"]],
                "approved": (False if by else None) if refused else True,
                "answered_by": by,
                "question": fields.get("question", ""),
                "branch": entry["branch"],
                "at": entry["created_at"],
            }
        )
    return rows


@dataclass(frozen=True)
class Reading:
    """A study as it was read.

    Attributes:
        id: The study.
        raw: Every entry, in the order they were written.
        entries: The findings, with status, links and what is derived from them.
        branches: What each conversation of the study is.
        revision: Of the records it was read from.
    """

    id: str
    raw: list[Entry]
    entries: list[Entry]
    branches: Mapping[str, ConversationInfo] = field(default_factory=dict)
    revision: str = ""

    @property
    def root(self) -> Entry:
        """The question that started it."""

        return next(entry for entry in self.entries if entry["id"] == self.id)

    @property
    def visible(self) -> dict[str, Entry]:
        """The raw entries by id."""

        return {entry["id"]: entry for entry in self.raw}

    def standing(self, wanted: str) -> Entry | None:
        """The finding with this id."""

        return next((entry for entry in self.entries if entry["id"] == wanted), None)


@dataclass(frozen=True)
class Decision:
    """The person's answer when a write needed one."""

    approved: bool
    answered_by: dict[str, str]
    question: str

    def fields(self) -> dict[str, Any]:
        """What the record of it says."""

        return {"answered_by": self.answered_by, "question": self.question}


#: Held while one write is decided and recorded.
_WRITING = Lock()


@asynccontextmanager
async def _one_at_a_time() -> AsyncIterator[None]:
    """An agent writes many entries with one message, and each is decided on the study as the one
    before it left it. The calls may run on loops of their own, so this waits without holding one."""

    while not _WRITING.acquire(blocking=False):
        await asyncio.sleep(0.005)
    try:
        yield
    finally:
        _WRITING.release()


class Log:
    """The study log for one run of the plugin's code."""

    def __init__(self, host: PluginHost) -> None:
        self.host = host

    # ---- which study -----------------------------------------------------------------

    async def study_of(self) -> str:
        """The study this conversation is in; empty for none."""

        records, session = self.host.records, self.host.session
        for record in await records.query():
            if record.group:
                return record.group
        for group in await records.groups("question", scope=RecordScope.tree):
            return group.id
        origin, seen = session.fork_origin, set()
        while origin and origin not in seen:
            seen.add(origin)
            for group in await records.groups("question", conversation=origin):
                return group.id
            try:
                origin = (await session.about(origin)).parent
            except HostError:
                break
        return ""

    async def workspace_studies(self) -> list[str]:
        """The studies of the workspace, the oldest first."""

        return [group.id for group in await self.host.records.groups("question")]

    async def named(self, wanted: str) -> str:
        """This conversation's study, or the one of the workspace that ``wanted`` names."""

        own = await self.study_of()
        if wanted and wanted != own:
            if wanted in await self.workspace_studies():
                return wanted
            raise EntryRejected(
                "study_not_found",
                f"no study {wanted!r} in this workspace (list_studies lists them)",
            )
        if not own:
            raise EntryRejected(
                "study_missing",
                "this session is not in a study: name one of the workspace's studies in "
                "filter.study (list_studies lists them)",
            )
        return own

    # ---- reading ---------------------------------------------------------------------

    async def read(self, study: str) -> Reading:
        """The whole study, whichever conversation wrote it."""

        page = await self.host.records.query(group=study)
        raw = [entry_of(record) for record in page]
        branches = {
            name: found
            for name in dict.fromkeys(entry["branch"] for entry in raw)
            if (found := await self._about(name)) is not None
        }
        found = applied(raw)
        entries = derive(found, runs=await self._runs(found), branches=branches)
        return Reading(study, raw, entries, branches, page.revision)

    async def _about(self, conversation: str) -> ConversationInfo | None:
        try:
            return await self.host.session.about(conversation)
        except HostError:
            return None  # it is gone, and its entries are read all the same

    async def _runs(self, entries: list[Entry]) -> dict[str, str]:
        """How far each call is that a ``ran`` link names."""

        claims = {str(run["call"]): run for entry in entries for run in entry.get("runs") or ()}
        states: dict[str, str] = {}
        for conversation in dict.fromkeys(_conversation(ref) for ref in claims):
            here = {ref: run for ref, run in claims.items() if _conversation(ref) == conversation}
            try:
                tasks = await self.host.tasks.query(conversation=conversation)
            except HostError:
                tasks = ()
            work = {task.id: task for task in tasks if task.question == ""}
            by_call = {task.call: task for task in work.values() if task.call}
            waiting = {}
            for ref, run in here.items():
                task = by_call.get(ref) or work.get(str(run.get("handle") or ""))
                if task is not None:
                    states[ref] = _state(task)
                elif run.get("handle"):
                    states[ref] = UNKNOWN  # started under a task that cannot be read now
                elif run.get("settled"):
                    states[ref] = ENDED
                else:
                    waiting[ref] = run
            if waiting:
                states |= await self._calls_state(conversation, waiting)
        return states

    async def _calls_state(self, conversation: str, refs: Mapping[str, Any]) -> dict[str, str]:
        try:
            calls = {
                call.ref: call for call in await self.host.calls.query(conversation=conversation)
            }
        except HostError:
            calls = {}
        running = {ref for ref, call in calls.items() if call.status is CallStatus.running}
        return {ref: ACTIVE if ref in running else ENDED for ref in refs}

    # ---- writing ---------------------------------------------------------------------

    async def _decide(self, make: Callable[[Reading | None], Awaitable[list[NewRecord]]]) -> Entry:
        """Write what ``make`` decides from the study as it is, again when it changed meanwhile."""

        async with _one_at_a_time():
            return await self._decided(make)

    async def _decided(self, make: Callable[[Reading | None], Awaitable[list[NewRecord]]]) -> Entry:
        study = await self.study_of()
        left = _TRIES
        while True:
            reading = await self.read(study) if study else None
            records = await make(reading)
            left -= 1
            try:
                written = await self.host.records.append_all(
                    records, revision=reading.revision if reading else ""
                )
            except HostError as exc:
                if exc.reason is not HostReason.records_changed or not left:
                    raise
            else:
                return entry_of(written[0])

    async def write(
        self, entry_type: str, fields: Any, links: Any, decision: Decision | None = None
    ) -> Entry:
        """Validate and record one finding, or raise :class:`EntryRejected`."""

        clean = validate_fields(entry_type, fields)
        rows = normalize_links(entry_type, links)
        if entry_type == "observation":
            _check_outcome_pair(clean, rows)
        if entry_type == "check":
            clean = await self._bind_plan_item(clean)
        if entry_type == "view":
            clean["dashboard_id"] = await self._dashboard(clean)
        needs: list[RecordLink] = []
        if entry_type == "observation":
            clean, needs = await self.observed(clean)

        async def make(reading: Reading | None) -> list[NewRecord]:
            local = [row for row in rows if row["relation"] not in CROSS_STUDY_RELATIONS]
            if reading is None:
                if entry_type != "question" or local:
                    raise EntryRejected(
                        "study_missing",
                        "write the study's question first: this session is not in a study",
                    )
            else:
                if clean.get("budget") is not None:
                    raise EntryRejected(
                        "budget_not_root", "only a study's root question declares a budget"
                    )
                _check_links(entry_type, local, reading.visible)
            earlier = await self._earlier(entry_type, rows, reading.id if reading else "")
            named = list(needs)
            if entry_type == "conclusion" and reading is not None:
                question = next(row["to"] for row in rows if row["relation"] == "question")
                for claim in clean["claims"]:
                    _check_cited(claim["cites"], reading.visible)
                    named += [RecordLink("names", cited) for cited in claim["cites"]]
                try:
                    gate_conclusion(reading.entries, question, clean)
                except EntryRejected as refused:
                    await self.record_stop("conclusion", refused, reading.id, question=question)
                    raise
            if entry_type == "observation" and reading is not None:
                _charge(reading, clean)
            old = [row["to"] for row in local if row["relation"] == "supersedes"]
            if reading is not None and old and _outcomes(reading, old[0]):
                await self._require_approval(reading.id, "supersede", old, decision)
            made = NewRecord(
                entry_type,
                {**clean, **earlier},
                (*(RecordLink(row["relation"], row["to"]) for row in local), *named),
                group=reading.id if reading else OWN_GROUP,
            )
            return [made, *(self._replaced(made, name, decision) for name in old)]

        return await self._decide(make)

    @staticmethod
    def _replaced(check: NewRecord, old: str, decision: Decision | None) -> NewRecord:
        """The status of a check that ``check`` takes the place of."""

        body: dict[str, Any] = {
            "entry": old,
            "status": "superseded",
            "reason": "A newer check took its place",
        }
        if decision is not None:
            body |= {"decision": "supersede", **decision.fields()}
        return NewRecord("status", body, (RecordLink("names", old),), group=check.group)

    async def link(self, source: str, relation: str, target: str) -> Entry:
        """Add a relation between two entries, or from an experiment to a run of it."""

        if relation not in LATER_RELATIONS:
            raise EntryRejected(
                "link_relation_invalid",
                f"relation must be one of {', '.join(sorted(LATER_RELATIONS))}",
            )
        fields: dict[str, Any] = {"from": source, "relation": relation, "to": target}
        named = [RecordLink("names", source)]
        if relation == RAN_RELATION:
            call = await self._call(target)
            fields |= {
                "to": call.ref,
                "run": {
                    "tool": call.tool,
                    "started_at": call.started_at,
                    "handle": call.task,
                    "settled": call.status is not CallStatus.running,
                },
            }
            named.append(RecordLink("call", call.ref))
        else:
            named.append(RecordLink("names", target))

        async def make(reading: Reading | None) -> list[NewRecord]:
            visible = _in_study(reading, source, *([] if relation == RAN_RELATION else [target]))
            if relation == RAN_RELATION and visible[source]["type"] != "experiment":
                raise EntryRejected(
                    "run_link_needs_experiment",
                    f"{source!r} is a {visible[source]['type']}: a run is linked to the "
                    "experiment it runs",
                )
            return [NewRecord("link", fields, tuple(named), group=reading.id)]  # type: ignore[union-attr]

        return await self._decide(make)

    async def set_status(
        self, target: str, status: str, reason: str, decision: Decision | None = None
    ) -> Entry:
        """Record a change of status of an entry."""

        if not str(reason or "").strip():
            raise EntryRejected("status_reason_missing", "a status change gives its reason")

        async def make(reading: Reading | None) -> list[NewRecord]:
            entry = _in_study(reading, target)[target]
            _check_status(entry, status)
            body: dict[str, Any] = {"entry": target, "status": status, "reason": reason}
            attempted = _asks(reading, entry, status)  # type: ignore[arg-type]
            if attempted:
                await self._require_approval(reading.id, attempted, [target], decision)  # type: ignore[union-attr]
                assert decision is not None
                body |= {"decision": attempted, **decision.fields()}
            return [
                NewRecord("status", body, (RecordLink("names", target),), group=reading.id)  # type: ignore[union-attr]
            ]

        return await self._decide(make)

    async def record_stop(
        self,
        attempted: str,
        refused: EntryRejected,
        study: str = "",
        decision: Decision | None = None,
        *,
        question: str = "",
    ) -> None:
        """Put a refused write on the study's record; nothing outside a study."""

        group = study or await self.study_of()
        if not group:
            return
        body: dict[str, Any] = {
            "attempted": attempted,
            "reason": refused.reason,
            "message": str(refused),
            "checks": list(refused.checks),
            **({"question_entry": question} if question else {}),
            **(decision.fields() if decision is not None else {}),
        }
        named = [*refused.checks, *([question] if question else [])]
        await self.host.records.append(
            "stop", body, links=[RecordLink("names", name) for name in named], group=group
        )

    # ---- the person ------------------------------------------------------------------

    async def ask_for_write(self, entry_type: str, fields: Any, links: Any) -> Decision | None:
        """Ask the person when the write changes a check that already has a result."""

        if entry_type != "check":
            return None
        try:
            clean = await self._bind_plan_item(validate_fields(entry_type, fields))
            rows = normalize_links(entry_type, links)
        except EntryRejected:
            return None  # the write itself refuses it, with its reason
        old = next((row["to"] for row in rows if row["relation"] == "supersedes"), "")
        study = await self.study_of()
        if not old or not study:
            return None
        reading = await self.read(study)
        entry, runs = reading.standing(old), _outcomes(reading, old)
        if entry is None or entry["type"] != "check" or not runs:
            return None
        return await self._ask(
            f"Change check {entry['fields'].get('statement')!r} to {clean['statement']!r} (from: "
            f"{clean['basis']}). The check already has {runs} recorded "
            f"outcome{'s' if runs != 1 else ''}. Allow?",
            old,
        )

    async def ask_for_status(self, target: str, status: str, reason: str) -> Decision | None:
        """Ask the person before a check is waived, or withdrawn after a result."""

        study = await self.study_of()
        reading = await self.read(study) if study else None
        entry = reading.standing(target) if reading else None
        if reading is None or entry is None or entry["type"] != "check":
            return None
        if not (attempted := _asks(reading, entry, status)):
            return None
        why = str(reason).strip().rstrip(".")
        return await self._ask(
            f"{attempted.capitalize()} check {entry['fields'].get('statement')!r}: {why}. Allow?",
            target,
        )

    async def _ask(self, question: str, check: str) -> Decision:
        answer = await self.host.questions.ask(
            question, options=("Yes", "No"), approves=("Yes",), always=True, about=[check]
        )
        by = (
            {"kind": "policy", "policy": "unattended"}
            if answer.answered_by is AnsweredBy.policy
            else {"kind": "person", "id": answer.responder}
        )
        return Decision(answer.approved, by, question)

    async def _require_approval(
        self, study: str, attempted: str, checks: list[str], decision: Decision | None
    ) -> None:
        if decision is None:
            raise EntryRejected(
                "approval_required",
                "this change to a check needs the person's answer, which the tool asks for",
                checks=checks,
            )
        if decision.approved:
            return
        refused = EntryRejected(
            "not_approved",
            "the person did not allow it: the check stays as it is",
            checks=checks,
        )
        await self.record_stop(attempted, refused, study, decision)
        raise refused

    # ---- what a write names ----------------------------------------------------------

    async def _bind_plan_item(self, fields: dict[str, Any]) -> dict[str, Any]:
        """A check that is an item of the plan's checklist takes the item's text."""

        number = fields.get("plan_item")
        if number is None:
            return fields
        plan = await self.host.session.plan()
        if plan is None or plan.status not in (PlanStatus.approved, PlanStatus.active):
            raise EntryRejected(
                "plan_missing",
                "a check names a plan_item of an approved plan, and this conversation has "
                "none that is approved or active",
            )
        items = plan.checklist
        if not 1 <= int(number) <= len(items):
            raise EntryRejected(
                "plan_item_unknown",
                f"the plan's acceptance checklist has {len(items)} item"
                f"{'s' if len(items) != 1 else ''}; there is no item {number}",
            )
        return {**fields, "statement": items[int(number) - 1]}

    async def _dashboard(self, fields: dict[str, Any]) -> str:
        """The report id of a dashboard this conversation published."""

        wanted = str(fields.get("dashboard_id") or "").removeprefix("artifact://").strip()
        if not wanted:
            raise EntryRejected(
                "view_needs_dashboard",
                "a view attaches a dashboard: build it with the create-dashboard skill, "
                "publish it with publish_dashboard_report, and give its report id as "
                "dashboard_id",
            )
        for name, version in (await dashboards(self.host, self.host.session.id)).items():
            if wanted in (name, version.id):
                return name
        raise EntryRejected(
            "view_dashboard_missing",
            f"this session published no dashboard {wanted!r}: publish it with "
            "publish_dashboard_report first; a view attaches a dashboard of the session "
            "that writes it",
        )

    async def _earlier(
        self, entry_type: str, rows: list[dict[str, str]], study: str
    ) -> dict[str, list[str]]:
        """What the entry starts from in earlier studies of the workspace, by relation."""

        found: dict[str, list[str]] = {}
        for row in rows:
            relation, to = row["relation"], row["to"]
            if relation not in CROSS_STUDY_RELATIONS:
                continue
            try:
                target = await self.host.records.get(to)
            except HostError as exc:
                raise EntryRejected(
                    "link_target_unknown",
                    f"{to!r} is not an entry of another study in this workspace: builds_on "
                    "names the conclusion or the question a new study starts from",
                ) from exc
            if study and target.group == study:
                raise EntryRejected(
                    "link_target_unknown",
                    f"{to!r} is in this same study ({study!r}), whereas builds_on links to an "
                    "earlier study in this workspace; when a new question changes or follows up "
                    "an earlier question in the same study, link that question with reframes",
                )
            if target.kind not in (types := LINKS[entry_type][relation][0]):
                raise EntryRejected(
                    "link_target_type",
                    f"{relation!r} links to a {' or '.join(sorted(types))}, not a {target.kind}",
                )
            found.setdefault(relation, []).append(to)
        return found

    async def _call(self, reference: str) -> CallRecord:
        try:
            return await self.host.calls.resolve(reference)
        except HostError as exc:
            if exc.reason is HostReason.call_outside:
                raise EntryRejected(
                    "lineage_call_outside_branch",
                    f"{reference!r} is a call of another branch: cite calls you or your "
                    "delegates made",
                ) from exc
            raise EntryRejected(
                "lineage_call_unknown", f"{reference!r} is not a recorded call"
            ) from exc

    async def observed(self, fields: dict[str, Any]) -> tuple[dict[str, Any], list[RecordLink]]:
        """``fields`` with what CLIO recorded of the cited calls: what they ran, the files they
        read and made, and the values and the verdict copied from their results."""

        if not fields.get("from_calls"):
            raise EntryRejected(
                "lineage_missing", "an observation cites the recorded calls behind it in from_calls"
            )
        calls: dict[str, CallRecord] = {}
        for reference in fields["from_calls"]:
            call = await self._call(reference)
            if call.status is CallStatus.running:
                raise EntryRejected(
                    "call_still_running",
                    f"{call.ref} is still running; its result is not in yet",
                )
            calls[_id(call.ref)] = call
        measurements = []
        for row in fields.get("measurements") or []:
            if source := row.get("source"):
                cited = calls.get(_id(source["call"]))
                if cited is None:
                    raise EntryRejected(
                        "measurement_call_uncited",
                        f"measurement {row['metric']!r} names a call the observation does not cite",
                    )
                row = {**row, "value": await self._field(cited, source["field"])}
            measurements.append(row)
        made = {
            **fields,
            "measurements": measurements,
            "lineage": [_ran(call) for call in calls.values()],
            "artifacts": [row for call in calls.values() for row in _files(call)],
        }
        if named := fields.get("outcome"):
            made["outcome"] = await self._outcome(named, calls)
        return made, [RecordLink("call", call.ref) for call in calls.values()]

    async def _field(self, call: CallRecord, path: str) -> Any:
        try:
            return await self.host.calls.field(call.ref, path)
        except HostError as exc:
            raise EntryRejected("measurement_field_unknown", str(exc)) from exc

    async def _outcome(
        self, named: dict[str, str], calls: Mapping[str, CallRecord]
    ) -> dict[str, Any]:
        call = calls.get(_id(named["call"]))
        if call is None:
            raise EntryRejected(
                "outcome_call_uncited",
                f"the outcome names {named['call']!r}, a call the observation does not cite in "
                "from_calls",
            )
        raw = await self._field(call, named["field"])
        value = outcome_value(raw, named["field"])
        if value is None:
            shown = json.dumps(raw, default=str)
            raise EntryRejected(
                "outcome_value_invalid",
                f"{named['field']!r} of {named['call']} holds "
                f"{shown if len(shown) <= 80 else shown[:79] + '…'}, which is not a verdict: an "
                "outcome is true or false, the text pass, fail or inconclusive, or a process's "
                "exit_code",
            )
        return {"call": call.ref, "field": named["field"], "value": value, "raw": raw}


async def dashboards(host: PluginHost, conversation: str) -> dict[str, ArtifactVersion]:
    """The dashboards ``conversation`` published, by their report id."""

    ending = ".dashboard.json"
    return {
        name.removesuffix(ending): version
        for version in await host.artifacts.query(conversation=conversation)
        if (name := version.path.replace("\\", "/").rpartition("/")[2]).endswith(ending)
    }


def outcome_value(value: Any, field_path: str) -> str | None:
    """A result's value as the outcome of a check, or ``None`` when it is no verdict."""

    if isinstance(value, bool):
        return "pass" if value else "fail"
    if isinstance(value, str):
        word = value.strip().lower()
        return word if word in {"pass", "fail", "inconclusive"} else None
    leaf = field_path.replace("/", ".").rpartition(".")[2]
    if leaf == "exit_code" and isinstance(value, int):
        return "pass" if value == 0 else "fail"
    return None


def _conversation(ref: str) -> str:
    return ref.removeprefix("call:").rpartition("/")[0]


def _id(ref: str) -> str:
    return ref.rpartition("/")[2].removeprefix("call:")


def _state(task: TaskHandle) -> str:
    if task.state in (TaskState.running, TaskState.waiting):
        return ACTIVE
    if task.state is TaskState.not_started:
        return NOT_A_RUN
    return UNKNOWN if task.state is TaskState.unknown else ENDED


def _ran(call: CallRecord) -> dict[str, Any]:
    return {
        "call_id": _id(call.ref),
        "tool": call.tool,
        "args": dict(call.arguments),
        "started_at": call.started_at,
        "completed_at": call.completed_at,
        "result_sha256": call.sha256,
        "reference": call.ref,
        "session": call.conversation,
        "agent": call.agent,
        "model": call.model,
    }


def _files(call: CallRecord) -> list[dict[str, Any]]:
    rows = []
    for use in call.artifacts:
        row: dict[str, Any] = {
            "call_id": _id(call.ref),
            "direction": str(use.edge),
            "sha256": use.sha256,
        }
        if use.edge is ArtifactEdge.script:
            rows.append({**row, "cmd": use.command})
            continue
        name = use.path.replace("\\", "/").rpartition("/")[2]
        rows.append(
            {
                **row,
                "artifact_id": use.artifact,
                "version": use.version,
                "path": use.path,
                "name": name,
            }  # fmt: skip
        )
    return rows


def _outcomes(reading: Reading, check: str) -> int:
    """How many results a check has."""

    return sum(
        entry["type"] == "observation"
        and bool(entry["fields"].get("outcome"))
        and any(row["relation"] == "check" and row["to"] == check for row in entry["links"])
        for entry in reading.raw
    )


def _asks(reading: Reading, check: Entry, status: str) -> str:
    """What the person is asked for before ``status`` is given to a check; empty: nothing."""

    if check["type"] != "check":
        return ""
    if status == "waived":
        return "waive"
    return "withdraw" if status == "withdrawn" and _outcomes(reading, check["id"]) else ""


def _in_study(reading: Reading | None, *targets: str) -> dict[str, Entry]:
    if reading is None:
        raise EntryRejected("study_missing", "this session is not in a study")
    for target in targets:
        if target not in reading.visible:
            raise EntryRejected("entry_unknown", f"{target!r} is not an entry of this study")
    return reading.visible


def _check_status(entry: Entry, status: str) -> None:
    kind = entry["type"]
    allowed = STATUSES.get(kind, frozenset())
    if status not in allowed:
        listed = ", ".join(sorted(allowed))
        raise EntryRejected(
            "status_invalid",
            f"a {kind} is one of {listed}"
            if kind != "experiment"
            else "an experiment's running, unknown, awaiting_verdict and done states come from "
            f"its runs and verdict; set_status only records {listed}",
        )
    if kind == "check" and status == "superseded":
        raise EntryRejected(
            "status_invalid",
            "a check is superseded by writing the check that replaces it, with a supersedes link",
        )


def _check_outcome_pair(fields: dict[str, Any], rows: list[dict[str, str]]) -> None:
    linked = any(row["relation"] == "check" for row in rows)
    if fields.get("outcome") and not linked:
        raise EntryRejected(
            "outcome_without_check",
            "an outcome is the verdict of a check: link the check this run decides",
        )
    if linked and not fields.get("outcome"):
        raise EntryRejected(
            "outcome_missing",
            "an observation that links a check names its verdict: outcome {call, field}, "
            "the field of a cited call's result that holds it. The log copies the value",
        )


def _check_links(
    entry_type: str, rows: Sequence[dict[str, str]], visible: Mapping[str, Entry]
) -> None:
    for row in rows:
        target = visible.get(row["to"])
        if target is None:
            raise EntryRejected(
                "link_target_unknown", f"{row['to']!r} is not an entry of this study"
            )
        types = LINKS[entry_type][row["relation"]][0]
        if target["type"] not in types:
            raise EntryRejected(
                "link_target_type",
                f"{row['relation']!r} links to a {' or '.join(sorted(types))}, "
                f"not a {target['type']}",
            )


def _check_cited(cites: list[str], visible: Mapping[str, Entry]) -> None:
    for cited in cites:
        if cited not in visible:
            raise EntryRejected(
                "citation_unknown", f"claim cites {cited!r}, which is not an entry here"
            )


def _charge(reading: Reading, fields: dict[str, Any]) -> None:
    """Refuse an observation without its cost, or over what is left of a declared budget."""

    budget = reading.visible[reading.id]["fields"].get("budget")
    if not budget:
        return
    amount, unit, cost = float(budget["amount"]), budget["unit"], fields.get("cost")
    if cost is None:
        raise EntryRejected(
            "cost_missing",
            f"this study has a budget of {amount:g} {unit}: an observation states its cost",
        )
    spent = sum(
        float(entry["fields"].get("cost") or 0)
        for entry in reading.raw
        if entry["type"] == "observation"
    )
    if spent + float(cost) > amount:
        raise EntryRejected(
            "budget_exhausted",
            f"the study's budget of {amount:g} {unit} has {amount - spent:g} left; this "
            f"observation costs {cost}",
        )


__all__ = ["Decision", "Log", "Reading", "dashboards", "entry_of", "outcome_value", "stops_of"]
