"""Generic roles every agent with delegation can start.

Each role runs the delegating agent's own plugins (``derive=Derive.caller``), so a role
started by a manufacturing agent can read what that agent reads. All three are
read-only: tools that declare no side effects run, every other tool is refused.
"""

from clio import Derive, Effects, Prefers, PromptFile, Subagent

explore = Subagent(
    "explore",
    prompt=PromptFile("prompt/subagents/explore.md"),
    description=(
        "Use when answering means sweeping many files, folders, datasets or naming "
        "conventions, or you do not know where something lives, and you need only the "
        "conclusion, not the material. Read-only and fast: it locates and reads excerpts and "
        "reports each finding with its path and line; it does not review or judge. Say how "
        "thorough: quick, medium or thorough. For a lookup whose file you already know, "
        "search or read it yourself."
    ),
    derive=Derive.caller,
    effects=Effects.read,
    # The fleet's explore role (Fleet settings) picks a fast model; unset, it inherits.
    prefers=Prefers(role="explore"),
)

planner = Subagent(
    "planner",
    prompt=PromptFile("prompt/subagents/planner.md"),
    description=(
        "Read-only: designs a workflow for an assignment and returns it as run_workflow "
        "arguments in workflow_state, ready to start unchanged."
    ),
    derive=Derive.caller,
    effects=Effects.read,
    structured_outputs={"workflow_state": True},
)

review = Subagent(
    "review",
    prompt=PromptFile("prompt/subagents/review.md"),
    description=(
        "Read-only and independent: checks work or a claim against the material it rests "
        "on and returns a verdict with the evidence for each point."
    ),
    derive=Derive.caller,
    effects=Effects.read,
)
