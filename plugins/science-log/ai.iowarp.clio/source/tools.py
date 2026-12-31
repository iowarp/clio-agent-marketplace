"""The agent's tools: writing the study, reading it, its measurements as a file, its report.

A refusal is a result with ``accepted: false`` and a ``reason``; the log never judges whether a
claim is right.
"""

import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from clio import PluginHost, tool
from clio.host import HostError, HostReason
from pydantic import Field

from .entries import EntryRejected
from .log import Log, Reading, stops_of
from .report import start_report
from .rows import measurement_rows
from .runs import run_count
from .unsettled import open_conflicts, said, said_conflicts, undecided_after_conclusion

type Kind = Literal[
    "question",
    "hypothesis",
    "experiment",
    "observation",
    "evidence",
    "reframe",
    "conclusion",
    "conflict",
    "view",
    "check",
]
type Relation = Literal[
    "supports", "refutes", "relates_to", "cites", "derived_from", "answers", "merges", "ran"
]

_PENDING = {
    "accepted": False,
    "reason": "approval_pending",
    "error": "approval_pending: the question to the person is still open",
}


def _summary(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "accepted": True,
        "id": entry["id"],
        "type": entry["type"],
        "study": entry["study"],
        "branch": entry["branch"],
        "status": entry["status"],
    }


def _still_open(reading: Reading, branch: str) -> dict[str, Any]:
    rows = undecided_after_conclusion(reading.entries, branch, branches=reading.branches)
    return {"unsettled": rows, "not_closed": said(rows)} if rows else {}


@tool(title="Record log entry", subject="type", bookkeeping=True, defer=False)
async def log_entry(
    type: Kind,
    fields: Annotated[
        dict[str, Any],
        Field(description="The type's fields, as listed in the tool's description. No others."),
    ],
    host: PluginHost,
    links: Annotated[
        dict[str, Any] | list[Any] | None,
        Field(description="The entries it relates to: {relation: id} or {relation: [ids]}."),
    ] = None,
) -> dict[str, Any]:
    """Write one entry of the study log: one of question, hypothesis, experiment, observation,
    evidence, reframe, conclusion, conflict, view, check. fields hold the type's fields; links
    name the entries it relates to ({relation: id}). Per type: question {statement: str, scope?:
    str, budget?: Budget} links {reframes: question?, builds_on: conclusion|question?[]};
    hypothesis {claim: str, refuting_prediction: str, formula?: str} links {question: question,
    arises_from: evidence|hypothesis|observation?[]}; experiment {method: str, sample_size?:
    int} links {hypothesis: hypothesis}; observation {from_calls?: list[str], result?: str,
    measurements?: list[Measurement], outcome?: Outcome, cost?: float, derived_from?: str,
    environment?: str} links {experiment: experiment, check: check?}; evidence {interpretation:
    str, strength: weak|moderate|strong|inconclusive, analysis_call?: str, seed?: int|str} links
    {observation: observation[], supports: hypothesis?[], refutes: hypothesis?[]}; reframe
    {rationale: str} links {old_question: question, new_question: question, evidence:
    evidence|observation[]}; conclusion {answer?: str, claims: list[Claim], confidence:
    low|medium|high, caveats?: list[str], relation: answers|refutes_premise|replaces,
    unvalidated?: list[str]} links {question: question, merges: conclusion?[]}; conflict
    {description: str} links {between:
    check|conclusion|conflict|evidence|experiment|hypothesis|observation|question|reframe|view[]};
    view {dashboard_id: str, title: str, purpose: str} links {serves: hypothesis|question[]};
    check {statement?: str, role: objective|evidence, method: str, basis: str, kind?: str,
    plan_item?: int} links {serves: experiment|hypothesis|question[], supersedes: check?}. A
    measurement is {metric, value?, source?: {call, field}, unit?, conditions?} (source.field is
    a path into the call's result, such as readings.0.value); a conclusion claim is {text,
    cites, analysis_call?}. An Observation cites the recorded calls behind it in from_calls (the
    call: reference each tool result carries) as each empirical run lands — refuting pilots,
    candidate runs whose repeats disagreed, and confirmation runs alike, so every run the answer
    recounts is in the log; a Conclusion's claims each cite entries. A check states what must
    hold before the run that decides it: role objective is a target on the phenomenon or
    candidate that the person asked the result to reach (absent in measurement, characterization
    or hypothesis-testing studies with no target), while role evidence tests whether the
    measurement, method or model can be trusted (including plan_item checks when no target was
    set); method names the engine and the result field that is the verdict, basis where the
    criterion and its numbers came from; plan_item binds it to that item of the approved plan's
    acceptance checklist and takes the item's text as its statement. An Observation resolves a
    check with a check link and outcome {call, field}: the log copies the verdict from that
    field of the cited call's result (true or false, the text pass, fail or inconclusive, or a
    process's exit_code) and never takes it from your words. An incomplete read of a result is
    not a failed measurement or a repeat run. Record the read limitation separately from the
    check's verdict. Every run stays on the record under its idea: when a check is repeated
    across runs, each repeat is its own observation on that check so passes and failures
    accumulate (state mixed when both occur). A conflict (links: {between: [...]}) records
    disagreement on the same inputs. It starts open; describing a resolution does not change its
    status. conclusion_facts flags any target cited from a passing repeat when other repeats on
    the same inputs failed. A Conclusion is accepted when every check in its scope has an
    outcome, a claim cites a passing run of each objective, and either an evidence check has an
    outcome or unvalidated says what could not be checked here and why. When a run refutes an
    initial hypothesis or surfaces a law or candidate explanation not yet in the study, that new
    explanation is its own hypothesis entry with its own experiment and confirmation
    observations rather than an untested claim placed straight into conclusion. A hypothesis may
    record where it came from (arises_from in links: the observations, evidence or hypotheses
    that prompted it or the ideas it combines); a question may record an earlier question of
    this study that it changes (reframes) or the conclusion or question of an earlier study it
    starts from (builds_on). A view attaches a dashboard this conversation published
    (dashboard_id: the report id publish_dashboard_report returned; build it with the
    create-dashboard skill) to the study; its charts and tables can read
    study://<study>/measurements, /entries, /checks or /records/<name>, which stay current as
    entries arrive. Returns the entry id; a conclusion also returns the entries of the study
    (including helper branches) still open, planned or running (not_closed); a refusal names its
    reason.
    """

    log = Log(host)
    try:
        decision = await log.ask_for_write(type, fields, links)
        entry = await log.write(type, fields, links, decision)
    except EntryRejected as refused:
        return refused.to_dict()
    except HostError as exc:
        if exc.reason is HostReason.stopped:
            return _PENDING
        raise
    result = _summary(entry)
    if type == "conclusion":
        reading = await log.read(entry["study"])
        result |= _still_open(reading, entry["branch"])
        conflicts = open_conflicts(
            reading.entries, concluding_branch=entry["branch"], branches=reading.branches
        )
        if conflicts:
            result |= {
                "open_conflicts": conflicts,
                "open_conflicts_note": said_conflicts(conflicts),
            }
    return result


@tool(title="Link log entries", subject="relation", bookkeeping=True, defer=False)
async def link(from_id: str, relation: Relation, to_id: str, host: PluginHost) -> dict[str, Any]:
    """Add a relation between two entries of the study, such as evidence that supports another branch's
    hypothesis. ran links an experiment to a run of it: to_id is the call: reference its tool
    result carries, linked as the run starts so the experiment shows running while it runs. Only
    runs linked this way count toward its status; calls an observation cites, such as input
    reads or setup, are evidence, not runs.
    """

    try:
        return _summary(await Log(host).link(from_id, relation, to_id))
    except EntryRejected as refused:
        return refused.to_dict()


@tool(title="Update log status", subject="status", bookkeeping=True, defer=False)
async def set_status(entry_id: str, status: str, reason: str, host: PluginHost) -> dict[str, Any]:
    """Record a status change of an entry (for a question: answered or superseded; for a hypothesis:
    supported, refuted or superseded; for a dropped, unrun or superseded experiment: abandoned
    or superseded; deferred for one the person wants kept for later), with the reason. For a
    conflict, use resolved with the evidence that reconciled it, or open while the disagreement
    stands. An incorrect observation can be superseded by a corrected reading of the same run; a
    later run does not supersede an earlier failure. Experiment running, unknown,
    awaiting_verdict and done states come automatically from the runs linked to it and verdicts.
    The entry itself is never edited. Waiving a check (status waived) asks the person first and
    records who answered; so does withdrawing a check that already has an outcome. A no returns
    not_approved and the check stays open.
    """

    log = Log(host)
    try:
        decision = await log.ask_for_status(entry_id, status, reason)
        entry = await log.set_status(entry_id, status, reason, decision)
    except EntryRejected as refused:
        return refused.to_dict()
    except HostError as exc:
        if exc.reason is HostReason.stopped:
            return _PENDING
        raise
    answered = {"answered_by": decision.answered_by} if decision else {}
    reading = await log.read(entry["study"])
    return {**_summary(entry), **answered, **_still_open(reading, host.session.id)}


def _many(value: Any) -> set[str]:
    return {str(one) for one in value} if isinstance(value, list) else {str(value)}


async def _selected(
    host: PluginHost, wanted: dict[str, Any]
) -> tuple[Reading, list[dict[str, Any]]]:
    """The study ``wanted`` names, and its entries that fit."""

    log = Log(host)
    reading = await log.read(await log.named(str(wanted.get("study") or "")))
    text, linked = str(wanted.get("text") or "").lower(), wanted.get("links_to")

    def fits(entry: dict[str, Any]) -> bool:
        for key, field in (
            ("type", "type"),
            ("branch", "branch"),
            ("status", "status"),
            ("ids", "id"),
        ):
            if wanted.get(key) and entry[field] not in _many(wanted[key]):
                return False
        if linked and not any(
            row["to"] in _many(linked)
            and row["relation"] == (wanted.get("relation") or row["relation"])
            for row in entry["links"]
        ):
            return False
        return not text or text in str(entry["fields"]).lower()

    found = [entry for entry in reading.entries if fits(entry)]
    limit = int(wanted.get("limit") or 0)
    return reading, found[-limit:] if limit > 0 else found


@tool(title="Query science log", read_only=True, defer=False)
async def query_log(host: PluginHost, filter: dict[str, Any] | None = None) -> dict[str, Any]:
    """Read the study's entries, every branch's, with sources and current status. filter may hold type
    (question, hypothesis, experiment, observation, evidence, reframe, conclusion, conflict,
    view, check — across questions, hypotheses, experiments, observations, conclusions,
    conflicts, and checks), branch, status, ids, links_to (with relation), text and limit.
    Observations' measurements also come back as rows. A check comes back with what the log
    derives for it (derived: its state, its results, its outcomes grouped by idea, and whether
    it was written after a run or changed after a result), a conclusion with the checks in its
    scope, and stops lists the writes the log refused and the person's decisions. Table views
    can also read study://<study>/checks alongside /measurements, /entries, and /records/<name>.
    filter.study reads another study of this workspace by its id (list_studies gives the ids):
    what an earlier study found can inform this one, and stays that study's record.
    """

    try:
        reading, found = await _selected(host, dict(filter or {}))
    except EntryRejected as refused:
        return refused.to_dict()
    return {
        "study": reading.id,
        "branch": host.session.id,
        "entries": found,
        "measurements": measurement_rows(found),
        "stops": stops_of(reading.raw),
    }


@tool(title="List studies", read_only=True, defer=False)
async def list_studies(host: PluginHost) -> dict[str, Any]:
    """List the studies of this workspace: each one's id, its root question, whether it is concluded,
    how many ideas, runs (calls linked to an experiment as ran), results (observations) and
    checks it holds and when it was last written. Read one with query_log and filter.study.
    """

    log = Log(host)
    studies = [await log.read(name) for name in await log.workspace_studies()]

    def counted(reading: Reading, kind: str) -> int:
        return sum(entry["type"] == kind for entry in reading.entries)

    return {
        "own_study": await log.study_of(),
        "studies": [
            {
                "study": reading.id,
                "question": str(reading.root["fields"].get("statement") or ""),
                "session_id": reading.root["branch"],
                "concluded": any(
                    entry["type"] == "conclusion" and entry["status"] == "recorded"
                    for entry in reading.entries
                ),
                "ideas": counted(reading, "hypothesis"),
                "runs": run_count(reading.entries),
                "results": counted(reading, "observation"),
                "checks": counted(reading, "check"),
                "last_written": reading.raw[-1]["created_at"],
            }
            for reading in studies
        ],
    }


@tool(title="Export measurements", bookkeeping=True)
async def export_measurements(
    host: PluginHost,
    filter: dict[str, Any] | None = None,
    format: Literal["parquet", "csv"] = "parquet",
) -> dict[str, Any]:
    """Write the measurements of the Observations matching filter to a data file (parquet, or csv)
    next to a manifest with the Observation ids, condition keys and the file's SHA-256, for your own
    analysis code.
    """

    try:
        reading, found = await _selected(host, {**(filter or {}), "type": "observation"})
        rows = measurement_rows(found)
        if not rows:
            raise EntryRejected(
                "export_empty", "no observation matching the filter has measurements"
            )
    except EntryRejected as refused:
        return refused.to_dict()
    columns = list(dict.fromkeys(key for row in rows for key in row))
    call = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    info = await host.session.about(host.session.id)
    folder = info.folder or f".clio/science-log/{host.session.id}"
    stem = f"{folder}/measurements-{call}"
    data = await host.artifacts.create_table(f"{stem}.{format}", rows)
    manifest = {
        "file": data.name.rpartition("/")[2],
        "format": format,
        "sha256": data.sha256,
        "rows": len(rows),
        "columns": columns,
        "filter": dict(filter or {}),
        "observations": sorted({row["observation"] for row in rows}),
        "condition_keys": sorted(
            name.removeprefix("condition.") for name in columns if name.startswith("condition.")
        ),
        "written_at": datetime.now(UTC).isoformat(),
    }
    saved = await host.artifacts.create(
        f"{stem}.manifest.json", json.dumps(manifest, indent=2, default=str)
    )
    return {
        "accepted": True,
        "study": reading.id,
        "output_path": data.path,
        "saved_path": saved.path,
        **{key: manifest[key] for key in ("sha256", "rows", "observations", "condition_keys")},
    }


@tool(title="Write study report", bookkeeping=True)
async def write_report(
    host: PluginHost,
    wait: Annotated[
        bool, Field(description="False: go on while it is written; the Science log shows it.")
    ] = True,
) -> dict[str, Any]:
    """Write the report of this conversation's study to studies/<study>/report.md, or a new version
    of it: what was asked and found, what was tried, a table of the checks made from the log, and
    what was not checked, with a link from each result to its entry. It is written beside the
    conversation from the log alone, so record what is missing first. Returns the path and version.
    """

    try:
        study = await Log(host).named("")
    except EntryRejected as refused:
        return refused.to_dict()
    task = await start_report(host, study)
    if wait:
        task = await host.tasks.wait(task)
    if task.error:
        return {"accepted": False, "reason": "report_failed", "error": task.error}
    return {"accepted": True, "study": study, "state": str(task.state), **(task.result or {})}


__all__ = [
    "export_measurements",
    "link",
    "list_studies",
    "log_entry",
    "query_log",
    "set_status",
    "write_report",
]
