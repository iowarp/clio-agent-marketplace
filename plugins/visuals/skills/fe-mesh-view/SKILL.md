---
name: fe-mesh-view
title: Show a Finite-Element Mesh, Its Load Case and Results
description: Use when a finite-element mesh or deck (.inp), a solver's results or a smoothed STL should be seen in the 3D view - the mesh itself, the supports and loads before any solve, a result colored and thresholded, a cut through the part - or drawn as a report figure.
keywords:
- level:L0
- 3d
- fea
- visualization
---

A finite-element model is checked by looking at it: is this the part, is it
held where the person thinks, is the load on the right face, where is the
stress. This skill turns a mesh, a deck or results into one file the CLIO 3D
view shows, and draws report figures from the same file. It runs no solver.

## The scripts

`SKILL_ROOT` is this skill's directory, as `load_skill` reports it. Both
scripts run through uv's shared cache:

```text
uv run --no-project --with "numpy>=1.24" python "SKILL_ROOT/scripts/fea_glb.py" inp DECK.inp -o OUT.glb [--cells] [--stage baseline|optimized] [--units mm]
uv run --no-project --with "numpy>=1.24" python "SKILL_ROOT/scripts/fea_glb.py" stl SURFACE.stl -o OUT.glb [--project-from FE.glb] [--stage baseline|optimized]
uv run --no-project --with "numpy>=1.24" python "SKILL_ROOT/scripts/fea_glb.py" info OUT.glb
uv run --no-project --with "numpy>=1.24" --with "matplotlib>=3.8" python "SKILL_ROOT/scripts/render_view.py" OUT.glb -o FIGURE.png --field FIELD [--frame N] [--threshold FIELD:MIN:MAX] [--range MIN:MAX] [--camera 'CAMERA_JSON' | --preset iso|front|side|top] [--title "TITLE"]
```

`fea_glb.py` needs only numpy, so a solver's own Python can load it too. A
program plugin's result reader (one that reads a solver's output database or
result file) takes this file's path as an argument and writes through it, so
every result lands in the same format.

The format is `clio.fea-mesh.v1`: a glTF binary with the mesh, node and cell
fields, and optional frames (increments, design cycles). Every command prints
the file's metadata, including each field's `min` and `max` and, for a deck,
its `setup`. That output is the source for every number next to a view;
`info` prints it again later.

## What `inp` reads

A flat input deck in the keyword format Abaqus and CalculiX share, which is
also what meshers write: `*NODE` and `*ELEMENT` blocks of solid elements
(tetrahedra, hexahedra, wedges; midside nodes are dropped for display). A
deck organised in `*Part` and `*Instance` blocks is refused with a message;
it is flattened first, or shown from the solver's results instead.

Beyond the mesh it reads the load case as the deck states it: node and
element sets (`*NSET`, `*ELSET`, with `GENERATE` and sets named inside sets),
`*SURFACE`, `*BOUNDARY`, and the loads `*CLOAD`, `*DLOAD` and `*DSLOAD`. A
deck that has any support or load gets:

- a **`SETUP` node field**: 0 free, 1 held, 2 loaded. A node is held where
  `*BOUNDARY` fixes it at zero. It is loaded where a concentrated force, a
  face pressure or a surface load acts, and also where `*BOUNDARY` prescribes
  a non-zero displacement, since a pull by displacement is the load. Loaded
  wins where both apply.
- a **`setup` entry in the printed metadata**: each material with its
  properties as written, the sections, each step's procedure, every support
  (set, degrees of freedom), every load (keyword, set or surface, direction
  or face, magnitude), how many nodes each touches, and `names_not_found` for
  a set or surface the deck uses and never defines.

Body loads (gravity, centrifugal) act on whole element sets. They are listed
in `setup` and mark no nodes.

## Choose the export

- **Look at the part or its load case**: a surface export (the default): the
  outer faces only, small and smooth.
- **Threshold it or look inside**: `--cells` keeps every element face, so the
  viewer can hide elements by a cell field and rebuild the surface. A cells
  export carries `X`, `Y` and `Z` cell fields, each element's centre, in the
  mesh's length unit. Larger; use it when the person will filter or cut.
- **A smoothed surface with results on it**: `stl SURFACE.stl --project-from
  FE.glb` carries node fields from an FE export onto the STL by nearest
  surface node.

## Show it

Register the `.glb` as an artifact and put its `artifact://` id in a
`clio.mesh-viewport.v1` component (the clio-workspace catalog skill has the
exact schema):

- `field` picks the coloring: `SETUP`, a result such as `S_MISES` (MPa) or
  `U_MAG` (mm), or any field the metadata lists. `showField` bound to a
  `CheckBox` toggles it.
- `thresholdField` with `thresholdMin` and `thresholdMax` keeps only the cells
  in range, on a cells export. Bound to a `clio.slider.v1` (it takes a `step`
  and a typed value; set `range: true` for both ends) the person moves the
  limits.
- `frame`, bound to a `clio.slider.v1` with `step: 1`, steps through frames.
- Views that share a `syncGroup` orbit together and share one color scale.

**A cut is a threshold.** The viewer has no cut plane. On a cells export,
`thresholdField: "X"` (or `Y`, `Z`) with `thresholdMax` at the cut position
hides every element whose centre lies beyond it, which opens the part along
that plane. The field's `min` and `max` in the metadata are the slider's
limits. The cut face follows element boundaries, so it is as jagged as the
mesh is coarse. One viewport holds one threshold: to see high stress inside
the part, threshold on the stress field; to see a section, threshold on a
coordinate and color by the stress.

## The load case, before any solve

A solve answers the question the deck asks, so the deck is what the person
checks first. Once a deck has its supports and loads, export it and show it
before running anything:

- the 3D view colored by `SETUP`, so held and loaded faces are where the
  person expects them;
- beside it, as text taken from the printed `setup`: the material and its
  properties with units, each support (which face or set, which directions),
  each load (where, direction, magnitude, unit), and the analysis type.

Units are not in a deck. State the unit system the numbers assume (for
example mm, N, MPa, tonne) next to them; a load case that is right in one
system is wrong by orders of magnitude in another.

```json
[
  {"id": "root", "component": "Row", "children": ["view", "facts"]},
  {"id": "view", "component": "clio.mesh-viewport.v1", "title": "Supports and load", "meshUri": "artifact://artifact_deck_mesh", "field": "SETUP", "height": 420, "weight": 2},
  {"id": "facts", "component": "Column", "children": ["material", "held", "loaded", "analysis"], "weight": 1},
  {"id": "material", "component": "Text", "text": "Material: NAME, E = VALUE MPa, nu = VALUE"},
  {"id": "held", "component": "Text", "text": "Held (1): FACE, directions DOFS, NODES nodes"},
  {"id": "loaded", "component": "Text", "text": "Loaded (2): FACE, WHAT of VALUE UNIT along AXIS, NODES nodes"},
  {"id": "analysis", "component": "Text", "text": "Analysis: PROCEDURE; units mm, N, MPa"}
]
```

A `SETUP` field with no loaded nodes, or with a held face that is a single
node, is worth saying out loud: it is usually a set that names the wrong
thing. `names_not_found` lists sets the deck uses without defining.

## Proposing a load case

The material, the supports and the load come from the person or from the
record that came with the part; `boundary-conditions` covers choosing them
for a stated objective. When the person asks whether something matters
mechanically and gives no objective, a simple, standard load case is a
reasonable start, and the way to offer it is to state it and show it:

- say what you chose and why: for example, one face held and the opposite
  face pulled by a small fraction of the part's length, because it loads the
  whole section evenly and makes stress around a feature easy to compare with
  the nominal stress; linear elastic with handbook constants for the stated
  material, because the question is where stress concentrates, not when the
  part yields;
- say what it does not represent: the part's service loading, residual
  stress, plasticity;
- show it with `SETUP` and the text above, then go on. The person can change
  any of it; nothing waits on a confirmation unless the person asked to
  approve it first.

A material the person has not named is asked for, or taken from the part's
record, since stiffness scales every stress in the answer.

## Report figures

The viewport's own "Save image" button gives the person a PNG of what they
see. A figure to cite renders from the same file with `render_view.py`. When
the surface binds `camera` to a path and a button sends it, that camera, with
the same field, frame, threshold and color range the view showed, reproduces
the view; `--range` with a shared range keeps figures of compared states on
one scale. Without a camera, `--preset iso|front|side|top`.

A completed mesh or result view is transcript content, not a pending
question. `ask_user(..., surface_id=...)` is for a real decision; inspection
controls alone ask nothing of the person.

## What the view is

A view is read by its field, unit, frame and averaging. Node fields are
averaged at nodes by whatever wrote them, so peaks read lower than
integration-point values. Fields projected onto a smoothed STL are
nearest-node copies, not a new solve. `SETUP` shows what the deck says, not
whether it is the right load case. A view never replaces the numbers the
person asked for; it shows where they are.
