---
name: abaqus-visualization
title: Visualize Abaqus Geometry and Results
description: Use when an Abaqus mesh (.inp), result fields (.odb) or Tosca STL should be shown as an interactive 3D view or a report figure rather than described.
keywords:
- level:L2
- abaqus
---

Scientists read FEA output by looking at it: turning the part, coloring it by a
result, hovering to read a value, cutting it open. This skill reads Abaqus
results out of an ODB. The file it writes, the view that shows it and the
report figures are the `fe-mesh-view` skill's (in `visuals`), which also
exports an `.inp` mesh with its load case and a Tosca STL without Abaqus. This
skill does not run Abaqus; it starts from files a run already wrote.

## The files and how to run them

Two skills hold the scripts. `SKILL_ROOT` is this skill's directory, and
`MESH_VIEW_ROOT` is the `fe-mesh-view` skill's directory (`load_skill` reports
each skill's own path):

| Script | Where | Runs in | Reads |
| --- | --- | --- | --- |
| `odb_to_glb.py` | `SKILL_ROOT/scripts` | `abaqus python` (Abaqus 2024 or newer, Python 3) | an ODB: mesh, S (von Mises), U, PEEQ, Tosca density, one or all frames |
| `fea_glb.py` | `MESH_VIEW_ROOT/scripts` | `uv run` with numpy | a flat `.inp` mesh and its load case, a Tosca STL, or another `.glb` to project from |
| `render_view.py` | `MESH_VIEW_ROOT/scripts` | `uv run` with numpy and matplotlib | a `.glb`, to draw a report figure |

`odb_to_glb.py` needs Abaqus's own interpreter, which brings its own numpy. It
writes the file through `fea_glb.py`, whose path it takes as `--exporter`:

```text
abaqus python "SKILL_ROOT/scripts/odb_to_glb.py" Job.odb -o job.glb --stage baseline --exporter "MESH_VIEW_ROOT/scripts/fea_glb.py"
```

When the ODB lives on another machine (a cluster login node), copy
`odb_to_glb.py` and `fea_glb.py` there, run it next to the ODB with
`--exporter` pointing at the copy, and bring back only the `.glb`.

The file format is `clio.fea-mesh.v1`: a glTF binary with the mesh, node and
cell fields, and optional frames (increments, design cycles). The command
prints the file's metadata, including each field's `min`/`max`; that output is
the only source for the numbers next to a view.

## Choose the export

- **A result to look at**: a surface export, the outer faces only, small and
  smooth: `odb_to_glb.py Job.odb -o job.glb --stage baseline --exporter ...`.
  Geometry without results comes straight from the `.inp` through
  `fe-mesh-view`. Hierarchical `.inp` files (with `*Part`/`*Instance`) go
  through the ODB instead; `fea_glb.py` refuses them.
- **Something to threshold or look inside**: a cells export (`--cells`), which
  keeps every element face so the viewer can hide elements by a cell field and
  rebuild the surface. It also carries each element's centre as `X`, `Y` and
  `Z`, so a cut is a threshold on one of them. Larger; use it when the
  scientist will filter.
- **A quantity over increments or cycles**: add `--frames all` (and
  `--frame-label Increment` or `Cycle`). The viewer's `frame` then steps
  through them.
- **A Tosca design**: `--iso ISO_VALUE` keeps the elements at or above that
  density in a surface export, the stress source `fe-mesh-view` projects onto
  Tosca's smoothed STL.

## Show it, and report figures

`fe-mesh-view` covers the `clio.mesh-viewport.v1` view (coloring by `S_MISES`
in MPa, `U_MAG` in mm, `PEEQ`, or `DENSITY` from 0 to 1; thresholds; frames;
synced views), showing a deck's supports and loads before a solve, and
rendering a report figure with `render_view.py` from the same file.
`visualize-topology-optimization` builds on both skills with ready-made views
for topology optimization results.

## What the view is

A view is read by its field, unit, frame, and averaging: stresses are
element-nodal values averaged at nodes (Abaqus/CAE's "Avg: 100%"), so peaks
at notches read lower than integration-point values. Projected fields on a
smoothed STL are nearest-node copies from the FE mesh, not a new solve. A view
never replaces the numbers the scientist asked for; it shows where they are.
