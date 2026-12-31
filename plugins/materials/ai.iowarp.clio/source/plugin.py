"""Materials science: the method, and a scientist to hand a question to."""

from clio import Plugin, PromptFile, Subagent

materials_scientist = Subagent(
    "materials_scientist",
    prompt=PromptFile("prompt/subagents/materials_scientist.md"),
    description=(
        "Explains why a material behaves as it does: processing history to microstructure "
        "to properties and service performance, for the specific material system and "
        "condition. Use for alloy behavior, heat treatment, microstructure and property "
        "questions."
    ),
    plugins=["workspace", "manufacturing", "scientific-method"],
    tools=["fs_read_file", "fs_list_directory", "fs_search_text", "view_image"],
    max_iters=64,
)


class Materials(Plugin):
    """Materials science method for metallic parts: processing-structure-property reasoning,
    metallic material classes, nickel superalloys as a family, microstructure description and
    measurement, heat treatment and material property claims, and the materials_scientist
    subagent."""

    title = "Materials Science"
    version = "0.6.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["materials", "metallurgy", "microstructure"]
    subagents = [materials_scientist]
