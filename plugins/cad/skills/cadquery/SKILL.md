---
name: cadquery
description: Use when a part should be modeled in CAD with CadQuery, such as a wing section, a duct, a vehicle body or a bracket, and exported as STEP or STL, for example as geometry for a simulation. Gives the tool that builds the script, the comments that make its dimensions changeable in the 3D view, and the export checks.
keywords: [cad, cadquery, step, stl, geometry, level:L2]
---

# CadQuery modeling

A part modelled as a script in the workspace can be read, changed by one
dimension and built again, by the agent and by the person in the 3D view.

## Build it with `cad_build`

`cad_build(path="models/bracket.py")` runs the script and writes the part
beside it: `bracket.step`, `bracket.stl` and `bracket.parts.json`, the list of its
parts with their sizes, volumes and whether each is a closed solid.

- The part is what the script names `result`, gives to
  `show_object(part, name="Plate")`, or exports itself. An `Assembly` keeps the
  names and colours of its parts, which is how the person finds them in the view.
- It has CadQuery, NumPy, SciPy and trimesh. The first use on a computer
  downloads them, several hundred MB, and says so while it runs.
- It runs in a copy of the script's folder. A path from there works, and files
  are written only when the script ran to its end. A failure names the line.
- `values={"WALL": 3}` builds with another number once. With
  `output="bracket-3mm"` the variant is kept beside the part. The script keeps
  its own numbers: a change of the design is an edit of the script.

Where there is no `cad_build`, the uv and the Python CLIO brings with it run the
script:

```bash
"$CLIO_UV" run --no-project --python "$CLIO_PYTHON" --with "cadquery>=2.8" --with trimesh python model.py
```

In PowerShell:

```powershell
& $env:CLIO_UV run --no-project --python $env:CLIO_PYTHON --with "cadquery>=2.8" --with trimesh python .\model.py
```

- The floor `cadquery>=2.8` is what makes it resolve: releases up to 2.6 have no
  wheels for Python 3.14, and uv then stops with "No solution found" before the
  script runs.
- The first run downloads the same packages, which a command timeout under 600 s
  can cut off; later runs reuse uv's cache.

## Dimensions the person can change

The 3D view lists the script's dimensions, builds the part with another number and
offers script and part together for the person to save. A dimension is a number
named once at the top level, with a comment that may say its unit, its limits and
what it is:

```python
WALL = 2.0  # mm, 1 to 10, thickness of the wall
HOLES = 4  # 1 to 12
LEAN = 30  # deg, at most 60
```

- Limits are where the part still makes sense, such as a fillet smaller than the
  wall. The view keeps to them, and so does `values`.
- Numbers that follow from others are computed from them in the script, so that
  one change keeps the part whole.
- The person's save is told to you before your next step. The script then has
  their number: read it again before you edit it.

## Model

- CadQuery has no units: a script is in whatever unit it is consistently
  written in (mm is the STEP and STL convention), and what +X, +Y and +Z mean
  for the part is known only if stated.
- Build solids from closed profiles: points through `polyline` or `spline`, then
  `close()`, then `extrude`, `loft`, `revolve` or `sweep`. A profile that does
  not close gives a face or nothing, not a solid.
- Angles and placement as explicit `rotate` and `translate` steps after the
  shape is built stay checkable; the bounding box after each shows where the
  part went.

## Export and check

- STEP carries the exact geometry and STL the mesh a solver or a viewer
  reads. `cad_build` writes both. A script that needs its own tolerance exports the
  STL itself: `cq.exporters.export(shape, "part.stl", tolerance=..., angularTolerance=...)`.
  A smaller tolerance gives a finer STL, so the tolerance is part of what the
  STL is.
- `isValid()`, the volume and the bounding box check the solid. The STL read
  back with trimesh shows whether it is watertight with consistent winding, its
  triangle count and its bounding box against the intended dimensions.
- A copy in a solver's own frame (an immersed-boundary grid, a mesher's
  domain), as a separate file with its transform recorded, leaves the design
  file as the person specified it.

## Hand it over

- `create_artifact` registers the STL and the STEP (purpose `deliverable`, the
  script in `used`). CLIO opens a registered STL or STEP in its 3D view, with the
  dimensions of the script that is beside it. A solver-frame copy is an
  `intermediate`.
- The `geometry-to-glb` skill is only for a mesh with per-vertex fields shown in a
  `clio.mesh-viewport.v1` component. A part needs no conversion to be seen.
