"""The entries of a study, indexed for the walks its checks need."""

from __future__ import annotations

from typing import Any

from .entries import SET_ASIDE


def targets(entry: dict[str, Any], relation: str) -> list[str]:
    """The ids an entry links by ``relation``."""

    return [str(row["to"]) for row in entry.get("links") or () if row.get("relation") == relation]


def standing(entry: dict[str, Any]) -> bool:
    """It was not superseded or withdrawn."""

    return str(entry.get("status") or "") not in SET_ASIDE


class Study:
    """The study's effective entries, indexed for the walks the checks need."""

    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self.entries = entries
        self.by_id: dict[str, dict[str, Any]] = {entry["id"]: entry for entry in entries}
        self.outcomes: dict[str, list[dict[str, Any]]] = {}
        for entry in entries:
            if entry.get("type") != "observation":
                continue
            if not (entry.get("fields") or {}).get("outcome"):
                continue
            for check in targets(entry, "check"):
                self.outcomes.setdefault(check, []).append(entry)

    def experiment_of(self, observation: dict[str, Any]) -> str:
        return next(iter(targets(observation, "experiment")), "")

    def hypothesis_of(self, observation: dict[str, Any]) -> str:
        experiment = self.by_id.get(self.experiment_of(observation))
        return next(iter(targets(experiment, "hypothesis")), "") if experiment else ""

    def question_of(self, entry: dict[str, Any]) -> str:
        """The question an entry sits under: its own link, or its idea's."""

        kind = entry.get("type")
        if kind == "question":
            return str(entry["id"])
        if kind == "hypothesis":
            return next(iter(targets(entry, "question")), "")
        if kind == "experiment":
            hypothesis = self.by_id.get(next(iter(targets(entry, "hypothesis")), ""))
            return self.question_of(hypothesis) if hypothesis else ""
        if kind == "observation":
            experiment = self.by_id.get(self.experiment_of(entry))
            return self.question_of(experiment) if experiment else ""
        if kind == "check":
            for served in targets(entry, "serves"):
                target = self.by_id.get(served)
                if target is not None and (found := self.question_of(target)):
                    return found
        if kind == "conclusion":
            return next(iter(targets(entry, "question")), "")
        return ""

    def questions_of(self, check: dict[str, Any]) -> set[str]:
        """Every question a check serves, directly or through an idea or an experiment."""

        found = set()
        for served in targets(check, "serves"):
            target = self.by_id.get(served)
            if target is not None and (question := self.question_of(target)):
                found.add(question)
        return found

    def standing_outcomes(self, check_id: str) -> list[dict[str, Any]]:
        return [entry for entry in self.outcomes.get(check_id, []) if standing(entry)]

    def scope(self, question: str, *, statuses: frozenset[str]) -> list[dict[str, Any]]:
        """The checks that serve ``question``, an idea under it or an experiment of one."""

        return [
            entry
            for entry in self.entries
            if entry.get("type") == "check"
            and str(entry.get("status") or "") in statuses
            and question in self.questions_of(entry)
        ]


__all__ = ["Study", "standing", "targets"]
