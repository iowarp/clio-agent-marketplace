---
name: image-based-fe
title: Build a Finite-Element Model From a Segmented Image
description: Use when a mesh is made from a segmented scan so that pores or other imaged features are modelled explicitly - choosing element size against voxel size, checking the mesh against the segmentation by volume and cavity count, and knowing what a surface tolerance can change.
keywords:
- level:L1
- fea-methods
---

A mesh built from a segmented image models the part as it was made: each
pore, inclusion or surface flaw the scan resolved is geometry in the model.
That is its value, and also its risk, because three approximations now sit
between the part and the stress: the scan's resolution, the segmentation,
and the mesher's reading of the segmented surface. The checks below keep the
third from changing the first two unnoticed.

## Element size against voxel size

The voxel is the smallest thing the image knows. Two sizes then matter:

- **Feature size in voxels.** A pore a few voxels across has a shape set
  mostly by the voxel grid and the threshold. A stress concentration computed
  at such a pore is a property of the staircase, not of the pore. Features
  resolved by many voxels across carry their shape; smaller ones are better
  reported as present than analysed for peak stress.
- **Element size against feature size.** The stress around a cavity varies
  over a distance comparable to its radius, so the elements at its surface
  need to be a fraction of that radius for the peak to be captured, while
  the bulk can be far coarser. An element size chosen as a fraction of the
  whole part's size can be larger than the pores it is meant to resolve;
  compare it with the pore diameters from the pore statistics before
  trusting a stress at a pore.

Elements much smaller than a voxel add cost without adding information: they
follow voxel steps the scan did not measure. A surface extracted from voxels
is stepped, and a mesher that smooths within a tolerance of about a voxel
removes steps that are artefacts; a tolerance of several voxels removes
features that are real.

Linear tetrahedra, the usual output of an automatic mesher, are stiff in
bending and coarse for stress; the `meshing` skill's convergence reasoning
applies unchanged. A peak stress read from one mesh density is a number
without an error bar.

## Check the mesh against the segmentation

Two comparisons are cheap and catch most failures. Both are between the mesh
and the label volume it came from, not the scan.

- **Volume.** The mesh's volume against the material voxel count times the
  voxel volume. A stepped surface replaced by a smooth one changes the volume
  slightly; a difference well beyond that means material was added or lost
  (a thin wall dropped, a region filled). State the difference as a
  percentage with the report, whatever it is.
- **Cavity count.** The number of closed cavities in the mesh against the
  number of closed voids in the labels, with each difference located. One
  cavity more or fewer among hundreds does not change a void fraction, but it
  can decide the answer when the question is about the largest pore or about
  two pores close together.

A lowest element quality (for example the scaled Jacobian) says whether the
solver will accept the mesh and where its results are least reliable; it does
not say the mesh represents the part.

## What a surface tolerance can change

A mesher that is allowed to move the surface within a tolerance trades
fidelity for robustness. Within that tolerance it can:

- **close a thin neck** between two touching pores, turning one cavity into
  two, or the reverse, bridging two pores separated by a wall thinner than
  the tolerance. The ligament between close pores is exactly where stress
  concentrates and cracks link, so this changes the mechanics, not only the
  count;
- **seal a pore that was open to the surface** through a narrow channel, or
  open one that sat just under it;
- **round sharp re-entrant features**, lowering the peak stress there.

Where a cavity difference is located, look at that place in the segmentation
before deciding whether it matters for the question. Tightening the tolerance
and the local element size and meshing again shows whether the feature
survives.

## What to report with the model

The voxel size; the segmentation the mesh came from and its threshold
sensitivity; element type and target size, and the size at the cavities; the
volume difference and the cavity comparison; the lowest element quality; and
which features were below the size the model can resolve. A stress result
from an image-based model is conditional on all of them.
