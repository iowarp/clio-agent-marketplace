---
name: segment-ct-volume
title: Segment a CT Volume
description: Use when a CT scan must be split into material, void and other phases, or its porosity, pores or defects measured - to know what a segmentation has to deliver for the later steps and to choose between the segmenters this conversation has.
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

## Small pores in a noisy scan: measure, look, then choose

A pore a few voxels across is only a little darker than the material around
it, and the material is noisy. Its voxels and the noise overlap, so a cut-off
taken from the histogram, or a "smallest pore" taken from habit, decides the
answer by itself: too strict and the sample comes out fully dense, too loose
and it is full of pores that are noise. Neither number may be picked by feel.

`scripts/pore_candidates.py` measures what the scan can support, on the
machine that holds it (on a site, as a package run; see `use-relay`):

```bash
uv run scripts/pore_candidates.py SCAN.nrrd --out DIR
```

- It finds the part, measures the noise of the material, and tries a ladder
  of cut-offs counted in noise widths, the same on any scan.
- At each cut-off it counts dark objects (the candidates) and bright objects,
  by size class. Noise makes bright objects as often as dark ones and a pore
  is only dark, so the bright count is how many of the candidates are
  expected to be noise. `estimated_real_share` is that, per size class.
- It keeps the smallest class (8 to 26 voxels) as a class with its own
  estimate. Eight voxels (2 x 2 x 2) is the smallest pore the field counts;
  nothing larger is dropped for its size. Small pores are where fatigue
  cracks start, so "too small to trust" is a number to report, not a filter.
- It writes one picture sheet per cut-off: candidates of every size class at
  pore scale, plain and outlined. **Look at the sheets before choosing a
  cut-off**, and show them to the person with the table. A whole slice of a
  large scan cannot show a pore of a few voxels; the sheet can. Round and
  dark against speckle is a pore; a shape that follows the speckle is not.
- `--write-labels K` writes the label volume at the cut-off chosen, for the
  tab, the statistics and the mesher.

How to read the result, and what to say:

- Give the porosity as what the chosen cut-off finds, with the cut-offs
  either side, and for each size class how much of it is estimated real. A
  class that is mostly noise at every cut-off is reported as not resolved by
  this scan, with its count as an upper bound, never as zero.
- The estimate assumes the noise is the same bright as dark. A metal with
  bright inclusions, or a scan with rings or streaks, breaks that: the sheets
  show it, and then the bright count is too high and the estimate is low.
- The choice of cut-off is the person's, with the sheets and the table in
  front of them. Open the labels in the tab at the cut-off you propose, so
  they can scroll to the candidates and correct them.
- A threshold of any kind reaches the larger pores first. Where the person's
  own reference holds many more small pores than any cut-off supports, say
  so: that reference probably came from a trained segmenter, and a threshold
  will not reproduce it.

## Which segmenter

Use the one the person names. Otherwise choose from what this conversation
has enabled:

- **A segmenter a person can see and correct** (a program that shows the
  slices and the segments and lets the person paint, erase and undo while you
  work on the same scene) is the choice for scientific work. A threshold is a
  proposal; the person's eye on the slices is what turns it into a result.
- **A plain script** that thresholds and labels connected regions is a quick
  first look: enough to see what the scan holds and to make a proposal, or to
  check a small volume. It cannot settle two things. It cannot show that a
  scan has no porosity: small pores in a noisy scan are only a little darker
  than the material, inside the range a script has to cut away to avoid
  counting noise, so "nothing found" is what both a dense part and a missed
  population look like. And when its own number moves several-fold with the
  threshold, the smoothing or the depth excluded at the surface, the script
  has measured its settings, not the part: two careful runs on the same scan
  then give answers an order of magnitude apart. In either case the script's
  result is the proposal you bring to the segmenter the person can see, with
  its spread, and not the answer to report.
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
