"""Fatigue and failure: the method, and an expert to hand a life question to."""

from clio import Plugin, PromptFile, Subagent

fatigue_failure_expert = Subagent(
    "fatigue_failure_expert",
    prompt=PromptFile("prompt/subagents/fatigue_failure_expert.md"),
    description=(
        "Predicts fatigue life and reasons about failure mechanisms by combining simulation "
        "stresses, material properties, measured defects and test data, and runs the life "
        "calculations itself. Use for fatigue life, crack initiation, fracture and failure "
        "questions."
    ),
    plugins=["workspace", "shell", "manufacturing", "scientific-method"],
    tools=[
        "fs_read_file",
        "fs_list_directory",
        "fs_search_text",
        "fs_write_file",
        "fs_edit_file",
        "view_image",
        "shell_bash",
        "prepare_execution_runtime",
    ],
    max_iters=64,
)


class Fatigue(Plugin):
    """Fatigue and failure method: regime and mechanism, high-cycle and multiaxial fatigue,
    critical-plane (Fatemi-Socie) and defect-driven life prediction, fracture mechanics and
    crack initiation, with the fatigue_failure_expert subagent."""

    title = "Fatigue and Failure"
    version = "0.6.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["fatigue", "fracture", "failure-analysis"]
    subagents = [fatigue_failure_expert]
