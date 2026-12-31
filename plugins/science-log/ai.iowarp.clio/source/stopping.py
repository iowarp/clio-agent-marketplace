"""What the plugin does by itself: it keeps a turn from ending on a study that shows the wrong
state, and a plan from closing over open checks.

What a turn may not end on is read from the log and the recorded calls, never from what the agent
says:

* a conclusion stands while a question, an idea or a method from before it is still undecided;
* a science conversation measured something and no study is open;
* runs were made and the study's question has no conclusion;
* something ran since the last entry.

Each is said once: a state the agent was told of is not held again. Nothing is held in plan mode
or while the turn waits for the person or for work that still runs.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from clio import On, PluginHost, hook
from clio.hooks import Power
from clio.host import CallRecord, CallStatus, PlanStatus, PluginSource, TurnState

from .checks import open_checks, open_checks_text
from .entries import EntryRejected
from .log import Log, Reading
from .runs import link_targets
from .unsettled import said, undecided_after_conclusion

#: A record of the plugin beside the study: what a turn was held for, and until when.
_HELD = "held"
_CODE = frozenset({"run_python", "run_code"})
_NAMED = 8


def _worked(calls: Iterable[CallRecord], since: str) -> list[CallRecord]:
    """The calls after ``since`` that ran or changed something for the study.

    A failed call is none, nor one that only reads or keeps records, nor the writing of a
    dashboard's definition, nor a script whose own calls were all of these kinds.
    """

    every = list(calls)
    shown = {
        str(call.arguments.get("definition_path") or "").replace("\\", "/").lower()
        for call in every
        if call.tool == "publish_dashboard_report"
    } - {""}
    inner: dict[str, list[CallRecord]] = {}
    for call in every:
        if call.parent:
            inner.setdefault(call.parent, []).append(call)

    def works(call: CallRecord) -> bool:
        if call.status in (CallStatus.failed, CallStatus.stopped, CallStatus.refused):
            return False
        if call.read_only or call.bookkeeping:
            return False
        path = str(call.arguments.get("filepath") or call.arguments.get("path") or "")
        path = path.replace("\\", "/").lower()
        if path and any(path.endswith(one) or one.endswith(path) for one in shown):
            return False
        within = inner.get(call.ref) if call.tool in _CODE else None
        return not within or any(works(one) for one in within)

    return [c for c in every if not c.parent and c.started_at > since and works(c)]


def _listed(calls: list[CallRecord]) -> str:
    counted = Counter(call.tool for call in calls)
    named = ", ".join(
        f"{name} ×{count}" if count > 1 else name for name, count in counted.most_common(_NAMED)
    )
    more = len(counted) - _NAMED
    return f"{named} and {more} more" if more > 0 else named


def _no_study(calls: list[CallRecord]) -> str:
    return (
        f"None of this turn's empirical calls ({len(calls)}: {_listed(calls)}) wrote to the "
        "science log, and no study is open in this conversation. If the work answers a question "
        "of the person's by running or measuring something, its record is the Science log as well "
        "as your answer: load `run-a-study`, open the study, record the question, hypotheses, "
        "experiments, checks, observations (citing the calls in `from_calls`, with `outcome` "
        "where checks apply), and conclusion, and settle statuses with `set_status`. Work "
        "that measures nothing needs no study; end the turn."
    )


def _no_conclusion(reading: Reading, branch: str, calls: list[CallRecord], since: str) -> str:
    """What is said of a study with runs and no conclusion; empty when it has one or no question
    of this conversation is open."""

    own = {e["id"] for e in reading.entries if e["type"] == "question" and e["branch"] == branch}
    for entry in reading.entries:
        if entry["type"] == "conclusion" and entry["status"] == "recorded":
            if entry["branch"] == branch or own & set(link_targets(entry, "question")):
                return ""
    questions = [e["id"] for e in reading.entries if e["id"] in own and e["status"] == "open"]
    checks = open_checks(reading.entries)
    if not questions and not checks:
        return ""
    parts = []
    if calls:
        parts.append(
            f"Since the study's last entry at {since[11:19]} UTC, {len(calls)} empirical "
            f"call{'s' if len(calls) != 1 else ''} ran ({_listed(calls)})."
        )
    label = f" ({', '.join(questions)})" if questions else ""
    if checks:
        parts.append(
            f"This study's question{label} has no recorded conclusion yet, and {len(checks)} "
            f"standing check{'s are' if len(checks) != 1 else ' is'} still open:\n"
            f"{open_checks_text(checks)}"
        )
    else:
        parts.append(f"This study's question{label} is still open with no recorded conclusion.")
    parts.append(
        "If the study has reached an answer, record each check's outcome on an observation "
        "(links={experiment, check}, fields={from_calls, outcome={call, field}, result}), "
        "write the conclusion, and settle the question and hypotheses with "
        "set_status. Where no run can meet an objective check, ask the person with ask_user "
        "or set_status(status='waived'); if already waiting on the person, end the turn."
    )
    return "\n".join(parts)


def _unrecorded(calls: list[CallRecord], since: str) -> str:
    return (
        f"This conversation's study has no entry after {since[11:19]} UTC, and "
        f"{len(calls)} calls that run or change something were made since: {_listed(calls)}. "
        "The Science log is what the person checks your answer against. Record what those "
        "calls ran and found (an experiment, its observations, the evidence), and supersede "
        "a conclusion they overturn; an assumption you worked from that the person could "
        "contest is a hypothesis. If none of them belongs to the study, end the turn."
    )


async def _of_science(host: PluginHost, calls: Iterable[CallRecord], turn: TurnState) -> bool:
    """The agent brought the log itself in a science conversation, or looked at its studies in
    this turn: an agent that only got it with the mode may be asked for ordinary work."""

    session = host.session
    if session.parent_id or session.mode != "science":
        return False
    return session.plugin_source is PluginSource.agent or any(
        call.tool in ("list_studies", "query_log") and call.started_at > turn.person_at
        for call in calls
    )


async def _open_plan(host: PluginHost) -> bool:
    plan = await host.session.plan()
    return plan is not None and plan.status in (PlanStatus.approved, PlanStatus.active)


@hook(On.stop, id="study-recorded", title="Keeps a study's record complete", may=Power.deny)
async def study_recorded(ev, host: PluginHost):
    """Send the agent back once when the turn would end on a study in the wrong state."""

    turn = await host.session.turn()
    if turn is None or turn.planning or turn.waiting:
        return None
    before = next(iter(await host.records.tail(_HELD)), None)
    told: Mapping[str, Any] = before.body if before is not None else {}
    mark = str(told.get("until") or "")

    async def held(reason: str, **more: Any) -> Any:
        await host.records.append(_HELD, {**told, **more})
        return hook.deny(reason)

    log = Log(host)
    study = await log.study_of()
    calls = await host.calls.query()
    if not study:
        if ev.sent_back or await _open_plan(host) or not await _of_science(host, calls, turn):
            return None
        worked = _worked(calls, max(turn.person_at, mark))
        if not worked:
            return None
        return await held(_no_study(worked), until=worked[-1].started_at, opened=True)

    reading, here = await log.read(study), host.session.id
    rows = undecided_after_conclusion(reading.entries, here, branches=reading.branches)
    named = {f"{row['id']}:{row['status']}" for row in rows}
    if rows and not named <= set(told.get("said") or ()):
        return await held(said(rows), said=sorted(named | set(told.get("said") or ())))
    # A study opened because the turn was just held for having none is looked at once more.
    just_opened = (
        ev.sent_back == 1
        and bool(told.get("opened"))
        and before is not None
        and reading.root["created_at"] > before.created_at
    )
    if ev.sent_back and not just_opened:
        return None
    own = [entry for entry in reading.raw if entry["branch"] == here and entry["type"] != "stop"]
    if not own:
        return None
    since = own[-1]["created_at"]
    worked = _worked(calls, max(since, mark))
    until = {"until": worked[-1].started_at} if worked else {}
    if (
        not host.session.parent_id
        and (worked or told.get("person_at") != turn.person_at)
        and _worked(calls, "")
        and not await _open_plan(host)
        and (reason := _no_conclusion(reading, here, worked, since))
    ):
        return await held(reason, person_at=turn.person_at, opened=False, **until)
    if ev.sent_back or not worked:
        return None
    return await held(_unrecorded(worked, since), opened=False, **until)


def _evidence(check: dict[str, Any]) -> str:
    """What the log has for a check that is an item of the plan: its results, or its waiver."""

    if check["status"] == "waived":
        by = check.get("status_by") or {}
        who = str(by.get("id") or by.get("policy") or by.get("kind") or "")
        reason = str(check.get("status_reason") or "").strip()
        return f"waived{' by ' + who if who else ''}: {reason} (check {check['id']})"
    outcomes = check["derived"]["outcomes"]
    if check["fields"]["role"] == "objective":
        outcomes = [row for row in outcomes if row["value"] == "pass"]
    listed = ", ".join(f"{row['value']} ({row['observation']})" for row in outcomes)
    return f"check {check['id']}: {listed}" if listed else ""


@hook(
    On.tool_call,
    tools="plan_update",
    id="plan-checks",
    title="Keeps a plan open while its study's checks are",
    may=(Power.deny, Power.change),
    # A fault in this bookkeeping must not keep the agent from updating its plan.
    fail_closed=False,
)
async def plan_checks(ev, host: PluginHost):
    """Give the items of the checklist that are checks their evidence from the log, and refuse to
    close the plan while a check has no result or a target none that passed."""

    study = await Log(host).study_of()
    plan = await host.session.plan() if study else None
    if plan is None:
        return None
    log = Log(host)
    reading = await log.read(study)
    if ev.arguments.get("status") == "done" and (rows := open_checks(reading.entries)):
        message = (
            f"The plan stays {plan.status}: this conversation is in a study, and {len(rows)} of "
            f"its checks {'are' if len(rows) != 1 else 'is'} still open (a check with no outcome, "
            f"or a target with no passing run):\n{open_checks_text(rows)}\n"
            "A plan in a study closes when every check has an outcome and every target has a "
            "passing run. Run what decides each one and log the observation with its outcome; or "
            "ask the person to waive a check, or supersede it with one the person agrees to. "
            "Nothing in this call was written."
        )
        refused = EntryRejected("plan_checks_open", message, checks=[row["id"] for row in rows])
        await log.record_stop("close_plan", refused, study)
        return hook.deny(f"plan_checks_open: {message}")
    found = {
        entry["fields"]["plan_item"]: _evidence(entry)
        for entry in reading.entries
        if entry["type"] == "check"
        and entry["status"] in ("open", "waived")
        and entry["fields"].get("plan_item")
        and entry["fields"].get("statement") in plan.checklist
    }
    found = {number: text for number, text in found.items() if text}
    given = ev.arguments.get("evidence")
    if not found or not (ev.arguments.get("status") == "done" or given):
        return None
    rest = [
        row for row in given or () if not (isinstance(row, Mapping) and row.get("item") in found)
    ]
    evidence = [*rest, *({"item": number, "evidence": text} for number, text in found.items())]
    return hook.change(arguments={**ev.arguments, "evidence": evidence})


__all__ = ["plan_checks", "study_recorded"]
