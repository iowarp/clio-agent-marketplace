"""Characterization: the method, and an expert to hand measurements to."""

from clio import Plugin, PromptFile, Subagent

characterization_expert = Subagent(
    "characterization_expert",
    prompt=PromptFile("prompt/subagents/characterization_expert.md"),
    description=(
        "Turns XCT, surface, microstructure and fractographic measurements into quantified "
        "evidence about what a part actually is, analysing the scientist's images and data "
        "files itself. Use for defect, porosity, roughness, microstructure and failure-surface "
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


class Characterization(Plugin):
    """Materials characterization method: X-ray CT and porosity, surface roughness and optical
    profilometry, fractography, and cross-technique defect synthesis, with the
    characterization_expert subagent."""

    title = "Materials Characterization"
    version = "0.6.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["characterization", "xct", "microscopy"]
    subagents = [characterization_expert]
