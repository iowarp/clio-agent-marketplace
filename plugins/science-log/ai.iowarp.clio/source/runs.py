"""How far each experiment is, from the runs linked to it and the verdicts on its idea.

* ``abandoned``, ``superseded`` and ``deferred`` are said with ``set_status``; ``deferred``
  holds while there is no run.
* ``running``: a run is active. ``unknown``: none is, and CLIO cannot tell of one whether it is.
* ``awaiting_verdict``: every run has ended. ``done``: and a verdict was recorded: the idea was
  decided after the experiment was logged, a conclusion or a changed question cites it, or a
  later experiment on the same idea took over.
* ``planned``: it has no run.

A run is a call that a ``ran`` link names, and nothing else. A job the scheduler never got is no
run. ``runs`` maps the reference of each such call to its state, which :mod:`.log` reads.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from .entries import SET_ASIDE

EXPLICIT_EXPERIMENT_STATUSES: frozenset[str] = frozenset({"abandoned", "superseded"})
DEFERRED = "deferred"
VERDICT_HYPOTHESIS_STATUSES: frozenset[str] = frozenset({"supported", "refuted", "superseded"})

#: A run's state. ``NOT_A_RUN`` is a linked call that submitted no work (not counted).
ACTIVE, ENDED, UNKNOWN, NOT_A_RUN = "active", "ended", "unknown", ""


def link_targets(entry: Mapping[str, Any], relation: str) -> list[str]:
    """The ids an entry links by ``relation``."""

    links = entry.get("links")
    if isinstance(links, Mapping):
        raw = links.get(relation)
        if isinstance(raw, list | tuple | set):
            return [str(v) for v in raw if v]
        return [str(raw)] if raw else []
    if isinstance(links, Iterable) and not isinstance(links, str | bytes):
        return [
            str(row["to"])
            for row in links
            if isinstance(row, Mapping) and row.get("relation") == relation and row.get("to")
        ]
    return []


def _instant(value: Any) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(value or ""))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _hypothesis_verdict_on(exp: Mapping[str, Any], hyp: Mapping[str, Any]) -> bool:
    """Whether ``hyp`` carries a verdict recorded for ``exp``.

    A hypothesis already supported, refuted or retired before the experiment was logged
    holds a verdict on earlier work; it says nothing about the results of this one.
    """
    if str(hyp.get("status") or "") not in VERDICT_HYPOTHESIS_STATUSES:
        return False
    decided, logged = _instant(hyp.get("status_at")), _instant(exp.get("created_at"))
    return decided is None or logged is None or decided >= logged


def _verdict_recorded(
    exp: Mapping[str, Any],
    by_id: Mapping[str, Mapping[str, Any]],
    linked_obs: Sequence[Mapping[str, Any]],
    cited_in_verdict: set[str],
    later_exp_on_hyp: set[str],
) -> bool:
    exp_id = str(exp["id"])
    hyp_ids = [hid for hid in link_targets(exp, "hypothesis") if hid in by_id]
    if hyp_ids and all(_hypothesis_verdict_on(exp, by_id[hid]) for hid in hyp_ids):
        return True
    if exp_id in cited_in_verdict or any(str(obs["id"]) in cited_in_verdict for obs in linked_obs):
        return True
    return bool(linked_obs) and exp_id in later_exp_on_hyp


def apply_experiment_statuses(
    entries: list[dict[str, Any]], runs: Mapping[str, str]
) -> list[dict[str, Any]]:
    """``entries`` with each experiment's status derived from its runs and verdict."""

    experiments = [entry for entry in entries if entry.get("type") == "experiment"]
    if not experiments:
        return entries
    by_id = {str(entry["id"]): entry for entry in entries}
    results: dict[str, list[dict[str, Any]]] = {str(entry["id"]): [] for entry in experiments}
    cited: set[str] = set()
    for entry in entries:
        if str(entry.get("status") or "") in SET_ASIDE:
            continue
        if entry.get("type") == "observation":
            for name in link_targets(entry, "experiment"):
                if name in results:
                    results[name].append(entry)
        elif entry.get("type") == "reframe":
            cited.update(link_targets(entry, "evidence"))
        elif entry.get("type") == "conclusion":
            for claim in (entry.get("fields") or {}).get("claims") or ():
                cited.update(map(str, claim.get("cites") or ()))
    by_idea: dict[str, list[str]] = {}
    for entry in experiments:
        if entry.get("status") not in EXPLICIT_EXPERIMENT_STATUSES:
            for idea in link_targets(entry, "hypothesis"):
                by_idea.setdefault(idea, []).append(str(entry["id"]))
    followed = {name for names in by_idea.values() for name in names[:-1]}
    out = []
    for entry in entries:
        current = str(entry.get("status") or "")
        if entry.get("type") != "experiment" or current in EXPLICIT_EXPERIMENT_STATUSES:
            out.append(entry)
            continue
        states = {runs.get(str(run["call"]), ENDED) for run in entry.get("runs") or ()}
        states -= {NOT_A_RUN}
        if ACTIVE in states:
            status = "running"
        elif UNKNOWN in states:
            status = "unknown"
        elif states:
            decided = _verdict_recorded(entry, by_id, results[str(entry["id"])], cited, followed)
            status = "done" if decided else "awaiting_verdict"
        else:
            status = DEFERRED if current == DEFERRED else "planned"
        out.append({**entry, "status": status})
    return out


def run_count(entries: Iterable[Mapping[str, Any]]) -> int:
    """How many distinct calls the study's experiments link as ``ran``: its runs.

    Results (observations) are not runs; every surface that says "N runs" counts this.
    """

    return len(
        {
            str(run.get("call") or "")
            for entry in entries
            if entry.get("type") == "experiment"
            for run in entry.get("runs") or ()
            if isinstance(run, Mapping) and run.get("call")
        }
    )


__all__ = [
    "ACTIVE",
    "ENDED",
    "NOT_A_RUN",
    "UNKNOWN",
    "apply_experiment_statuses",
    "link_targets",
    "run_count",
]
