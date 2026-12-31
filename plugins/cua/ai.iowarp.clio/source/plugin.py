"""The Cua Driver operator: a small, fast agent that carries out one desktop task.

The delegating agent decides that the desktop is the route and whether the person lets
the driver take the foreground, and hands this operator a bounded task. The operator holds
the driver's tools and nothing else, with the driver's efficient loop in its prompt from
its first step, so a task costs a few model steps on a fast model.
"""

from clio import Plugin, Prefers, PromptFile, Subagent

cua_operator = Subagent(
    "cua-operator",
    prompt=PromptFile("prompt/subagents/operator.md"),
    description=(
        "Use for every task that operates a desktop application through Cua Driver: it "
        "opens the application, works its windows, dialogs and fields in the background "
        "in a few batched calls and reports what it did with the evidence the application "
        "gave. Fast and cheap; it starts with only the task you write, so give it the "
        "goal, the exact values and file paths, what is already open, what counts as "
        "done, and whether the person has agreed to a step in the foreground. It works only on "
        "the desktop: check a saved file yourself."
    ),
    tools=["cua_run_steps", "cua_run_script", "cua_get_window_state", "cua_launch_app"],
    # The fleet's explore role (Fleet settings) names the fast model; unset, the provider's
    # fast family runs, and with none the delegating agent's model does.
    prefers=Prefers(role="explore", effort="low"),
    max_iters=80,
)


class Cua(Plugin):
    """Operate desktop applications in the background with the Cua Driver connector, while the
    person keeps working: the driver's own skill pack for its tools, its accessibility and
    pixel actions, background and foreground delivery, and each operating system's limits. It
    belongs to the Cua Driver connector: add it to a conversation while that connector is
    enabled."""

    title = "Cua Driver"
    version = "1.0.1"
    author = "IoWarp Team"
    license = "MIT"
    keywords = ["desktop", "gui", "accessibility", "cua driver"]
    requires = ["desktop-control"]
    subagents = [cua_operator]
