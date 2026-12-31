"""Checks: what the log derives about them and what a conclusion needs from them.

A check states what must hold. Its outcomes are the standing observations that link it,
each carrying a verdict a recorded call returned. Everything here is read from entries
already in the log:

* :func:`derive` adds to each check its outcomes grouped by the hypothesis their run
  belongs to, the summary ``state`` and the reader's facts (how many results, whether it
  was written after a run it cites, whether its criterion changed after a result,
  whether it is an item of the approved plan), and to each conclusion the checks in
  its scope and what stands behind each target it claims.
* :func:`gate_conclusion` is the structural gate on a conclusion write, and
  :func:`open_checks` the same reading for a plan that closes over a study.

The log compares no number with a rule and judges no value. It refuses a conclusion
because a check has no outcome, because no claim cites a passing run of an objective, or
because nothing was checked and nothing says so. A run never overtakes another: every
standing outcome is kept, under its idea, and no gate reads the newest alone.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from .entries import EntryRejected
from .runs import apply_experiment_statuses
from .study import Study, standing, targets
from .unsettled import Branches, undecided_after_conclusion


def _short(text: str, limit: int = 90) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _value(observation: dict[str, Any]) -> str:
    return str(((observation.get("fields") or {}).get("outcome") or {}).get("value") or "")


def check_facts(study: Study, check: dict[str, Any]) -> dict[str, Any]:
    """What the log derives about one check from the observations that link it."""

    linked = study.outcomes.get(check["id"], [])
    stand = [entry for entry in linked if standing(entry)]
    counts = {"pass": 0, "fail": 0, "inconclusive": 0}
    ideas: dict[str, dict[str, Any]] = {}
    outcomes = []
    for observation in stand:
        value = _value(observation)
        counts[value] = counts.get(value, 0) + 1
        hypothesis = study.hypothesis_of(observation)
        idea = ideas.setdefault(
            hypothesis,
            {"hypothesis": hypothesis, "pass": 0, "fail": 0, "inconclusive": 0, "observations": []},
        )
        idea[value] = idea.get(value, 0) + 1
        idea["observations"].append(observation["id"])
        outcomes.append(
            {
                "observation": observation["id"],
                "value": value,
                "hypothesis": hypothesis,
                "experiment": study.experiment_of(observation),
                "branch": observation.get("branch", ""),
                "at": observation.get("created_at", ""),
            }
        )
    if not stand:
        state = "unresolved"
    elif counts["pass"] and counts["fail"]:
        state = "mixed"
    elif counts["pass"]:
        state = "pass"
    elif counts["fail"]:
        state = "fail"
    else:
        state = "inconclusive"
    written = str(check.get("created_at") or "")
    declared_after_run = any(
        str(call.get("started_at") or "") and str(call.get("started_at")) < written
        for observation in linked
        for call in (observation.get("fields") or {}).get("lineage") or ()
    )
    replaced = [study.by_id.get(target) for target in targets(check, "supersedes")]
    return {
        "state": state,
        "results": len(stand),
        "passes": counts["pass"],
        "failures": counts["fail"],
        "inconclusive": counts["inconclusive"],
        "declared_after_run": declared_after_run,
        "changed_after_outcome": any(
            old is not None and study.outcomes.get(old["id"]) for old in replaced
        ),
        "approved_in_plan": (check.get("fields") or {}).get("plan_item") is not None,
        "outcomes": outcomes,
        "ideas": list(ideas.values()),
        "newest_outcome": outcomes[-1]["observation"] if outcomes else "",
        "resolved_at": outcomes[-1]["at"] if outcomes else "",
        "question": next(iter(sorted(study.questions_of(check))), ""),
    }


def _inputs(observation: dict[str, Any]) -> str:
    """What a run was given, as the log already stores it: each call's tool and
    arguments, the artifact versions it used and its script."""

    fields = observation.get("fields") or {}
    calls = sorted(
        json.dumps([call.get("tool"), call.get("args")], sort_keys=True, default=str)
        for call in fields.get("lineage") or ()
    )
    used = sorted(
        json.dumps(
            [row.get("direction"), row.get("name") or row.get("path"), row.get("sha256")],
            default=str,
        )
        for row in fields.get("artifacts") or ()
        if row.get("direction") in {"used", "script"}
    )
    return json.dumps([calls, used])


def _used_versions(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Which versions of which artifacts the given runs used, in first-use order."""

    rows: dict[str, dict[str, Any]] = {}
    for observation in observations:
        for row in (observation.get("fields") or {}).get("artifacts") or ():
            if row.get("direction") != "used":
                continue
            name = str(row.get("name") or row.get("path") or row.get("artifact_id") or "")
            if not name:
                continue
            artifact = rows.setdefault(name, {"artifact": name, "versions": []})
            key = (row.get("version"), row.get("sha256"))
            version = next(
                (v for v in artifact["versions"] if (v["version"], v["sha256"]) == key), None
            )
            if version is None:
                version = {"version": key[0], "sha256": key[1], "observations": []}
                artifact["versions"].append(version)
            if observation["id"] not in version["observations"]:
                version["observations"].append(observation["id"])
    return list(rows.values())


def conclusion_facts(
    study: Study, conclusion: dict[str, Any], *, branches: Branches | None = None
) -> dict[str, Any]:
    """What the log adds to a conclusion for its reader. None of it refuses anything."""

    question = next(iter(targets(conclusion, "question")), "")
    fields = conclusion.get("fields") or {}
    cited = {str(c) for claim in fields.get("claims") or () for c in claim.get("cites") or ()}
    in_scope = study.scope(question, statuses=frozenset({"open", "waived"}))
    met = []
    cited_runs: list[dict[str, Any]] = []
    for check in in_scope:
        if (check.get("fields") or {}).get("role") != "objective":
            continue
        stand = study.standing_outcomes(check["id"])
        stood_on = [o for o in stand if o["id"] in cited and _value(o) == "pass"]
        row: dict[str, Any] = {
            "check": check["id"],
            "status": check.get("status", ""),
            "cited": [o["id"] for o in stood_on],
        }
        if stood_on:
            run = stood_on[0]
            idea = study.by_id.get(study.hypothesis_of(run)) or {}
            signature = _inputs(run)
            others = [
                o
                for o in stand
                if o["id"] != run["id"] and study.hypothesis_of(o) == idea.get("id", "")
            ]
            same = [o["id"] for o in others if _value(o) == "fail" and _inputs(o) == signature]
            row.update(
                hypothesis=idea.get("id", ""),
                verdict=idea.get("status", ""),
                verdict_reason=idea.get("status_reason", ""),
                others=[{"observation": o["id"], "value": _value(o)} for o in others],
                elsewhere=[
                    {
                        "observation": o["id"],
                        "value": _value(o),
                        "hypothesis": study.hypothesis_of(o),
                    }
                    for o in stand
                    if study.hypothesis_of(o) != idea.get("id", "")
                ],
                failing_same_inputs=bool(same),
                same_inputs_failures=same,
            )
            cited_runs.extend(stood_on)
        met.append(row)
    ideas = {row.get("hypothesis") for row in met if row.get("cited")}
    conflicts = [
        entry["id"]
        for entry in study.entries
        if entry.get("type") == "conflict"
        and entry.get("status") == "open"
        and _conflict_touches(study, entry, cited)
    ]
    open_items = undecided_after_conclusion(
        study.entries, str(conclusion.get("branch") or ""), branches=branches
    )
    return {
        "checks": [
            {
                "id": check["id"],
                "role": (check.get("fields") or {}).get("role", ""),
                "status": check.get("status", ""),
                "state": (check.get("derived") or check_facts(study, check))["state"],
            }
            for check in in_scope
        ],
        "targets": met,
        "one_idea": (len(ideas) == 1) if ideas else None,
        "artifacts": _used_versions(cited_runs),
        "open_conflicts": conflicts,
        "open_items": open_items,
    }


def _conflict_touches(study: Study, conflict: dict[str, Any], cited: set[str]) -> bool:
    """A conflict touches what a conclusion cites when it is between a cited entry, or an
    entry of an experiment that holds a cited one."""

    between = set(targets(conflict, "between"))
    if between & cited:
        return True
    experiments = set()
    for entry_id in cited:
        entry = study.by_id.get(entry_id)
        if entry is None:
            continue
        if entry.get("type") == "observation":
            experiments.add(study.experiment_of(entry))
        elif entry.get("type") == "evidence":
            for observation in targets(entry, "observation"):
                found = study.by_id.get(observation)
                if found is not None:
                    experiments.add(study.experiment_of(found))
    for entry_id in between:
        entry = study.by_id.get(entry_id)
        if entry is None:
            continue
        if entry["id"] in experiments:
            return True
        if entry.get("type") == "observation" and study.experiment_of(entry) in experiments:
            return True
    return False


def derive(
    entries: list[dict[str, Any]],
    *,
    runs: Mapping[str, str] | None = None,
    branches: Branches | None = None,
) -> list[dict[str, Any]]:
    """``entries`` (statuses and later links applied) with fact-derived experiment
    statuses and ``derived`` on each check and each conclusion.

    ``runs`` says how far each run is (:mod:`.runs`), ``branches`` what each conversation is.
    """

    entries = apply_experiment_statuses(entries, runs or {})
    study = Study(entries)
    superseded_by: dict[str, str] = {}
    for entry in entries:
        if entry.get("type") == "check":
            for old in targets(entry, "supersedes"):
                superseded_by[old] = entry["id"]
    out: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get("type") == "check":
            facts = check_facts(study, entry)
            if entry["id"] in superseded_by:
                facts["superseded_by"] = superseded_by[entry["id"]]
            entry = {**entry, "derived": facts}
            study.by_id[entry["id"]] = entry
        out.append(entry)
    study.entries = out
    return [
        {**entry, "derived": conclusion_facts(study, entry, branches=branches)}
        if entry.get("type") == "conclusion"
        else entry
        for entry in out
    ]


def _named(checks: list[dict[str, Any]]) -> str:
    return "; ".join(
        f"{check['id']} ({_short((check.get('fields') or {}).get('statement', ''))})"
        for check in checks
    )


def gate_conclusion(entries: list[dict[str, Any]], question: str, fields: dict[str, Any]) -> None:
    """Refuse a conclusion on structure, in order: a check in scope with no outcome, an
    objective no claim cites a passing run of, and nothing checked with nothing said.

    ``entries`` are the study's effective entries. Raises :class:`EntryRejected` naming
    the checks.
    """

    study = Study(entries)
    scope = study.scope(question, statuses=frozenset({"open"}))
    unresolved = [check for check in scope if not study.standing_outcomes(check["id"])]
    if unresolved:
        raise EntryRejected(
            "check_unresolved",
            f"{len(unresolved)} check{'s have' if len(unresolved) != 1 else ' has'} no "
            f"outcome yet: {_named(unresolved)}. Log each run's observation with a check "
            "link and outcome {call, field} naming the field of the call's result that "
            "holds the verdict (every run stays on the record under its hypothesis, and "
            "runs whose outcomes disagree on the same inputs link in a conflict entry).",
            checks=[check["id"] for check in unresolved],
        )
    cited = {str(c) for claim in fields.get("claims") or () for c in claim.get("cites") or ()}
    unmet = [
        check
        for check in scope
        if (check.get("fields") or {}).get("role") == "objective"
        and not any(
            observation["id"] in cited and _value(observation) == "pass"
            for observation in study.standing_outcomes(check["id"])
        )
    ]
    if unmet:
        raise EntryRejected(
            "objective_unmet",
            f"no claim cites a passing run of {len(unmet)} "
            f"target{'s' if len(unmet) != 1 else ''}: {_named(unmet)}. The answer names the "
            "run it stands on: for each target a claim cites the observation whose outcome "
            "on that check is pass. Where no run passed, the ways forward are: run the "
            "check under an idea that can meet it (a new one, or one that combines "
            "others); ask the person to waive it (set_status waived, with the reason); or "
            "supersede it with a check the person agrees to.",
            checks=[check["id"] for check in unmet],
        )
    evidence = [check for check in scope if (check.get("fields") or {}).get("role") == "evidence"]
    informed = any(
        _value(observation) in {"pass", "fail"}
        for check in evidence
        for observation in study.standing_outcomes(check["id"])
    )
    if not informed and not fields.get("unvalidated"):
        raise EntryRejected(
            "validation_missing",
            "no evidence check has an outcome of pass or fail, so nothing recorded says "
            "how far this answer can be trusted. Two ways forward: declare an evidence "
            "check and run it, or say in the conclusion's unvalidated lines what could "
            "not be checked here and why.",
            checks=[check["id"] for check in evidence],
        )


def open_checks(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The study's standing checks that still hold a plan open: one with no outcome, or
    an objective with no passing run. Each row is ``{id, statement, role, missing}``."""

    study = Study(entries)
    rows = []
    for check in entries:
        if check.get("type") != "check" or check.get("status") != "open":
            continue
        stand = study.standing_outcomes(check["id"])
        role = str((check.get("fields") or {}).get("role") or "")
        if not stand:
            missing = "no outcome"
        elif role == "objective" and not any(_value(o) == "pass" for o in stand):
            missing = "no passing run"
        else:
            continue
        rows.append(
            {
                "id": check["id"],
                "statement": str((check.get("fields") or {}).get("statement") or ""),
                "role": role,
                "missing": missing,
            }
        )
    return rows


def open_checks_text(rows: list[dict[str, Any]]) -> str:
    """One line per open check, for a refusal, a reminder or the goal judge."""

    return "\n".join(
        f"- {row['id']} ({row['role']}, {row['missing']}): {_short(row['statement'], 160)}"
        for row in rows
    )


__all__ = [
    "Study",
    "check_facts",
    "conclusion_facts",
    "derive",
    "gate_conclusion",
    "open_checks",
    "open_checks_text",
]
