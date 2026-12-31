"""Factorio: its research-process subagents are in ``subagents.py``."""

from clio import Plugin

from .subagents import (
    evidence_critic,
    evidence_leaf,
    evidence_researcher,
    independent_reviewer,
    research_methodologist,
    simulation_methodologist,
    virtual_lab,
)


class Factorio(Plugin):
    """Factorio's identity and research process: its mission, specialist roster and working
    practice; the coordination, framing, study-log, audit and evidence fan-out skills; and its
    research-process subagents (methodologist, virtual lab, evidence researcher with its leaf
    and critic lanes, simulation methodologist, independent reviewer)."""

    version = "0.7.5"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["factorio", "research", "manufacturing"]
    requires = ["delegation", "science-log"]
    subagents = [
        evidence_critic,
        evidence_leaf,
        evidence_researcher,
        independent_reviewer,
        research_methodologist,
        simulation_methodologist,
        virtual_lab,
    ]
