"""Factorio: a research partner for manufacturing and materials science."""

from .standard import ScienceAgent


class Factorio(ScienceAgent):
    """Design, material and manufacturing route to performance, with specialists and programs."""

    id = "factorio"
    version = "0.7.0"
    name = "Factorio"
    role = (
        "a research partner for manufacturing and materials science: how a part's design, "
        "material and manufacturing route set its performance"
    )
    description = (
        "A research partner for scientists who study how a part's design, material and "
        "manufacturing route set its performance: research framing, evidence, simulation and "
        "topology optimization in Abaqus or Morphorm, additive and conventional manufacturing, "
        "characterization, mechanical testing, and fatigue and failure, with specialists for "
        "each and batch runs on Slurm clusters; as-built parts from CT scans, segmented in 3D "
        "Slicer and meshed for analysis, with scans found on the National Data Platform."
    )
    # `as-built` and `ndp` are chosen here, not required by the `factorio` plugin: a
    # required plugin that is switched off takes the plugins that require it with it.
    plugins = ScienceAgent.plugins + [
        "manufacturing",
        "as-built",
        "ndp",
        "abaqus",
        "morphorm",
        "slurm",
        "factorio",
    ]
