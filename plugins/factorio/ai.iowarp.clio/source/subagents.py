"""The subagents of factorio."""

from clio import PromptFile, Subagent

evidence_critic = Subagent(
    "evidence_critic",
    prompt=PromptFile("prompt/subagents/evidence_critic.md"),
    description=(
        "Independently challenges evidence_researcher's draft synthesis with fresh source "
        "checks. Started by evidence_researcher, not directly."
    ),
    plugins=["web", "workspace"],
    tools=[
        "web_search",
        "web_fetch",
        "fs_read_file",
        "fs_list_directory",
        "fs_search_text",
        "view_image",
    ],
    max_iters=32,
)

evidence_leaf = Subagent(
    "evidence_leaf",
    prompt=PromptFile("prompt/subagents/evidence_leaf.md"),
    description=(
        "One bounded web-evidence lane for evidence_researcher, with fetched-source "
        "provenance. Started by evidence_researcher, not directly."
    ),
    plugins=["web", "workspace"],
    tools=[
        "web_search",
        "web_fetch",
        "fs_read_file",
        "fs_list_directory",
        "fs_search_text",
        "view_image",
    ],
    max_iters=32,
)

evidence_researcher = Subagent(
    "evidence_researcher",
    prompt=PromptFile("prompt/subagents/evidence_researcher.md"),
    description=(
        "Answers one evidence question from the literature: runs its own evidence_leaf lanes "
        "and an independent evidence_critic, and returns a critic-reviewed, cited synthesis "
        "with a full source audit."
    ),
    plugins=["workspace", "scientific-method", "delegation"],
    tools=[
        "fs_read_file",
        "fs_list_directory",
        "fs_search_text",
        "view_image",
        "spawn_agent_task",
        "spawn_agents_parallel",
    ],
    max_iters=72,
)

independent_reviewer = Subagent(
    "independent_reviewer",
    prompt=PromptFile("prompt/subagents/independent_reviewer.md"),
    description=(
        "Adversarially reviews research logic, evidence, physical formulation, generated "
        "files and verification claims by reading and checking the actual files, before any "
        "package is called ready."
    ),
    plugins=[
        "workspace",
        "shell",
        "scientific-method",
        "fea-methods",
        "manufacturing-processes",
        "science-log",
    ],
    tools=[
        "fs_read_file",
        "query_log",
        "fs_list_directory",
        "fs_search_text",
        "view_image",
        "shell_bash",
    ],
    max_iters=48,
)

research_methodologist = Subagent(
    "research_methodologist",
    prompt=PromptFile("prompt/subagents/research_methodologist.md"),
    description=(
        "Tests a research question's quality: hypotheses and rivals, scope, novelty burden, "
        "and whether the study logic can support the claim. Use for framing and study-design "
        "concerns."
    ),
    plugins=["workspace", "scientific-method", "science-log"],
    tools=[
        "fs_read_file",
        "query_log",
        "fs_list_directory",
        "fs_search_text",
        "view_image",
    ],
    max_iters=40,
)

simulation_methodologist = Subagent(
    "simulation_methodologist",
    prompt=PromptFile("prompt/subagents/simulation_methodologist.md"),
    description=(
        "Turns a research claim into a physically defensible, program-independent simulation "
        "formulation and validation plan: quantity of interest, idealization, materials, "
        "loads, mesh, optimization problem, sensitivities and benchmarks."
    ),
    plugins=["workspace", "shell", "visuals", "fea-methods", "manufacturing-processes"],
    tools=[
        "fs_read_file",
        "fs_list_directory",
        "fs_search_text",
        "fs_write_file",
        "fs_edit_file",
        "view_image",
        "shell_bash",
        "create_a2ui_surface",
        "update_a2ui_components",
        "update_a2ui_data_model",
        "inspect_a2ui_surface",
        "capture_a2ui_surface",
    ],
    max_iters=48,
)

virtual_lab = Subagent(
    "virtual_lab",
    prompt=PromptFile("prompt/subagents/virtual_lab.md"),
    description=(
        "Maps what the scientist can actually execute (equipment, software and licences, "
        "compute and scheduler, data, access, people, schedule) to the candidate methods, "
        "checking installed software and clusters itself where it can."
    ),
    plugins=["workspace", "shell", "visuals"],
    tools=[
        "fs_read_file",
        "fs_list_directory",
        "fs_search_text",
        "view_image",
        "shell_bash",
        "create_a2ui_surface",
        "update_a2ui_components",
        "update_a2ui_data_model",
        "inspect_a2ui_surface",
        "capture_a2ui_surface",
    ],
    max_iters=40,
)
