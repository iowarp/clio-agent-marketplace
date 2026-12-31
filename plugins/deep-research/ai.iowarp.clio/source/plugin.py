"""Deep research: the flow, and the two subagents it runs."""

from clio import Plugin, PromptFile, Subagent

from .flows.deep_research import DeepResearch as DeepResearchFlow

critic = Subagent(
    "critic",
    prompt=PromptFile("prompt/subagents/critic.md"),
    description="Repeatable direct leaf that independently verifies one researcher's evidence packet (claims bound to the pages it fetched, with the text around each quote), fetching itself where needed, and returns a typed audit in workflow_state.audit: verified claims (claim, fetched source, supporting quote), rejected claims with reasons, and the open questions its direction leaves.",
    plugins=["web", "literature"],
    tools=["web_search", "web_fetch", "literature_lookup"],
    max_iters=32,
    # The deep-research flow branches on the typed audit; it validates the shape.
    structured_outputs={"workflow_state": True},
)

researcher = Subagent(
    "researcher",
    prompt=PromptFile("prompt/subagents/researcher.md"),
    description="Repeatable direct leaf that investigates one research direction with web search and fetch and scholarly literature search and lookup, returning a compact fact-versus-inference evidence packet (each finding with its fetched URL and supporting quote) and an auditable search/fetch log.",
    plugins=["web", "literature"],
    tools=["web_search", "web_fetch", "literature_search", "literature_lookup"],
    max_iters=20,
    # Its findings travel to the critic typed (workflow_state.packet.claims).
    structured_outputs={"workflow_state": True},
)


class DeepResearch(Plugin):
    """Deep web research as a flow: a planner chooses research directions, repeatable web
    researcher subagents investigate them in parallel, each researcher's quotes are checked
    against the pages it fetched and one independent web-enabled critic per researcher returns
    a typed audit (verified claims with fetched source and quote, rejected claims, open
    questions), a coordinator reasons across the verified evidence and decides any follow-up
    research within bounded rounds, and a Markdown report is written only from verified claims.
    """

    version = "0.6.3"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["research", "web", "citations", "report", "flow"]
    requires = ["delegation"]
    flows = [DeepResearchFlow]
    subagents = [critic, researcher]
