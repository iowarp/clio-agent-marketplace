---
name: calculix-small-check
title: Run a Small Local Check With CalculiX
description: Use when a small finite-element model needs a quick solve on this machine and no licensed solver is reachable, or to check a mesh and deck before a cluster run. Not for full-part or nonlinear production studies.
keywords:
- level:L2
- calculix
- small-scale
- local-check
---

CalculiX is a free finite-element solver that reads the same keyword decks
Abaqus does. Here it is a small-scale tool: one machine, threads only, for a
quick linear check of a small model, or to find out that a mesh and deck are
sound before they go to a cluster. Real parts and real material behaviour go
to Abaqus on a cluster. Say which of the two a result came from whenever you
report one.

## The scripts

`SKILL_ROOT` is this skill's directory, as `load_skill` reports it, and
`MESH_VIEW_ROOT` is the `fe-mesh-view` skill's directory.

```text
uv run --no-project "SKILL_ROOT/scripts/ccx_estimate.py" DECK.inp [--large-seconds 600] [--memory-fraction 0.5]
uv run --no-project python "SKILL_ROOT/scripts/install_ccx.py" [--check] [--package calculix] [--micromamba PATH]
uv run --no-project python "SKILL_ROOT/scripts/run_ccx.py" DECK.inp [--threads 1] [--ccx PATH]
uv run --no-project "SKILL_ROOT/scripts/ccx_to_glb.py" DECK.inp RESULTS.dat -o OUT.glb --exporter "MESH_VIEW_ROOT/scripts/fea_glb.py" [--surface] [--units mm]
uv run --no-project "SKILL_ROOT/scripts/pull_deck.py" MESH.inp -o DECK.inp --young E --poisson NU [--axis x|y|z] [--strain 0.01] [--face-tolerance 0.005]
```

Each prints JSON, which is the source for what you tell the person.

## Estimate first

`ccx_estimate.py` counts the deck's nodes and elements, reads the step
(procedure, geometric nonlinearity, plasticity, contact) and this machine's
cores and free memory, and gives an expected time and memory. Tell the person
the estimate before solving.

The estimate scales reference runs to the deck's size. For time: linear
static solves of tetrahedral meshes on one core took 20 s at 73,312 nodes and
323 s at 371,666 nodes, and the estimate follows the power law through those
two points. For memory: this skill's own runs peaked at 0.08 GB at 6,913
nodes and 1.3 GB at 100,316 nodes. They are reference points from a few
runs, not a model of the solver: other element types, a different solver
build or more threads move the result, and anything other than a linear
static step is outside them, where the figures are a lower bound.

When the estimate is large the script says so and why (`large`, `why`), and
recommends solving with `abaqus` through `slurm` on a cluster. "Large" is a
suggestion with two adjustable marks: an expected time above ten minutes
(`--large-seconds`), or expected memory above half of what is free
(`--memory-fraction`), or a deck that is not a plain linear static step.
Pass the recommendation on with the numbers. It stops nothing: if the person
wants the solve here, run it.

## Install

`install_ccx.py --check` says whether `ccx` is already there (this skill's
own install, or one on PATH). Without `--check` it installs the `calculix`
package from conda-forge with micromamba into this skill's own environment
under the user's cache folder (it prints the path), downloading micromamba
there first when none is on PATH. That is a download of roughly a hundred
megabytes and takes well under a minute on a good connection; say that it is
happening. Only the solver is installed. CalculiX's own pre- and
post-processor is not: meshes come from a mesher, and results are shown in
the 3D view.

## The deck

CalculiX reads a flat deck: `*NODE`, `*ELEMENT`, sets, `*MATERIAL` with
`*ELASTIC`, `*SOLID SECTION`, and a `*STEP` with its procedure, `*BOUNDARY`,
loads and output requests. For the results to reach the view, the step needs
`*EL PRINT, ELSET=<all elements>` with `S` (stresses into the `.dat` file);
`*NODE PRINT, NSET=<all nodes>` with `U` adds displacements, and
`*NODE PRINT, NSET=<held nodes>, TOTALS=ONLY` with `RF` the total reaction.

`pull_deck.py` writes the simplest useful check around a flat mesh: one end
face held, the opposite face moved along an axis by a fraction of the part's
length (1% unless told otherwise), one elastic material, with those output
requests. It prints the faces it found and how many nodes each has; a face
with a handful of nodes means the part has no flat end there and the sets
need choosing another way. The material constants are yours to supply, from
the person or the part's record. Units follow the mesh and the modulus
together: mm with MPa gives forces in N.

Show the load case before solving (`fe-mesh-view`: the 3D view colored by
`SETUP`, with material and load as text).

## Solve

`run_ccx.py` runs the solver in the deck's folder, where CalculiX writes its
results (`.dat`, `.frd`, `.sta`, `.cvg`) and the script a `.log`. It reports
whether the run completed, the time, the peak memory, and any `*ERROR` lines.
`--threads` sets the solver's threads; one is what the reference times are
for. A run that did not complete is read from its log, not retried blindly:
an unconstrained model, a missing set and an element with a negative
Jacobian each say so there.

## See the stress

`ccx_to_glb.py` reads the `.dat` file, averages each element's
integration-point stresses, reduces them to von Mises, and writes the view
file through the `fe-mesh-view` exporter, whose path is `--exporter`. The
default is a cells export: `S_MISES` per element, the element centres `X`,
`Y`, `Z`, `U_MAG` and `SETUP`, so the person can threshold on stress to see
where it is high inside the part, or cut on a coordinate. `--surface` gives
the outer surface with stress averaged at nodes. The printed `results` hold
the peak and mean element stress and the total reaction force; register the
`.glb` and show it as `fe-mesh-view` describes.

## What a result from here is

A linear elastic stress field on linear tetrahedra is a map of where stress
concentrates and by roughly how much. The peak value at a notch or a pore
depends on the mesh there and is not converged from one run; the reaction
force and the overall pattern are sturdier. Nothing here models yield,
contact, residual stress or fatigue. Report it as a small local check, with
the mesh size and the load case, and say what a production analysis would
add.
