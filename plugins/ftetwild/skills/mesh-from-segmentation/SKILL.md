---
name: mesh-from-segmentation
title: Mesh a Segmented Volume With fTetWild
description: Use when a label volume from a segmented scan should become a tetrahedral finite-element mesh - run fTetWild on the material's surface, get a .vtu to look at and a flat .inp for a solver, and read the report that compares the mesh with the segmentation.
keywords:
- level:L2
- ftetwild
- meshing
- ct
---

`scripts/mesh_from_segmentation.py` takes a label volume (the file
`ct-volumes` defines) and writes a tetrahedral mesh of its material, pores
included as real cavities. `SKILL_ROOT` is this skill's directory:

```text
uv run --no-project "SKILL_ROOT/scripts/mesh_from_segmentation.py" LABELS.nrrd --out DIR [--name mesh] [--edge-length-fac 0.05 | --edge-length-abs MM] [--epsilon 0.001] [--no-optimize] [--threads 0] [--material-name material] [--void-name void] [--volume-note-percent 0.5]
```

It writes `DIR/NAME.vtu` (to look at, with each element's scaled Jacobian),
`DIR/NAME.inp` (a flat deck: `*NODE`, then `*ELEMENT, TYPE=C3D4,
ELSET=MATERIAL`, numbered from 1, no parts or instances) and
`DIR/NAME.report.json`, and prints the report. Coordinates are millimetres in
the label volume's own frame.

## What it does

1. Material is the segment named `material` when the file has one, and
   otherwise every voxel that is not `void`. The report says which
   (`material_is`).
2. Marching cubes gives the material's surface, closed at the edges of the
   volume.
3. fTetWild fills the surface with tetrahedra. It is robust to the stepped,
   imperfect surface a voxel mask gives, and it is allowed to move the
   surface within `--epsilon` (a fraction of the bounding-box diagonal) to
   do so.
4. Node order is fixed so every element has a positive volume. fTetWild's
   own order is the reverse of what solvers expect, so the report's
   `node_order_reversed_elements` is normally every element; that is the fix
   working, not a fault.

## Element size

`--edge-length-fac` is the target edge length as a fraction of the part's
bounding-box diagonal; `--edge-length-abs` gives it in mm instead. The
default, 0.05, is a suggestion that comes from one run on a generated block
with several hundred pores; it is a starting point, not a recommendation for
any particular part. The report states the resulting length
(`ideal_edge_length_mm`) beside the voxel size, and `image-based-fe` covers
choosing it against the voxel size and the pore diameters: a fraction of the
whole part can be coarser than the pores the model is meant to resolve.
fTetWild refines near the surface where the geometry needs it, so cavities
get smaller elements than the bulk without being asked.

## The report

Read it to the person; it is how they know what the mesh is.

| In the report | What it says |
| --- | --- |
| `volume` | Mesh volume against material voxel count times voxel volume, and the difference in percent. `worth_a_second_look` marks a difference above `--volume-note-percent`. |
| `cavities` | Closed cavities in the mesh against closed voids in the labels, and under `differences` each one without a partner, with its coordinates in mm. |
| `quality` | The lowest and median scaled Jacobian (1 is a regular tetrahedron, 0 a flat one) and how many elements are below 0.1. |
| `elements`, `nodes` | Mesh size, which sets the solve's cost. |
| `seconds`, `peak_memory_gb` | What the run took. |

How to read them:

- **Volume.** The suggested mark for a second look is 0.5%, ten times the
  difference measured on the generated block. It is a prompt to look, not a
  limit: say the difference and what it suggests (a region lost or filled, a
  thin wall dropped), and go on when the person says so.
- **Cavities.** A count that matches does not need comment. A difference is
  located so it can be looked at in the segmentation: fTetWild can close the
  thin neck between two touching pores (one void in the labels, two cavities
  in the mesh) within its surface tolerance, or seal a pore that was barely
  open. Whether that matters depends on the question; for the largest pore or
  for two pores close together it can. A smaller `--epsilon` and a smaller
  edge length keep more of the labels' topology, at more elements and time.
- **Quality.** A few elements with a low scaled Jacobian are usual for an
  automatic tetrahedral mesh and most solvers accept them; where they sit
  (the `.vtu` shows it) says whether they are near a feature that matters.

The run fails, with exit code 1 and no `.inp`, in one case only: an element
that has no positive volume after the node-order fix, because no solver can
use that mesh. The report then gives where those elements are. Everything
else is reported and left to you and the person.

## Cost

Meshing time grows with the surface's detail more than with the volume's
size. As a guide from generated blocks with spherical pores on four cores: a
block 64 voxels on a side with a dozen pores took about a quarter of a
minute and a few tens of thousands of elements; one 256 voxels on a side
with several hundred pores took several minutes, under a gigabyte of memory,
and gave several hundred thousand elements. A real scan with rough surfaces
and many small pores takes longer than its voxel count suggests. Cropping to
the region of interest with `read-ct-volume` limits the meshed domain; on a
compute site, pilot sizing and check ordering follow `size-a-run`.

## A whole scanned part

A scan's voxel count does not say whether the part can be meshed; its surface
does. Nearly all the triangles of a whole part are its outside at voxel
detail, which a model of its pores does not need, and with them the mesher
did not finish a 930-million-voxel titanium scan in six hours on forty cores.
`--outside-step N` takes the outside from a grid N voxels coarser and keeps
every closed cavity at voxel detail, so the whole part with its pores is one
model. Measured on that scan with `--outside-step 4`, `--edge-length-fac 0.03`
and `--epsilon 0.0005` (a 4 µm tolerance at 5 µm voxels): 388,000 tetrahedra
in 40 minutes on forty cores with 14 GB, volume within 0.2 % of the labels,
and 1,867 of the labels' 2,494 closed cavities in the mesh. The ones lost are
the pores about as small as the tolerance: a smaller `--epsilon` keeps more
of them and takes longer, and the report lists every cavity that did not
come through, with its position. A void open to the outside follows the
coarse outside and is not kept.

On this route the script decides what is inside from the labels (the centre
of each tetrahedron against the material), not from the mesher's own test,
which emptied that same part.

So "too large" is a measurement, not a voxel count: mesh the whole part this
way as a batch job on the site that holds the labels, and use a block round
one pore at voxel detail for what the report shows was lost or for the stress
field at that pore. The script prints a line on stderr as each stage ends, so
a job that runs out of time shows how far it got.

## Where it runs

On this machine for volumes that fit. When the label volume is on a cluster
or another site, submit the same command there as a batch job (the script
needs only `uv` or a Python environment with its four packages) and bring
back the report and the `.inp`; the label volume stays where it is.

## After the mesh

`fe-mesh-view` shows the `.inp` in the 3D view and, once supports and loads
are added to the deck, the load case before any solve. The flat `.inp` is
what every solver plugin reads; a deck adds the material, section, sets,
boundary conditions and step around the `*NODE` and `*ELEMENT` blocks, or
includes this file.
