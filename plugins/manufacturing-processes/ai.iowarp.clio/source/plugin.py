"""Manufacturing processes: the method, and an expert to hand a route question to."""

from clio import Plugin, PromptFile, Subagent

manufacturing_expert = Subagent(
    "manufacturing_expert",
    prompt=PromptFile("prompt/subagents/manufacturing_expert.md"),
    description=(
        "Traces how a design becomes a physical part: process choice and parameters, build "
        "orientation, manufacturability, post-processing and finishing, and what each step "
        "does to the part. Use for any additive or conventional manufacturing route question."
    ),
    plugins=["workspace", "manufacturing", "scientific-method"],
    tools=["fs_read_file", "fs_list_directory", "fs_search_text", "view_image"],
    max_iters=64,
)


class ManufacturingProcesses(Plugin):
    """How a design becomes a part: process families (additive and conventional), additive
    process parameters and their defects, build orientation, manufacturability checks,
    post-processing and surface finishing, and the manufacturing_expert subagent."""

    version = "0.6.2"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["manufacturing", "additive-manufacturing", "process"]
    subagents = [manufacturing_expert]
