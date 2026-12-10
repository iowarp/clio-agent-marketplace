---
name: segment-ct-volume
title: Segment a CT Volume
description: Use when a CT scan must be split into material, void and other phases - to know what a segmentation has to deliver for the later steps and to choose between the segmenters this conversation has.
keywords:
- level:L2
- ct
- segmentation
---

Every number that follows a CT scan (void fraction, pore sizes, the mesh, the
stress around a pore) is a property of the segmentation, not of the scan. So
the segmentation is the step a person most needs to see.

## What a segmentation delivers

Whatever program makes it, the result is one **label volume** (the
`read-ct-volume` skill defines the file): integer labels on the scan's own
grid, in x, y, z order, with the voxel spacing and origin in the header and
each label named in `segments`.

- Pores are the segment named `void`. The later steps look it up by that
  name.
- A segment named `material` is optional. Without it, everything that is not
  `void` is taken as material.
- The air around the part needs no label of its own. A threshold that marks
  the pores and the surrounding air with one `void` segment is fine: the
  statistics count only void that the material closes off (the
  `pore-statistics` skill says exactly how).
- Other phases (inclusions, a second material, a fixture) are further named
  segments.

With the label volume go the facts that make it repeatable: the threshold or
other values used, in the scan's grey units, and any crop or downsample
factor. `run-many-scans` keeps them as a recipe.

## Where a threshold goes

A scan blurs every surface over a few voxels, so the grey value climbs from
the void level to the material level across the edge and passes half-way
between them at the surface itself. That is why the usual threshold for
measuring volume is the half-way value between the two levels (the "ISO-50"
surface of CT metrology): read the void level and the material level from the
histogram's two peaks, or from the mean grey value inside a clear pore and in
clear material, and take the middle.

- A value nearer the void level shrinks every pore, and one nearer the
  material level grows them. The effect is largest on small pores, whose
  volume is mostly edge. `pore-statistics` reports how much the void fraction
  moves for a step either side; say that with the number.
- Otsu's method needs no peaks and is a fair first look, but it weighs the
  classes by their size. When pores are a small share of the voxels it sits
  nearer the void level than half-way, and the void comes out too small.
- A pore only a few voxels across never reaches the void level in the scan,
  so no threshold finds it reliably. Report the smallest pore size the count
  can be trusted for, from the voxel size, and do not read the count of
  pores below it as a result.

## Which segmenter

Use the one the person names. Otherwise choose from what this conversation
has enabled:

- **A segmenter a person can see and correct** (a program that shows the
  slices and the segments and lets the person paint, erase and undo while you
  work on the same scene) is the choice for scientific work. A threshold is a
  proposal; the person's eye on the slices is what turns it into a result.
- **A plain script** that thresholds and labels connected regions is a quick
  first look: enough to say whether a scan has porosity worth segmenting
  properly, or to check a small volume. Say that it is a rough answer when
  you report from it.
- **A segmentation that already exists** (the person's own, from another
  program) is converted to the label volume with `read-ct-volume` and used as
  it is. Reporting your numbers beside the ones that came with it shows
  whether the two agree.

When none is enabled, say which kinds exist and let the person choose; a
segmentation is not something to improvise silently.

## Before trusting one

- The grey-value histogram shows whether material and void separate into two
  peaks. A threshold between well-separated peaks is robust; one on the
  shoulder of a single broad peak moves the void fraction with every step,
  and the sensitivity rows of `pore-statistics` show by how much.
- Ring artefacts, beam hardening (a brighter rim, a darker core) and streaks
  from dense features shift grey values across the part, so one global
  threshold can over-segment the core and under-segment the rim. Looking at
  slices near the top, middle and bottom, and at the centre and the edge,
  shows it.
- Features a few voxels across are at the limit of what the scan resolves.
  Their count and size depend on the threshold more than on the part.
