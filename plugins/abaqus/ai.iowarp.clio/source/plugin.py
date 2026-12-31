"""Abaqus: the skills of the program, and an engineer to hand a package to."""

from clio import Plugin, PromptFile, Subagent

abaqus_engineer = Subagent(
    "abaqus_engineer",
    prompt=PromptFile("prompt/subagents/abaqus_engineer.md"),
    description=(
        "Turns an approved simulation formulation into a complete Abaqus (and, when asked, "
        "Tosca) package, runs it when Abaqus is reachable, and reports exactly what was "
        "generated, executed and checked. Use for Abaqus scripts, input decks, jobs and "
        "result extraction."
    ),
    plugins=["workspace", "shell", "fea-methods", "manufacturing-processes", "slurm"],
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


class Abaqus(Plugin):
    """The Abaqus program: scripting, running and auditing Abaqus/Standard and Explicit
    packages, Tosca optimization runs, 3D views and report figures of meshes and results, the
    abaqus-topology views, and the abaqus_engineer subagent."""

    version = "0.7.1"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["abaqus", "tosca", "fea", "simulation"]
    requires = ["shell", "visuals"]
    subagents = [abaqus_engineer]
