"""The deep-research flow end to end on a scripted ``ctx``: rounds, quote gate, blocking, report.

The ``ctx`` here implements the surface the flow uses (``call``, ``gather``, ``step``,
``record_event``) the way CLIO's runtime does: a call's identity is fixed when it is
made, a gather runs at most ``limit`` calls at once and hands back typed outcomes with
``return_exceptions``, and a step returns its recorded result on replay. Results are
``clio_agent.flows.values.CallResult`` objects, as the runtime returns them.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import dspy
import pytest

from clio.flow import FlowOptionsInvalid
from clio_agent.flows.outcomes import (
    CallCancelled,
    CallFailed,
    CallRefused,
    FlowOutcome,
    FlowStall,
    GatherFailed,
    TaskStateUncertain,
)
from clio_agent.flows.values import CallResult, FlowWorkspace, render_input
from clio_agent.plugins.code import import_file
from clio_agent.plugins.source import PluginSource

PLUGIN = Path(__file__).resolve().parents[1]


def _module(name: str) -> Any:
    source = PluginSource.at(PLUGIN)
    return import_file(source, source.python_root / name)


flow_module = _module("flows/deep_research.py")
DeepResearch = flow_module.DeepResearch


# --------------------------------------------------------------------------- ctx
class _Call:
    def __init__(self, ctx: ScriptedCtx, row: dict[str, Any]) -> None:
        self.ctx = ctx
        self.row = row

    def __await__(self) -> Any:
        return self.ctx._run(self.row).__await__()


class ScriptedCtx:
    """A flow ``ctx`` whose children are scripted and whose journal is a dict."""

    def __init__(
        self,
        script: Callable[[str, Any], dict[str, Any]],
        *,
        journal: dict[str, Any] | None = None,
        workspace: Path | None = None,
    ) -> None:
        self.script = script
        self.run_id = "flowrun_0123456789abcdef"
        self.workspace = FlowWorkspace(workspace)
        self.resolution = SimpleNamespace(
            subagents=[{"id": "researcher", "tools": ["web_search", "web_fetch"]}]
        )
        self.journal = journal if journal is not None else {"steps": {}, "calls": {}}
        self.calls: list[dict[str, Any]] = []
        self.follow_ups: list[dict[str, Any]] = []
        self.steps: list[str] = []
        self.events: list[dict[str, Any]] = []
        self.in_flight = 0
        self.most_in_flight = 0

    def call(
        self,
        target: str,
        input: Any = None,
        *,
        evidence: Any = None,
        key: str = "",
        model: str = "",
        label: str = "",
    ) -> _Call:  # noqa: A002 - ctx.call's public parameter name
        row = {
            "target": target,
            "input": json.loads(json.dumps(input)),
            "evidence": list(evidence or []),
            "key": key,
            "model": model,
            "label": label,
        }
        self.calls.append(row)
        return _Call(self, row)

    def follow_up(
        self,
        handle: str,
        input: Any,
        *,
        evidence: Any = None,
        key: str = "",
    ) -> _Call:  # noqa: A002 - ctx.follow_up's public parameter name
        row = {
            "kind": "follow_up",
            "handle": handle,
            "target": "critic",
            "input": input if isinstance(input, str) else json.loads(json.dumps(input)),
            "evidence": list(evidence or []),
            "key": key,
            "model": "",
            "label": "",
        }
        self.follow_ups.append(row)
        return _Call(self, row)

    async def _run(self, row: dict[str, Any]) -> CallResult:
        self.in_flight += 1
        self.most_in_flight = max(self.most_in_flight, self.in_flight)
        try:
            await asyncio.sleep(0)
            recorded = self.journal["calls"].get(row["key"])
            if recorded is None:
                handle = row["handle"] if row.get("kind") == "follow_up" else f"task_{len(self.journal['calls']) + 1}"
                try:
                    value = (
                        self.script(f"follow_up:{handle}", row["input"])
                        if row.get("kind") == "follow_up"
                        else self.script(row["target"], row["input"])
                    )
                except FlowOutcome as outcome:
                    recorded = {"handle": handle, "outcome": outcome}
                else:
                    recorded = {"handle": handle, "value": value}
                self.journal["calls"][row["key"]] = recorded
            if "outcome" in recorded:
                raise recorded["outcome"]
            return CallResult(
                recorded["value"],
                handle=recorded["handle"],
                target=row["target"],
                kind="subagent",
                model=row["model"] or "acct/default",
            )
        finally:
            self.in_flight -= 1

    async def gather(
        self,
        calls: list[_Call],
        *,
        limit: int | None = None,
        return_exceptions: bool = False,
        merge_state: bool = True,
    ) -> list[Any]:
        self.merged_gathers = getattr(self, "merged_gathers", 0) + int(merge_state)
        gate = asyncio.Semaphore(limit if limit and limit > 0 else max(1, len(calls)))

        async def bounded(call: _Call) -> Any:
            async with gate:
                try:
                    return await call
                except FlowOutcome as outcome:
                    return outcome

        results = list(await asyncio.gather(*(bounded(c) for c in calls)))
        if not return_exceptions and any(isinstance(r, FlowOutcome) for r in results):
            raise GatherFailed("a gathered call failed", results)
        return results

    async def step(self, fn: Callable[..., Any], *args: Any) -> Any:
        name = f"{fn.__qualname__}:{json.dumps(args, sort_keys=True)}"
        self.steps.append(fn.__qualname__)
        if name not in self.journal["steps"]:
            self.journal["steps"][name] = json.loads(json.dumps(fn(*args)))
        return self.journal["steps"][name]

    async def record_event(self, event: dict[str, Any]) -> None:
        self.events.append(event)

    async def permission_receipts(self, *, refresh: bool = False) -> dict[str, Any]:
        return {"status": "available", "receipts": []}

    async def tool_results(self, handle: str) -> list[dict[str, Any]]:
        owners = {}
        for row in self.journal["calls"].values():
            for verified in (
                row.get("value", {}).get("workflow_state", {}).get("audit", {}).get("verified", [])
            ):
                for edge in verified.get("evidence", []):
                    owners.setdefault(edge["task_handle"], row["handle"])
        return [
            source_fixture(int(match[1]), handle)
            for task, owner in owners.items()
            if owner == handle and (match := re.fullmatch(r"fetch_(\d+)", task))
        ]


# ----------------------------------------------------------------- the models
class Planner:
    """Stands in for the planner module: returns the directions it is given."""

    def __init__(self, questions: list[str | dict[str, Any]]) -> None:
        self.questions = questions
        self.asked: list[dict[str, Any]] = []

    def __call__(
        self,
        *,
        question: str,
        max_directions: int,
        capabilities: dict[str, Any],
        operational_evidence: dict[str, Any],
        format_problem: str = "",
    ) -> Any:
        self.asked.append(
            {
                "question": question,
                "max_directions": max_directions,
                "capabilities": capabilities,
                "operational_evidence": operational_evidence,
            }
        )
        return dspy.Prediction(
            directions=[
                flow_module.Direction.model_validate(q if isinstance(q, dict) else gap(q))
                for q in self.questions
            ]
        )


class Coordinator:
    """Stands in for the coordinator.

    Scripted with ``decisions`` (one per round), it returns them in order. Otherwise
    it follows up every proposed web gap no assignment has asked yet while rounds
    remain, and lists them as open questions when none do.
    """

    def __init__(self, decisions: list[dict[str, Any]] | None = None) -> None:
        self.decisions = None if decisions is None else list(decisions)
        self.given: list[dict[str, Any]] = []

    def __call__(
        self,
        *,
        question: str,
        plan: list[dict[str, Any]],
        assignments: list[dict[str, Any]],
        verified: list[dict[str, Any]],
        proposed_gaps: list[Any],
        researcher_tools: list[str],
        rounds_left: int,
        max_follow_ups: int | None,
        format_problem: str = "",
    ) -> Any:
        self.given.append(
            {
                "question": question,
                "plan": plan,
                "assignments": assignments,
                "verified": verified,
                "proposed_gaps": [row.model_dump() for row in proposed_gaps],
                "researcher_tools": researcher_tools,
                "rounds_left": rounds_left,
                "max_follow_ups": max_follow_ups,
            }
        )
        if self.decisions is not None:
            decision = self.decisions.pop(0) if self.decisions else {}
            return dspy.Prediction(
                across=decision.get("across", []),
                follow_ups=decision.get("follow_ups", []),
                open_questions=decision.get("open_questions", []),
            )
        asked = {row["question"] for row in assignments}
        rows = [
            {k: v for k, v in row.model_dump().items() if k != "gap_id"}
            for row in proposed_gaps
            if row.closure_kind == "web_research" and row.question not in asked
        ]
        if rounds_left:
            return dspy.Prediction(across=[], follow_ups=rows, open_questions=[])
        return dspy.Prediction(across=[], follow_ups=[], open_questions=rows)


class Writer:
    """Stands in for the writer module: cites every verified claim it was given."""

    def __init__(self, extra: str = "", repairable: bool = False) -> None:
        self.extra = extra
        self.repairable = repairable
        self.given: list[dict[str, Any]] = []

    def __call__(
        self,
        *,
        question: str,
        verified: list[Any],
        across: list[Any],
        unresolved_gaps: list[Any],
        delivery: dict[str, Any],
        operational_evidence: dict[str, Any],
        citation_problems: list[str],
        review_feedback: list[Any],
        previous_blocks: list[Any],
    ) -> Any:
        self.given.append(
            {
                "question": question,
                "verified": [c.model_dump() for c in verified],
                "across": across,
                "unresolved_gaps": [g.model_dump() for g in unresolved_gaps],
                "delivery": delivery,
                "operational_evidence": operational_evidence,
                "citation_problems": citation_problems,
                "review_feedback": [row.model_dump() for row in review_feedback],
            }
        )
        blocks = [{"text": "# Report", "kind": "structure", "claim_ids": []}]
        blocks += [
            {"text": c.claim, "kind": "source_fact", "claim_ids": [c.claim_id]} for c in verified
        ]
        extra = "" if self.repairable and (citation_problems or review_feedback) else self.extra
        if extra:
            blocks.append({"text": extra, "kind": "proposal", "claim_ids": []})
        return dspy.Prediction(blocks=blocks)


def source_fixture(n: int, auditor: str) -> dict[str, Any]:
    reference = {
        "session_id": "source-fixture",
        "scope": "test",
        "content_id": f"result_{n}",
        "sha256": hashlib.sha256(f"result {n}".encode()).hexdigest(),
    }
    return {
        "task": {
            "handle": f"fetch_{n}",
            "kind": "MCP",
            "status": "completed",
            "tool": "fetch",
            "backend": {"server": "web"},
            "owner": {"assignment_id": auditor},
            "terminal_at": "2026-01-01T00:00:00Z",
        },
        "result_reference": reference,
        "value": {
            "ok": True,
            "status": 200,
            "content": f"passage {n}",
            "url": f"https://example.org/{n}",
            "title": f"Source {n}",
        },
    }


def claim(n: int) -> dict[str, Any]:
    record = source_fixture(n, "critic")
    url = f"https://example.org/{n}"
    body_hash = hashlib.sha256(f"passage {n}".encode()).hexdigest()
    source_id = (
        "source_"
        + hashlib.sha256(
            json.dumps([record["result_reference"], url, body_hash], sort_keys=True).encode()
        ).hexdigest()[:24]
    )
    return flow_module.VerifiedClaim.model_validate(
        {
            "claim": f"claim {n}",
            "evidence": [
                {
                    "task_handle": f"fetch_{n}",
                    "source_url": url,
                    "quote": f"passage {n}",
                    "source_title": f"Source {n}",
                    "supports": f"claim {n}",
                    "source_id": source_id,
                    "offset": 0,  # runtime binding: the passage starts the page
                }
            ],
        }
    ).model_dump()


class Reviewer:
    """Script only the semantic judgment; production still binds actual source fixtures."""

    def __init__(self, issues: list[list[dict[str, Any]]] | None = None) -> None:
        self.issues = list(issues or [])
        self.given: list[dict[str, Any]] = []

    def __call__(self, **kwargs: Any) -> Any:
        self.given.append(kwargs)
        return dspy.Prediction(issues=self.issues.pop(0) if self.issues else [])


def gap(text: str, **closure: Any) -> dict[str, Any]:
    return flow_module.Gap.model_validate(
        {
            "question": text,
            "why": "it could change the answer",
            "answer_looks_like": "a filing",
            "closure_kind": "web_research",
            "required_tools": ["web_fetch"],
            "action": "",
            **closure,
        }
    ).model_dump()


def audit(
    verified: list[Any] = (),
    rejected: list[Any] = (),
    gaps: list[Any] = (),
    resolved: list[str] = (),
) -> dict:
    return {
        "answer": "audit summary",
        "workflow_state": {
            "audit": {
                "verified": list(verified),
                "rejected": list(rejected),
                "gaps": list(gaps),
                "resolved_gaps": [
                    {
                        "gap_id": gap(q)["gap_id"],
                        "basis": "new_evidence",
                        "reason": "The verified passage answers it",
                        "source_urls": [claim(1)["evidence"][0]["source_url"]],
                    }
                    for q in resolved
                ],
            }
        },
    }


class Children:
    """Scripted researcher and critic: researchers echo their direction; critics pop audits."""

    def __init__(self, audits: list[dict[str, Any]], fail: set[str] | None = None) -> None:
        self.audits = list(audits)
        self.fail = fail or set()

    def __call__(self, target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            question = payload["direction"]["question"]
            if question in self.fail:
                raise CallFailed(f"researcher on {question!r} failed", handle="task_failed")
            return {"answer": f"packet for {question}"}
        if target == "critic":
            return self.audits.pop(0) if self.audits else audit()
        raise AssertionError(f"unexpected target {target}")


def make_flow(
    planner: Planner,
    writer: Writer | None = None,
    reviewer: Reviewer | None = None,
    coordinator: Coordinator | None = None,
    **options: Any,
) -> Any:
    flow = DeepResearch()
    for key, value in DeepResearch.checked_options(options).items():
        setattr(flow, key, value)
    flow.planner = planner
    flow.coordinator = coordinator or Coordinator()
    flow.writer = writer or Writer()
    flow.reviewer = reviewer or Reviewer()
    return flow


def run(flow: Any, ctx: ScriptedCtx, question: str = "What changed?") -> dict[str, Any]:
    return asyncio.run(flow.forward(question, ctx))


def of(ctx: ScriptedCtx, target: str) -> list[dict[str, Any]]:
    return [row for row in ctx.calls if row["target"] == target]


def test_plan_research_verify_report() -> None:
    planner, writer, coordinator = Planner(["a", "b"]), Writer(), Coordinator()
    ctx = ScriptedCtx(Children([audit([claim(1)]), audit([claim(2)])]))
    flow = make_flow(
        planner,
        writer,
        coordinator=coordinator,
        researcher_model="acct/small",
        critic_model="acct/large",
    )

    result = run(flow, ctx)

    assert planner.asked == [
        {
            "question": "What changed?",
            "max_directions": None,
            "capabilities": flow_module._capabilities(ctx),
            "operational_evidence": {"status": "available", "receipts": []},
        }
    ]
    researchers = of(ctx, "researcher")
    assert [r["key"] for r in researchers] == ["research:d1", "research:d2"]
    assert [r["input"]["direction"]["question"] for r in researchers] == ["a", "b"]
    assert {r["model"] for r in researchers} == {"acct/small"}
    # One critic per researcher, each with only its researcher's packet.
    critics = of(ctx, "critic")
    assert [c["key"] for c in critics] == ["verify:1:d1", "verify:1:d2"]
    assert [c["label"] for c in critics] == ["Check: a", "Check: b"]
    assert {c["model"] for c in critics} == {"acct/large"}
    assert [c["evidence"] for c in critics] == [["task_1"], ["task_2"]]
    assert [[p["evidence"] for p in c["input"]["packets"]] for c in critics] == [
        ["packet for a"],
        ["packet for b"],
    ]
    assert "max_gaps" not in critics[0]["input"]
    assert ctx.steps == [
        "DeepResearch._plan",
        "DeepResearch._coordinate",
        "DeepResearch._write",
        "DeepResearch._review",
    ]
    (seen,) = coordinator.given
    assert seen["rounds_left"] == 1 and seen["max_follow_ups"] is None
    assert [row["claim_id"] for row in seen["verified"]] == [
        claim(1)["claim_id"],
        claim(2)["claim_id"],
    ]
    assert seen["assignments"] == [
        {"id": "d1", "question": "a", "round": 1, "outcome": {"verified": 1, "rejected": 0}},
        {"id": "d2", "question": "b", "round": 1, "outcome": {"verified": 1, "rejected": 0}},
    ]
    assert writer.given[0]["verified"] == [claim(1), claim(2)]
    assert result["verified"] == [claim(1), claim(2)]
    assert result["rejected"] == [] and result["gaps_unresolved"] == []
    assert result["rounds"] == 1 and result["citations_outside_verified"] == []
    assert [d["id"] for d in result["directions"]] == ["d1", "d2"]
    assert [r["handle"] for r in result["researchers"]] == ["task_1", "task_2"]
    revision = flow_module._permission_revision({"status": "available", "receipts": []})
    assert result["critics"] == [
        {
            "round": 1,
            "direction": direction,
            "handle": handle,
            "model": "acct/large",
            "operational_update": False,
            "evidence_review": False,
            "source_auditors": [handle],
            "permission_revision": revision,
            # What the critic's model read: its whole request, inline.
            "input_characters": len(render_input(call["input"])),
        }
        for (direction, handle), call in zip(
            (("d1", "task_3"), ("d2", "task_4")), critics, strict=True
        )
    ]
    # Researchers' and critics' sections are read per call, never merged.
    assert ctx.merged_gathers == 0
    (coordinated,) = [e for e in ctx.events if e["event"] == "coordinated"]
    assert coordinated["input_characters"] > 0
    (draft,) = [e for e in ctx.events if e["event"] == "report_draft"]
    assert (draft["attempt"], draft["claims_cited"], draft["claims_verified"]) == (1, 2, 2)
    assert "## Unresolved questions" not in result["answer"]
    assert result["answer"].startswith("# Report")


def test_a_follow_up_the_coordinator_chooses_gets_one_targeted_round() -> None:
    audits = [audit([claim(1)], gaps=[gap("who ruled?")]), audit(), audit([claim(2)])]
    ctx = ScriptedCtx(Children(audits))
    coordinator = Coordinator()

    result = run(make_flow(Planner(["a", "b"]), coordinator=coordinator), ctx)

    researchers = of(ctx, "researcher")
    assert [r["key"] for r in researchers] == ["research:d1", "research:d2", "research:g2.1"]
    assert researchers[2]["input"]["direction"]["question"] == "who ruled?"
    assert researchers[2]["input"]["round"] == 2
    third = of(ctx, "critic")[2]
    assert third["key"] == "verify:2:g2.1"
    # The follow-up's critic reads only the new packet; the ledger is merged by the flow.
    assert third["evidence"] == ["task_5"] and "earlier_audit" not in third["input"]
    assert [p["id"] for p in third["input"]["packets"]] == ["g2.1"]
    first, last = coordinator.given
    assert first["proposed_gaps"] == [gap("who ruled?")] and first["rounds_left"] == 1
    assert [row["id"] for row in last["assignments"]] == ["d1", "d2", "g2.1"]
    assert last["rounds_left"] == 0
    assert result["rounds"] == 2 and result["gaps_unresolved"] == []
    assert result["verified"] == [claim(1), claim(2)]


def test_the_report_is_written_only_from_verified_claims() -> None:
    rejected = {"claim": "the moon is cheese", "reason": "no source supports it", "source_url": ""}
    writer = Writer(extra="\n\nSee also [a blog](https://blog.example.net/post).", repairable=True)
    ctx = ScriptedCtx(Children([audit([claim(1)], rejected=[rejected])]))

    result = run(make_flow(Planner(["a"]), writer), ctx)

    given = json.dumps(writer.given)
    assert "the moon is cheese" not in given
    assert writer.given[0]["verified"] == [claim(1)]
    report, record = result["answer"].split("## Rejected claims", 1)
    assert "the moon is cheese" not in report
    assert "- the moon is cheese: no source supports it" in record
    assert result["rejected"] == [rejected]
    # The model corrects its draft once; an unverified citation is not delivered.
    assert result["citations_outside_verified"] == []
    assert result["rejected_draft_citations"] == ["https://blog.example.net/post"]
    assert len(writer.given) == 2
    assert {
        "event": "report_cites_unverified_source",
        "urls": ["https://blog.example.net/post"],
    } in (ctx.events)
    assert "https://blog.example.net/post" not in result["answer"]


def test_the_report_is_written_to_the_workspace_and_typed_for_the_caller(tmp_path: Path) -> None:
    ctx = ScriptedCtx(Children([audit([claim(1)], gaps=[gap("open")])]), workspace=tmp_path)

    result = run(make_flow(Planner(["a"]), max_rounds=0), ctx, "Why did the rule change?")

    path = Path(result["report_path"])
    assert path == tmp_path / "deep-research" / "why-did-the-rule-change-89abcdef.md"
    assert path.read_text(encoding="utf-8") == result["answer"]
    assert ctx.steps[-1] == "DeepResearch.forward.<locals>.persist_report"
    typed = result["workflow_state"]["deep_research"]
    assert typed["report_path"] == str(path) and typed["verified"] == [claim(1)]
    assert typed["gaps_unresolved"] == [gap("open")] and typed["rounds"] == 1
    assert typed["persistence"]["status"] == "verified"
    assert typed["persistence"]["text_sha256"] == typed["persistence"]["readback_text_sha256"]
    delivery = typed["delivery"]
    assert delivery["report_path"] == str(path)
    assert delivery["used"] == [claim(1)["evidence"][0]["source_url"]]
    assert delivery["verified_count"] == 1 and delivery["rejected_count"] == 0
    assert delivery["gaps_unresolved"] == typed["gaps_unresolved"]
    assert delivery["report_review"]["report_sha256"] == typed["persistence"]["text_sha256"]

    ctx = ScriptedCtx(Children([audit([claim(1)])]))
    assert run(make_flow(Planner(["a"])), ctx)["report_path"] == ""
    assert {"event": "report_not_written", "reason": "no_workspace"} in ctx.events


# ------------------------------------------------------------- the quote gate
class ResearcherFetched(ScriptedCtx):
    """The researcher (task_1) fetched source 1; critics fetch nothing themselves."""

    async def tool_results(self, handle: str) -> list[dict[str, Any]]:
        return [source_fixture(1, handle)] if handle == "task_1" else []


class TypedResearcher(Children):
    def __init__(self, audits: list[dict[str, Any]], claims: list[dict[str, Any]]) -> None:
        super().__init__(audits)
        self.claims = claims

    def __call__(self, target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "notes", "workflow_state": {"packet": {"claims": self.claims}}}
        return super().__call__(target, payload)


def finding(**fields: Any) -> dict[str, Any]:
    return {
        "text": "claim 1",
        "kind": "FACT",
        "url": "https://example.org/1",
        "quote": "passage 1",
    } | fields


def test_an_unchecked_claim_stays_rejected_unless_its_critic_verifies_it() -> None:
    wrong = finding(text="claim 9", quote="a passage the page lacks")
    ctx = ResearcherFetched(TypedResearcher([audit()], [wrong]))
    result = run(make_flow(Planner(["a"]), max_rounds=0), ctx)
    assert result["rejected"] == [
        {
            "claim": "claim 9",
            "reason": "Not verified: the quoted passage is not on the page the researcher "
            "fetched (checked by CLIO).",
            "source_url": "https://example.org/1",
        }
    ]

    # The critic fetched and verified the exact claim itself: it is not rejected.
    ctx = ResearcherFetched(TypedResearcher([audit([claim(1)])], [finding(quote="absent")]))
    result = run(make_flow(Planner(["a"]), max_rounds=0), ctx)
    assert result["verified"] == [claim(1)] and result["rejected"] == []


# ----------------------------------------------------------- blocked research
REFUSED = {
    "receipt_id": "refused-1",
    "tool_name": "web_search",
    "decision_status": "auto_denied",
    "action": "",
    "reason": "policy_deny",
}


class RefusingCtx(ScriptedCtx):
    """Every search a researcher makes is refused by a policy; a refused call leaves no result."""

    async def permission_receipts(self, *, refresh: bool = False) -> dict[str, Any]:
        researched = len(of(self, "researcher"))
        rows = [{**REFUSED, "receipt_id": f"refused-{researched}"}] if researched else []
        return {"status": "available", "receipts": rows}


def test_a_round_one_with_every_search_refused_stops_with_the_reason() -> None:
    ctx = RefusingCtx(Children([audit()]))
    with pytest.raises(FlowStall) as stalled:
        run(make_flow(Planner(["a", "b"])), ctx)
    assert stalled.value.stall == "research_blocked"
    assert "web_search" in str(stalled.value) and "policy_deny" in str(stalled.value)
    assert of(ctx, "critic") == []  # nothing to verify, no gap rounds
    assert [e["event"] for e in ctx.events if e.get("event") == "research_blocked"] == [
        "research_blocked"
    ]


# ------------------------------------------------ same-critic follow-up repair
class _CustomFetchCtx(ScriptedCtx):
    """Serves a custom fetched page body under ``fetch_1`` for the critic."""

    def __init__(
        self,
        script: Callable[[str, Any], dict[str, Any]],
        *,
        page_content: str,
        page_url: str = "https://example.gov/ferpa",
    ) -> None:
        super().__init__(script)
        self.page_content = page_content
        self.page_url = page_url

    async def tool_results(self, handle: str) -> list[dict[str, Any]]:
        if handle != "task_2":
            return []
        reference = {
            "session_id": "source-fixture",
            "scope": "test",
            "content_id": "result_ferpa",
            "sha256": hashlib.sha256(self.page_content.encode()).hexdigest(),
        }
        return [
            {
                "task": {
                    "handle": "fetch_1",
                    "kind": "MCP",
                    "status": "completed",
                    "tool": "fetch",
                    "backend": {"server": "web"},
                    "owner": {"assignment_id": handle},
                    "terminal_at": "2026-01-01T00:00:00Z",
                },
                "result_reference": reference,
                "value": {
                    "ok": True,
                    "status": 200,
                    "content": self.page_content,
                    "url": self.page_url,
                    "title": "FERPA Regulations",
                },
            }
        ]


def _ferpa_claim(quote: str) -> dict[str, Any]:
    return {
        "claim": "Schools may disclose records under 34 CFR §§99.31 without consent in listed cases.",
        "evidence": [
            {
                "task_handle": "fetch_1",
                "source_url": "https://example.gov/ferpa",
                "source_title": "FERPA Regulations",
                "quote": quote,
                "supports": "Names the section governing disclosure without prior consent.",
            }
        ],
    }


def test_failed_quote_follows_up_same_critic_with_actual_page_text() -> None:
    page = "Under 34 CFR §§99.31 and 99.34, an educational agency may disclose education records."
    seen_follow_up: list[str] = []

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            return audit([_ferpa_claim("§99.31(a)(8)")])
        if target == "follow_up:task_2":
            assert isinstance(payload, str)
            seen_follow_up.append(payload)
            return audit([_ferpa_claim("Under 34 CFR §§99.31 and 99.34")])
        raise AssertionError(f"unexpected target {target}")

    ctx = _CustomFetchCtx(script, page_content=page)
    result = run(make_flow(Planner(["FERPA rules"]), max_rounds=0), ctx)

    assert len(of(ctx, "critic")) == 1
    assert len(ctx.follow_ups) == 1
    assert ctx.follow_ups[0]["handle"] == "task_2"
    assert ctx.follow_ups[0]["key"] == "verify:1:d1:repair"
    assert "§99.31(a)(8)" in seen_follow_up[0]
    assert "§§99.31" in seen_follow_up[0]
    assert len(result["verified"]) == 1
    assert result["rejected"] == []
    assert result["critics"][0]["handle"] == "task_2"
    assert result["critics"][0]["source_auditors"] == ["task_2"]


def test_still_unbound_claim_after_follow_up_is_excluded() -> None:
    page = "Under 34 CFR §§99.31 and 99.34, an educational agency may disclose education records."

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            return audit([_ferpa_claim("§99.31(a)(8)")])
        if target == "follow_up:task_2":
            return audit([_ferpa_claim("§99.31(a)(99)")])
        raise AssertionError(f"unexpected target {target}")

    ctx = _CustomFetchCtx(script, page_content=page)
    result = run(make_flow(Planner(["FERPA rules"]), max_rounds=0), ctx)

    assert len(of(ctx, "critic")) == 1
    assert len(ctx.follow_ups) == 1
    assert result["verified"] == []
    assert len(result["rejected"]) == 1
    assert any(e.get("event") == "critic_unbound_claims_rejected" for e in ctx.events)


@pytest.mark.parametrize(
    "error",
    [
        CallRefused(
            "child unavailable",
            handle="task_2",
            reason_code="child_unavailable",
        ),
        TaskStateUncertain("turn state uncertain", handle="task_2"),
        CallCancelled("cancelled", handle="task_2"),
    ],
)
def test_follow_up_typed_error_reaches_flow_record_without_spawning_new_critic(
    error: FlowOutcome,
) -> None:
    page = "Under 34 CFR §§99.31 and 99.34, an educational agency may disclose education records."

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            return audit([_ferpa_claim("§99.31(a)(8)")])
        if target == "follow_up:task_2":
            raise error
        raise AssertionError(f"unexpected target {target}")

    ctx = _CustomFetchCtx(script, page_content=page)
    with pytest.raises(type(error)):
        run(make_flow(Planner(["FERPA rules"]), max_rounds=0), ctx)

    assert len(of(ctx, "critic")) == 1  # never silently spawns a second critic
    assert len(ctx.follow_ups) == 1
    failed = [e for e in ctx.events if e.get("event") == "critic_follow_up_failed"]
    assert len(failed) == 1
    assert failed[0]["critic"] == "task_2"
    assert failed[0]["reason"] == error.reason
    if error.details.get("reason_code"):
        assert failed[0]["reason_code"] == error.details["reason_code"]


# ----------------------------------------- covered search diagnostics vs gaps
def test_final_synthesis_removes_covered_engine_diagnostic_from_prose_and_appended_gaps() -> None:
    covered_gap = gap(
        "Primary search engine hit rate limit and CAPTCHA before fallback answered",
        closure_kind="design_limit",
        required_tools=[],
        why="Engine A returned 429 while Engine B supplied adequate results",
        answer_looks_like="Confirm whether Engine A recovers",
    )
    real_gap = gap(
        "Independent 2026 longitudinal replication measurements remain unpublished",
        why="Needed to confirm long-horizon stability",
        answer_looks_like="A peer-reviewed 2026 replication study",
    )
    diagnostic_prose = (
        "Executive caveat: Engine A returned rate limits and CAPTCHA status during search."
    )
    evidence_review_requests: list[dict[str, Any]] = []

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            if payload.get("evidence_review"):
                evidence_review_requests.append(payload)
                return {
                    "answer": "closed covered engine diagnostic",
                    "workflow_state": {
                        "audit": {
                            "verified": payload["earlier_audit"]["verified"],
                            "rejected": [],
                            "gaps": [],
                            "resolved_gaps": [
                                {
                                    "gap_id": covered_gap["gap_id"],
                                    "basis": "scope_correction",
                                    "reason": "Aggregate search returned adequate verified "
                                    "sources; covered per-engine diagnostics are internal "
                                    "execution metadata, not a material evidence gap.",
                                    "source_urls": [],
                                    "receipt_ids": [],
                                }
                            ],
                        }
                    },
                }
            return audit([claim(1)], gaps=[covered_gap, real_gap])
        raise AssertionError(f"unexpected target {target}")

    reviewer = Reviewer(
        [
            [
                {
                    "owner": "report",
                    "excerpt": diagnostic_prose,
                    "reason": "Covered search-engine diagnostics are internal metadata, not report caveats.",
                    "claim_ids": [],
                    "gap_ids": [],
                },
                {
                    "owner": "audit",
                    "excerpt": covered_gap["question"],
                    "reason": "Covered search-engine failure is internal execution metadata, not an evidence gap.",
                    "claim_ids": [],
                    "gap_ids": [covered_gap["gap_id"]],
                },
            ],
            [],
        ]
    )
    writer = Writer(extra=diagnostic_prose, repairable=True)
    ctx = ScriptedCtx(script)
    result = run(
        make_flow(Planner(["Topic coverage"]), writer=writer, reviewer=reviewer, max_rounds=0),
        ctx,
    )

    assert len(evidence_review_requests) == 1
    assert [g["gap_id"] for g in evidence_review_requests[0]["open_requirements"]] == [
        covered_gap["gap_id"]
    ]
    assert "rate limit" not in result["answer"].lower()
    assert "captcha" not in result["answer"].lower()
    assert real_gap["question"] in result["answer"]
    assert [g["gap_id"] for g in result["gaps_unresolved"]] == [real_gap["gap_id"]]
    assert any(
        row["gap_id"] == covered_gap["gap_id"] and row["basis"] == "scope_correction"
        for row in result["gap_resolutions"]
    )
    assert len(result["report_reviews"][0]["issues"]) == 2
    assert result["report_reviews"][-1]["status"] == "accepted_by_reviewer"


def test_evidence_review_handles_disputed_claim_and_gap_together() -> None:
    c1, c2 = claim(1), claim(2)
    covered_gap = gap(
        "Unresponsive secondary engine noted during covered aggregate search",
        closure_kind="design_limit",
        required_tools=[],
    )
    real_gap = gap("Primary regulatory filing for Q4 has not been released")
    evidence_review_requests: list[dict[str, Any]] = []

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            if payload.get("evidence_review"):
                evidence_review_requests.append(payload)
                return {
                    "answer": "withdrew overbroad claim and closed covered diagnostic gap",
                    "workflow_state": {
                        "audit": {
                            "verified": [],
                            "rejected": [
                                {
                                    "claim": c1["claim"],
                                    "reason": "Withdrawn during evidence review.",
                                    "source_url": c1["evidence"][0]["source_url"],
                                }
                            ],
                            "gaps": [],
                            "resolved_gaps": [
                                {
                                    "gap_id": covered_gap["gap_id"],
                                    "basis": "scope_correction",
                                    "reason": "Covered search diagnostic is not a material gap.",
                                    "source_urls": [],
                                    "receipt_ids": [],
                                }
                            ],
                        }
                    },
                }
            return audit([c1, c2], gaps=[covered_gap, real_gap])
        raise AssertionError(f"unexpected target {target}")

    reviewer = Reviewer(
        [
            [
                {
                    "owner": "audit",
                    "excerpt": c1["claim"],
                    "reason": "Overstates passage scope.",
                    "claim_ids": [c1["claim_id"]],
                    "gap_ids": [],
                },
                {
                    "owner": "audit",
                    "excerpt": covered_gap["question"],
                    "reason": "Covered search diagnostic is internal execution metadata.",
                    "claim_ids": [],
                    "gap_ids": [covered_gap["gap_id"]],
                },
            ],
            [],
        ]
    )
    ctx = ScriptedCtx(script)
    result = run(make_flow(Planner(["Topic coverage"]), reviewer=reviewer, max_rounds=0), ctx)

    assert len(evidence_review_requests) == 1
    assert [c["claim_id"] for c in evidence_review_requests[0]["earlier_audit"]["verified"]] == [
        c1["claim_id"]
    ]
    assert [g["gap_id"] for g in evidence_review_requests[0]["open_requirements"]] == [
        covered_gap["gap_id"]
    ]
    assert [c["claim_id"] for c in result["verified"]] == [c2["claim_id"]]
    assert [g["gap_id"] for g in result["gaps_unresolved"]] == [real_gap["gap_id"]]
    assert covered_gap["question"] not in result["answer"]
    assert real_gap["question"] in result["answer"]


def test_unscoped_audit_gap_issue_falls_back_to_full_ledger_scope() -> None:
    c1 = claim(1)
    covered_gap = gap(
        "Search source rotated after transient timeout while coverage stayed complete",
        closure_kind="design_limit",
        required_tools=[],
    )
    real_gap = gap("Regional subgroup breakdown is unavailable in public tables")
    evidence_review_requests: list[dict[str, Any]] = []

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            if payload.get("evidence_review"):
                evidence_review_requests.append(payload)
                return {
                    "answer": "closed covered diagnostic gap from full scope",
                    "workflow_state": {
                        "audit": {
                            "verified": payload["earlier_audit"]["verified"],
                            "rejected": [],
                            "gaps": [real_gap],
                            "resolved_gaps": [
                                {
                                    "gap_id": covered_gap["gap_id"],
                                    "basis": "scope_correction",
                                    "reason": "Covered search rotation is internal execution metadata.",
                                    "source_urls": [],
                                    "receipt_ids": [],
                                }
                            ],
                        }
                    },
                }
            return audit([c1], gaps=[covered_gap, real_gap])
        raise AssertionError(f"unexpected target {target}")

    reviewer = Reviewer(
        [
            [
                {
                    "owner": "audit",
                    "excerpt": c1["claim"],
                    "reason": "Recheck qualifier.",
                    "claim_ids": [c1["claim_id"]],
                    "gap_ids": [],
                },
                {
                    "owner": "audit",
                    "excerpt": covered_gap["question"],
                    "reason": "Covered search diagnostic should not remain an open gap.",
                    "claim_ids": [],
                    "gap_ids": [],
                },
            ],
            [],
        ]
    )
    ctx = ScriptedCtx(script)
    result = run(make_flow(Planner(["Topic coverage"]), reviewer=reviewer, max_rounds=0), ctx)

    assert len(evidence_review_requests) == 1
    assert {g["gap_id"] for g in evidence_review_requests[0]["open_requirements"]} == {
        covered_gap["gap_id"],
        real_gap["gap_id"],
    }
    assert [g["gap_id"] for g in result["gaps_unresolved"]] == [real_gap["gap_id"]]
    assert covered_gap["question"] not in result["answer"]
    assert real_gap["question"] in result["answer"]


def test_gap_only_review_cannot_reject_or_silently_change_undisputed_claim() -> None:
    c1, c2, c3 = claim(1), claim(2), claim(3)
    mutated_c2 = json.loads(json.dumps(c2))
    mutated_c2["evidence"][0]["supports"] = "silently altered support text"
    covered_gap = gap(
        "Primary search engine hit rate limit before fallback answered",
        closure_kind="design_limit",
        required_tools=[],
    )
    real_gap = gap("Longitudinal 2026 replication measurements remain unpublished")

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            if payload.get("evidence_review"):
                return {
                    "answer": "closed covered gap and unexpectedly touched undisputed claims",
                    "workflow_state": {
                        "audit": {
                            "verified": [mutated_c2, c3],
                            "rejected": [
                                {
                                    "claim": c1["claim"],
                                    "reason": "Unexpected rejection during gap-only review.",
                                    "source_url": c1["evidence"][0]["source_url"],
                                },
                                {
                                    "claim": "Paraphrased undisputed claim 1",
                                    "reason": "Unrequested rejection during gap-only review.",
                                    "source_url": c1["evidence"][0]["source_url"],
                                },
                            ],
                            "gaps": [],
                            "resolved_gaps": [
                                {
                                    "gap_id": covered_gap["gap_id"],
                                    "basis": "scope_correction",
                                    "reason": "Covered search diagnostic is internal metadata.",
                                    "source_urls": [],
                                    "receipt_ids": [],
                                }
                            ],
                        }
                    },
                }
            return audit([c1, c2], gaps=[covered_gap, real_gap])
        raise AssertionError(f"unexpected target {target}")

    reviewer = Reviewer(
        [
            [
                {
                    "owner": "audit",
                    "excerpt": covered_gap["question"],
                    "reason": "Covered search diagnostic is internal execution metadata.",
                    "claim_ids": [],
                    "gap_ids": [covered_gap["gap_id"]],
                }
            ],
            [],
        ]
    )
    ctx = ScriptedCtx(script)
    result = run(make_flow(Planner(["Topic coverage"]), reviewer=reviewer, max_rounds=0), ctx)

    assert result["verified"] == [c1, c2]
    assert result["rejected"] == []
    assert [g["gap_id"] for g in result["gaps_unresolved"]] == [real_gap["gap_id"]]
    assert covered_gap["question"] not in result["answer"]
    assert real_gap["question"] in result["answer"]
    assert "## Unverified claims" not in result["answer"]


def test_gap_only_review_preserves_new_evidence_for_genuine_gap_resolution() -> None:
    c1, c2, c3 = claim(1), claim(2), claim(3)
    real_gap = gap("Official 2026 benchmark table has not been verified yet")

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {"answer": "packet"}
        if target == "critic":
            if payload.get("evidence_review"):
                return {
                    "answer": "resolved genuine gap with new evidence while attempting extra edits",
                    "workflow_state": {
                        "audit": {
                            "verified": [c2, c3],
                            "rejected": [
                                {
                                    "claim": c1["claim"],
                                    "reason": "Unexpected rejection during gap-only review.",
                                    "source_url": c1["evidence"][0]["source_url"],
                                }
                            ],
                            "gaps": [],
                            "resolved_gaps": [
                                {
                                    "gap_id": real_gap["gap_id"],
                                    "basis": "new_evidence",
                                    "reason": "Verified from newly fetched 2026 source.",
                                    "source_urls": [c2["evidence"][0]["source_url"]],
                                    "receipt_ids": [],
                                }
                            ],
                        }
                    },
                }
            return audit([c1], gaps=[real_gap])
        raise AssertionError(f"unexpected target {target}")

    reviewer = Reviewer(
        [
            [
                {
                    "owner": "audit",
                    "excerpt": real_gap["question"],
                    "reason": "Verify whether the official 2026 table is now available.",
                    "claim_ids": [],
                    "gap_ids": [real_gap["gap_id"]],
                }
            ],
            [],
        ]
    )
    ctx = ScriptedCtx(script)
    result = run(make_flow(Planner(["Topic coverage"]), reviewer=reviewer, max_rounds=0), ctx)

    assert result["verified"] == [c1, c2]
    assert result["rejected"] == []
    assert result["gaps_unresolved"] == []
    assert any(
        row["gap_id"] == real_gap["gap_id"]
        and row["basis"] == "new_evidence"
        and row["source_urls"] == [c2["evidence"][0]["source_url"]]
        for row in result["gap_resolutions"]
    )
    assert c1["evidence"][0]["source_url"] in result["answer"]
    assert c2["evidence"][0]["source_url"] in result["answer"]
    assert real_gap["question"] not in result["answer"]


def test_controlled_end_to_end_search_fallback_excludes_covered_engine_diagnostic() -> None:
    """Controlled synthetic search-fallback flow (distinct from live external web search)."""

    c1 = claim(1)
    covered_gap = gap(
        "Engine A returned HTTP 429 rate limit and CAPTCHA before fallback Engine B answered",
        closure_kind="design_limit",
        required_tools=[],
    )
    real_gap = gap("Independent 2026 audit table remains unpublished")
    diagnostic_prose = "Note: Engine A returned HTTP 429 rate limit and CAPTCHA during search."
    critic_packets: list[dict[str, Any]] = []

    class SearchFallbackCtx(ScriptedCtx):
        async def tool_results(self, handle: str) -> list[dict[str, Any]]:
            if handle == "task_1":
                return [
                    {
                        "task": {
                            "handle": "search_1",
                            "kind": "MCP",
                            "status": "completed",
                            "tool": "search",
                            "backend": {"server": "web"},
                            "owner": {"assignment_id": handle},
                            "terminal_at": "2026-01-01T00:00:00Z",
                        },
                        "value": {
                            "ok": True,
                            "engine_errors": [
                                {
                                    "engine": "engine_a",
                                    "status": 429,
                                    "error": "rate limit and CAPTCHA challenge",
                                }
                            ],
                            "results": [
                                {
                                    "engine": "engine_b",
                                    "url": "https://example.org/1",
                                    "title": "Source 1",
                                    "snippet": "passage 1",
                                }
                            ],
                        },
                    },
                    source_fixture(1, handle),
                ]
            return []

    def script(target: str, payload: Any) -> dict[str, Any]:
        if target == "researcher":
            return {
                "answer": "Engine A returned 429; fallback Engine B returned Source 1.",
                "workflow_state": {"packet": {"claims": [finding()]}},
            }
        if target == "critic":
            if payload.get("evidence_review"):
                return {
                    "answer": "closed covered fallback diagnostic",
                    "workflow_state": {
                        "audit": {
                            "verified": payload["earlier_audit"]["verified"],
                            "rejected": [],
                            "gaps": [],
                            "resolved_gaps": [
                                {
                                    "gap_id": covered_gap["gap_id"],
                                    "basis": "scope_correction",
                                    "reason": "Covered search fallback returned adequate bound sources.",
                                    "source_urls": [],
                                    "receipt_ids": [],
                                }
                            ],
                        }
                    },
                }
            critic_packets.append(payload["packets"][0])
            return audit([c1], gaps=[covered_gap, real_gap])
        raise AssertionError(f"unexpected target {target}")

    reviewer = Reviewer(
        [
            [
                {
                    "owner": "report",
                    "excerpt": diagnostic_prose,
                    "reason": "Covered per-engine search diagnostics are internal metadata.",
                    "claim_ids": [],
                    "gap_ids": [],
                },
                {
                    "owner": "audit",
                    "excerpt": covered_gap["question"],
                    "reason": "Covered search fallback failure is not an open evidence gap.",
                    "claim_ids": [],
                    "gap_ids": [covered_gap["gap_id"]],
                },
            ],
            [],
        ]
    )
    writer = Writer(extra=diagnostic_prose, repairable=True)
    ctx = SearchFallbackCtx(script)
    result = run(
        make_flow(Planner(["Topic coverage"]), writer=writer, reviewer=reviewer, max_rounds=0),
        ctx,
    )

    assert len(critic_packets) == 1
    assert [row["fetch"] for row in critic_packets[0]["claims"]] == ["fetch_1"]
    assert any(
        event.get("event") == "claims_gated"
        and event.get("bound") == 1
        and event.get("unchecked") == {}
        for event in ctx.events
    )
    assert result["verified"] == [c1]
    assert result["rejected"] == []
    assert [g["gap_id"] for g in result["gaps_unresolved"]] == [real_gap["gap_id"]]
    assert c1["evidence"][0]["source_url"] in result["answer"]
    assert "rate limit" not in result["answer"].lower()
    assert "captcha" not in result["answer"].lower()
    assert covered_gap["question"] not in result["answer"]
    assert real_gap["question"] in result["answer"]
    assert result["report_reviews"][-1]["status"] == "accepted_by_reviewer"


def test_redirected_web_fetch_binds_claims_cited_by_requested_url() -> None:
    """Live clio-agent web_fetch reports redirects via ``requested_url`` + ``url``."""

    evidence_mod = _module("evidence.py")
    quote_gate_mod = _module("quote_gate.py")

    requested = "https://doi.org/10.1088/1742-6596/1620/1/012004"
    final = "https://iopscience.iop.org/article/10.1088/1742-6596/1620/1/012004"
    quote = "Voyager 1 crossed the heliopause into interstellar space."
    row = {
        "task": {
            "handle": "fetch_redirect_1",
            "kind": "MCP",
            "status": "completed",
            "tool": "fetch",
            "backend": {"server": "web"},
            "owner": {"assignment_id": "task_1"},
            "terminal_at": "2026-12-24T15:49:00Z",
        },
        "result_reference": {
            "session_id": "redirect-test",
            "scope": "tool",
            "content_id": "fetch_redirect_1",
            "sha256": hashlib.sha256(quote.encode()).hexdigest(),
        },
        "value": {
            "ok": True,
            "status": 200,
            "url": final,
            "requested_url": requested,
            "title": "Reconnection at the Heliopause",
            "content": quote,
        },
    }

    records = evidence_mod.source_records([row], {"task_1"})
    assert records["fetch_redirect_1"]["source_url"] == final
    assert records["fetch_redirect_1"]["requested_url"] == requested

    gated = quote_gate_mod.gate_claims(
        [
            {
                "text": "Voyager 1 crossed the heliopause.",
                "kind": "FACT",
                "url": requested,
                "quote": quote,
            }
        ],
        records,
    )
    assert len(gated["bound"]) == 1
    assert gated["unchecked"] == []

    verified = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Voyager 1 crossed the heliopause.",
            "evidence": [
                {
                    "task_handle": "fetch_redirect_1",
                    "source_url": requested,
                    "source_title": "Reconnection at the Heliopause",
                    "quote": quote,
                    "supports": "States Voyager 1 crossed the heliopause.",
                }
            ],
        }
    )
    assert evidence_mod.diagnose_claims([verified], records) == []


def test_pagination_and_empty_titles_use_leading_heading_without_dropping_numeric_titles() -> None:
    """Observed Gurnett PDF pagination/empty titles, plain numeric titles, and bad paper title."""

    evidence_mod = _module("evidence.py")

    url = (
        "https://space.physics.uiowa.edu/~dag/publications/"
        "2013_InSituObservationsOfInterstellarPlasmaWaveVoyager1_SCIENCE.pdf"
    )
    quote = "Electron plasma oscillations were observed from 23 October to 27 November 2012."
    expected = "In Situ Observations of Interstellar Plasma with Voyager 1"

    def fetch_row(handle: str, target_url: str, title: str, content: str) -> dict[str, Any]:
        return {
            "task": {
                "handle": handle,
                "kind": "MCP",
                "status": "completed",
                "tool": "fetch",
                "backend": {"server": "web"},
                "owner": {"assignment_id": "task_1"},
            },
            "result_reference": {
                "session_id": "title-check",
                "scope": "tool",
                "content_id": handle,
                "sha256": hashlib.sha256(content.encode()).hexdigest(),
            },
            "value": {
                "ok": True,
                "status": 200,
                "url": target_url,
                "requested_url": target_url,
                "title": title,
                "content": content,
            },
        }

    records = evidence_mod.source_records(
        [
            fetch_row("parallel_pdf", url, "1478 1489..1492", f"# {expected}\n\n{quote}"),
            fetch_row("exa_pdf", url, "", f"# {expected}\nURL: {url}\n\n{quote}"),
            fetch_row("num_1984", "https://example.org/1984", "1984", "# Site Banner\n\nBody."),
            fetch_row("num_2001", "https://example.org/2001", "2001", "# Site Banner\n\nBody."),
            fetch_row("unheaded_pdf", "https://example.org/raw.pdf", "1478 1489..1492", quote),
        ],
        {"task_1"},
    )
    assert records["parallel_pdf"]["source_title"] == expected
    assert records["exa_pdf"]["source_title"] == expected
    assert records["num_1984"]["source_title"] == "1984"
    assert records["num_2001"]["source_title"] == "2001"
    assert records["unheaded_pdf"]["source_title"] == "1478 1489..1492"

    claim_pdf = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Voyager 1 observed electron plasma oscillations in late 2012.",
            "evidence": [
                {
                    "task_handle": "parallel_pdf",
                    "source_url": url,
                    "source_title": "1478 1489..1492",
                    "quote": quote,
                    "supports": "Documents the late-2012 plasma oscillation event.",
                }
            ],
        }
    )
    assert evidence_mod.diagnose_claims([claim_pdf], records) == []
    assert claim_pdf.evidence[0].source_title == expected
    blocks = [
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Voyager 1 observed electron plasma oscillations in late 2012.",
            claim_ids=[claim_pdf.claim_id],
        )
    ]

    # Bad page-range title in literature metadata must not leak into inline or References links.
    bad_papers = {
        "url:" + evidence_mod.url_key(url): {
            "title": "1478 1489..1492",
            "authors": ["D. A. Gurnett"],
            "year": 2013,
            "ids": {"doi": "10.1126/science.1241681"},
        }
    }
    rendered = evidence_mod.render_report(blocks, [claim_pdf], papers=bad_papers)
    assert "1478 1489..1492" not in rendered
    assert rendered.count(f"[{expected}](<{url}>)") == 2

    # When both source and paper metadata hold only pagination, inline and References stay consistent.
    raw_claim = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Observed plasma oscillations.",
            "evidence": [
                {
                    "task_handle": "unheaded_pdf",
                    "source_url": "https://example.org/raw.pdf",
                    "source_title": "1478 1489..1492",
                    "quote": quote,
                    "supports": "Documents plasma oscillations.",
                }
            ],
        }
    )
    assert evidence_mod.diagnose_claims([raw_claim], records) == []
    raw_papers = {
        "url:" + evidence_mod.url_key("https://example.org/raw.pdf"): {
            "title": "1478 1489..1492",
            "authors": ["D. A. Gurnett"],
            "year": 2013,
        }
    }
    raw_rendered = evidence_mod.render_report(
        [
            evidence_mod.ReportBlock(
                kind="source_fact",
                text="Observed plasma oscillations.",
                claim_ids=[raw_claim.claim_id],
            )
        ],
        [raw_claim],
        papers=raw_papers,
    )
    assert "1478 1489..1492" not in raw_rendered
    assert raw_rendered.count("[Source](<https://example.org/raw.pdf>)") == 2


def test_consistent_source_titles_across_blocks_wrapped_headings_and_redirects() -> None:
    """Consistent order-independent titles per cited source, wrapped H1s, and DOI redirects."""

    evidence_mod = _module("evidence.py")

    gurnett_url = (
        "https://space.physics.uiowa.edu/~dag/publications/"
        "2013_InSituObservationsOfInterstellarPlasmaWaveVoyager1_SCIENCE.pdf"
    )
    gurnett_full = "In Situ Observations of Interstellar Plasma with Voyager 1"
    gurnett_short = "In Situ Observations of Interstellar"
    gurnett_q1 = "Electron plasma oscillations were observed from 23 October to 27 November 2012."
    gurnett_q2 = "The plasma density increased abruptly by a factor of about 40."

    stone_req = "https://www.science.org/doi/pdf/10.1126/science.1236408"
    stone_asset = "https://www.science.org/cms/asset/stone-2013/pap.pdf"
    stone_full = (
        "Voyager 1 Observes Low-Energy Galactic Cosmic Rays in a Region "
        "Depleted of Heliospheric Ions"
    )
    stone_mid = "Galactic Cosmic Rays in a Region"
    stone_quote = "Voyager 1 observed an abrupt increase in galactic cosmic rays."

    def fetch_row(
        handle: str,
        target_url: str,
        title: str,
        content: str,
        *,
        requested_url: str | None = None,
    ) -> dict[str, Any]:
        return {
            "task": {
                "handle": handle,
                "kind": "MCP",
                "status": "completed",
                "tool": "fetch",
                "backend": {"server": "web"},
                "owner": {"assignment_id": "task_1"},
            },
            "result_reference": {
                "session_id": "consistent-title-check",
                "scope": "tool",
                "content_id": handle,
                "sha256": hashlib.sha256(content.encode()).hexdigest(),
            },
            "value": {
                "ok": True,
                "status": 200,
                "url": target_url,
                "requested_url": requested_url or target_url,
                "title": title,
                "content": content,
            },
        }

    records = evidence_mod.source_records(
        [
            fetch_row(
                "gurnett_wrapped",
                gurnett_url,
                gurnett_short,
                f"# {gurnett_short}\n# Plasma with Voyager 1\n\n{gurnett_q1}",
            ),
            fetch_row(
                "stone_wrapped",
                "https://example.org/stone-wrapped.pdf",
                stone_mid,
                (
                    "# Voyager 1 Observes Low-Energy\n"
                    f"# {stone_mid}\n"
                    "# Depleted of Heliospheric Ions\n\n"
                    f"{stone_quote}"
                ),
            ),
            fetch_row(
                "stone_redirect",
                stone_asset,
                stone_mid,
                f"# {stone_mid}\n\n{stone_quote}",
                requested_url=stone_req,
            ),
            fetch_row(
                "stone_unmatched",
                "https://example.org/stone-partial-only.pdf",
                stone_mid,
                f"Voyager 1 Observes Low-Energy\n# {stone_mid}\nDepleted of Heliospheric Ions\n\n{stone_quote}",
            ),
        ],
        {"task_1"},
    )
    assert records["gurnett_wrapped"]["source_title"] == gurnett_full
    assert records["stone_wrapped"]["source_title"] == stone_full
    assert records["stone_unmatched"]["source_title"] == stone_mid

    # Two claims for the same Gurnett URL with conflicting full vs truncated titles.
    claim_full = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Late-2012 plasma oscillations were detected.",
            "evidence": [
                {
                    "task_handle": "gurnett_wrapped",
                    "source_url": gurnett_url,
                    "source_title": gurnett_full,
                    "quote": gurnett_q1,
                    "supports": "States the late-2012 oscillation interval.",
                }
            ],
        }
    )
    claim_short = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Plasma density rose by a factor of about 40.",
            "evidence": [
                {
                    "task_handle": "gurnett_alt",
                    "source_url": gurnett_url,
                    "source_title": gurnett_short,
                    "quote": gurnett_q2,
                    "supports": "States the 40x density increase.",
                }
            ],
        }
    )
    claim_stone = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Galactic cosmic rays increased abruptly.",
            "evidence": [
                {
                    "task_handle": "stone_redirect",
                    "source_url": stone_asset,
                    "source_title": stone_mid,
                    "quote": stone_quote,
                    "supports": "States the cosmic ray increase.",
                }
            ],
        }
    )
    blocks_ab = [
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Late-2012 plasma oscillations were detected.",
            claim_ids=[claim_full.claim_id],
        ),
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Plasma density rose by a factor of about 40.",
            claim_ids=[claim_short.claim_id],
        ),
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Galactic cosmic rays increased abruptly.",
            claim_ids=[claim_stone.claim_id],
        ),
    ]
    blocks_ba = [blocks_ab[1], blocks_ab[0], blocks_ab[2]]
    papers = {
        "doi:10.1126/science.1236408": {
            "title": stone_full,
            "authors": ["E. C. Stone"],
            "year": 2013,
            "venue": "Science",
            "ids": {"doi": "10.1126/science.1236408"},
        }
    }

    for claims_order, block_order in [
        ([claim_full, claim_short, claim_stone], blocks_ab),
        ([claim_short, claim_full, claim_stone], blocks_ba),
    ]:
        rendered = evidence_mod.render_report(
            block_order, claims_order, papers=papers, sources=records
        )
        assert f"[{gurnett_short}](" not in rendered
        assert rendered.count(f"[{gurnett_full}](<{gurnett_url}>)") == 3
        assert f"[{stone_mid}](" not in rendered
        assert rendered.count(f"[{stone_full}](<{stone_asset}>)") == 2
        assert "doi:10.1126/science.1236408" in rendered

    # Rolling /latest redirecting to distinct /paper-a and /paper-b must not cross-contaminate.
    latest_url = "https://example.org/latest"
    paper_a_url = "https://example.org/paper-a"
    paper_b_url = "https://example.org/paper-b"
    rolling_records = evidence_mod.source_records(
        [
            fetch_row(
                "latest_a",
                paper_a_url,
                "Solar Wind Density Measurements from Paper A",
                "Solar wind density measurements from Paper A.",
                requested_url=latest_url,
            ),
            fetch_row(
                "latest_b",
                paper_b_url,
                "Interstellar Magnetic Field Measurements from Paper B",
                "Interstellar magnetic field measurements from Paper B.",
                requested_url=latest_url,
            ),
        ],
        {"task_1"},
    )
    claim_a = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Paper A measured solar wind density.",
            "evidence": [
                {
                    "task_handle": "latest_a",
                    "source_url": paper_a_url,
                    "source_title": "Solar Wind Density Measurements from Paper A",
                    "quote": "Solar wind density measurements from Paper A.",
                    "supports": "States Paper A measurement.",
                }
            ],
        }
    )
    claim_b = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Paper B measured the interstellar magnetic field.",
            "evidence": [
                {
                    "task_handle": "latest_b",
                    "source_url": paper_b_url,
                    "source_title": "Interstellar Magnetic Field Measurements from Paper B",
                    "quote": "Interstellar magnetic field measurements from Paper B.",
                    "supports": "States Paper B measurement.",
                }
            ],
        }
    )
    rolling_papers = {
        "url:" + evidence_mod.url_key(paper_a_url): {
            "title": "Solar Wind Density Measurements from Paper A",
            "authors": ["A. Author"],
            "year": 2024,
            "ids": {"doi": "10.1000/paper-a"},
        },
        "url:" + evidence_mod.url_key(paper_b_url): {
            "title": "Interstellar Magnetic Field Measurements from Paper B",
            "authors": ["B. Author"],
            "year": 2025,
            "ids": {"doi": "10.1000/paper-b"},
        },
    }
    block_a = evidence_mod.ReportBlock(
        kind="source_fact", text="Paper A measured solar wind density.", claim_ids=[claim_a.claim_id]
    )
    block_b = evidence_mod.ReportBlock(
        kind="source_fact",
        text="Paper B measured the interstellar magnetic field.",
        claim_ids=[claim_b.claim_id],
    )
    for c_order, b_order in [
        ([claim_a, claim_b], [block_a, block_b]),
        ([claim_b, claim_a], [block_b, block_a]),
    ]:
        out = evidence_mod.render_report(
            b_order, c_order, papers=rolling_papers, sources=rolling_records
        )
        assert out.count(f"[Solar Wind Density Measurements from Paper A](<{paper_a_url}>)") == 2
        assert (
            out.count(
                f"[Interstellar Magnetic Field Measurements from Paper B](<{paper_b_url}>)"
            )
            == 2
        )
        assert "doi:10.1000/paper-a" in out
        assert "doi:10.1000/paper-b" in out

    # Observed live PubMed 23811226 ("Cookies must be enabled") and Science pap.pdf (split H2s / plain lines).
    pubmed_url = "https://pubmed.ncbi.nlm.nih.gov/23811226/"
    pubmed_title = (
        "Magnetic field observations as Voyager 1 entered the heliosheath depletion region"
    )
    pubmed_quote = "Voyager 1 entered the heliosheath depletion region in August 2012."
    science_pdf_url = (
        "https://www.science.org/cms/asset/07c39bc7-867e-43fe-b441-a242e6d513b6/pap.pdf"
    )
    exa_pdf_content = (
        "# In Situ Observations of Interstellar\n"
        "Science Express\n" * 9
        + "## In Situ Observations of Interstellar\n\n"
        "## Plasma With Voyager 1\n\n"
        "D. A. Gurnett, W. S. Kurth, L. F. Burlaga, N. F. Ness\n\n"
        f"{gurnett_q1}"
    )
    keenable_pdf_content = (
        "header line\n" * 107
        + "In Situ Observations of Interstellar\n"
        "Plasma With Voyager 1\n"
        "D. A. Gurnett, W. S. Kurth, L. F. Burlaga, N. F. Ness\n"
        f"{gurnett_q2}"
    )
    live_records = evidence_mod.source_records(
        [
            fetch_row(
                "pubmed_exa",
                pubmed_url,
                "Cookies must be enabled",
                f"# {pubmed_title}\n\nDOI: 10.1126/science.1235451\n\n{pubmed_quote}",
            ),
            fetch_row("science_exa", science_pdf_url, "", exa_pdf_content),
            fetch_row("science_keenable", science_pdf_url, "", keenable_pdf_content),
            fetch_row(
                "real_cookie_study",
                "https://example.org/privacy-study",
                "Cookies Must Be Enabled: Browser Privacy Study",
                "# Site Banner\n\nStudy body.",
            ),
            fetch_row(
                "section_stop",
                "https://example.org/section-stop",
                "",
                "# Voyager 1 Magnetic Field\n\n## Voyager 1 Magnetic Field\n\n## Abstract\n\nBody.",
            ),
            fetch_row(
                "press_release",
                "https://example.org/nasa-news",
                "NASA Spacecraft Embarks on Historic Journey",
                (
                    "# NASA Spacecraft Embarks on Historic Journey\n\n"
                    f"Cites {gurnett_full} (doi:10.1126/science.1241681). {gurnett_q1}"
                ),
            ),
        ],
        {"task_1"},
    )
    assert live_records["pubmed_exa"]["source_title"] == pubmed_title
    assert (
        live_records["science_exa"]["source_title"]
        == "In Situ Observations of Interstellar Plasma With Voyager 1"
    )
    assert (
        live_records["real_cookie_study"]["source_title"]
        == "Cookies Must Be Enabled: Browser Privacy Study"
    )
    assert live_records["section_stop"]["source_title"] == "Voyager 1 Magnetic Field"

    claim_pubmed = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Voyager 1 entered the heliosheath depletion region.",
            "evidence": [
                {
                    "task_handle": "pubmed_exa",
                    "source_url": pubmed_url,
                    "source_title": "Cookies must be enabled",
                    "quote": pubmed_quote,
                    "supports": "States entry into the heliosheath depletion region.",
                }
            ],
        }
    )
    claim_keenable = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Plasma density increased by a factor of about 40.",
            "evidence": [
                {
                    "task_handle": "science_keenable",
                    "source_url": science_pdf_url,
                    "source_title": "",
                    "quote": gurnett_q2,
                    "supports": "States the 40x density increase.",
                }
            ],
        }
    )
    claim_press = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Press release noted the late-2012 event.",
            "evidence": [
                {
                    "task_handle": "press_release",
                    "source_url": "https://example.org/nasa-news",
                    "source_title": "NASA Spacecraft Embarks on Historic Journey",
                    "quote": gurnett_q1,
                    "supports": "Press summary.",
                }
            ],
        }
    )
    assert evidence_mod.diagnose_claims([claim_pubmed, claim_keenable, claim_press], live_records) == []
    live_blocks = [
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Voyager 1 entered the heliosheath depletion region.",
            claim_ids=[claim_pubmed.claim_id],
        ),
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Plasma density increased by a factor of about 40.",
            claim_ids=[claim_keenable.claim_id],
        ),
        evidence_mod.ReportBlock(
            kind="source_fact",
            text="Press release noted the late-2012 event.",
            claim_ids=[claim_press.claim_id],
        ),
    ]
    # Without literature records: PubMed uses its H1, Keenable inherits sibling Exa's joined H2 title, press release stays distinct.
    rendered_no_lit = evidence_mod.render_report(
        live_blocks, [claim_pubmed, claim_keenable, claim_press], papers={}, sources=live_records
    )
    assert "Cookies must be enabled" not in rendered_no_lit
    assert rendered_no_lit.count(f"[{pubmed_title}](<{pubmed_url}>)") == 2
    assert (
        rendered_no_lit.count(
            f"[In Situ Observations of Interstellar Plasma With Voyager 1](<{science_pdf_url}>)"
        )
        == 2
    )
    assert (
        rendered_no_lit.count(
            "[NASA Spacecraft Embarks on Historic Journey](<https://example.org/nasa-news>)"
        )
        == 2
    )

    # Keenable alone with literature record resolves via exact corroborated title without relabeling press release.
    gurnett_lit = {
        "doi:10.1126/science.1241681": {
            "title": gurnett_full,
            "authors": ["D. A. Gurnett"],
            "year": 2013,
            "venue": "Science",
            "ids": {"doi": "10.1126/science.1241681"},
        }
    }
    keenable_only = {"science_keenable": live_records["science_keenable"], "press_release": live_records["press_release"]}
    rendered_keenable_lit = evidence_mod.render_report(
        [live_blocks[1], live_blocks[2]],
        [claim_keenable, claim_press],
        papers=gurnett_lit,
        sources=keenable_only,
    )
    assert rendered_keenable_lit.count(f"[{gurnett_full}](<{science_pdf_url}>)") == 2
    assert "doi:10.1126/science.1241681" in rendered_keenable_lit
    assert (
        rendered_keenable_lit.count(
            "[NASA Spacecraft Embarks on Historic Journey](<https://example.org/nasa-news>)"
        )
        == 2
    )

    # Keenable alone without literature or heading sibling falls back to Source without guessing.
    rendered_keenable_plain = evidence_mod.render_report(
        [live_blocks[1]], [claim_keenable], papers={}, sources={"science_keenable": live_records["science_keenable"]}
    )
    assert rendered_keenable_plain.count(f"[Source](<{science_pdf_url}>)") == 2

    # Prose/References mentions on untitled or interstitial pages, and pages with a distinct title, must not inherit a paper.
    mention_records = evidence_mod.source_records(
        [
            fetch_row(
                "untitled_pr",
                "https://example.org/press",
                "",
                f"Press note: NASA highlighted {gurnett_full} (doi:10.1126/science.1241681). Voyager crossed in 2012.",
            ),
            fetch_row(
                "cookie_refs",
                "https://example.org/cookie-refs",
                "Cookies must be enabled",
                f"Brief summary of heliosphere news.\n\nReferences\n{gurnett_full}\nD. A. Gurnett et al., 10.1126/science.1241681.",
            ),
            fetch_row(
                "distinct_full",
                "https://example.org/commentary",
                "Independent Commentary on Voyager Data",
                f"# {gurnett_full}\n\nIndependent commentary quote here.",
            ),
        ],
        {"task_1"},
    )
    c_pr = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Press note mentioned 2012 crossing.",
            "evidence": [
                {
                    "task_handle": "untitled_pr",
                    "source_url": "https://example.org/press",
                    "source_title": "",
                    "quote": "Voyager crossed in 2012.",
                    "supports": "States 2012 crossing.",
                }
            ],
        }
    )
    c_refs = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Summary noted heliosphere news.",
            "evidence": [
                {
                    "task_handle": "cookie_refs",
                    "source_url": "https://example.org/cookie-refs",
                    "source_title": "Cookies must be enabled",
                    "quote": "Brief summary of heliosphere news.",
                    "supports": "States summary.",
                }
            ],
        }
    )
    c_comm = flow_module.VerifiedClaim.model_validate(
        {
            "claim": "Commentary discussed Voyager data.",
            "evidence": [
                {
                    "task_handle": "distinct_full",
                    "source_url": "https://example.org/commentary",
                    "source_title": "Independent Commentary on Voyager Data",
                    "quote": "Independent commentary quote here.",
                    "supports": "States commentary.",
                }
            ],
        }
    )
    assert evidence_mod.diagnose_claims([c_pr, c_refs, c_comm], mention_records) == []
    rendered_mentions = evidence_mod.render_report(
        [
            evidence_mod.ReportBlock(kind="source_fact", text="P.", claim_ids=[c_pr.claim_id]),
            evidence_mod.ReportBlock(kind="source_fact", text="R.", claim_ids=[c_refs.claim_id]),
            evidence_mod.ReportBlock(kind="source_fact", text="C.", claim_ids=[c_comm.claim_id]),
        ],
        [c_pr, c_refs, c_comm],
        papers=gurnett_lit,
        sources=mention_records,
    )
    assert gurnett_full not in rendered_mentions
    assert "10.1126/science.1241681" not in rendered_mentions
    assert rendered_mentions.count("[Source](<https://example.org/press>)") == 2
    assert rendered_mentions.count("[Source](<https://example.org/cookie-refs>)") == 2
    assert (
        rendered_mentions.count(
            "[Independent Commentary on Voyager Data](<https://example.org/commentary>)"
        )
        == 2
    )

