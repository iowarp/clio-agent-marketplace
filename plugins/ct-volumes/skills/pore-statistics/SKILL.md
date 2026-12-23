---
name: pore-statistics
title: Measure Pores From a Label Volume
description: Use when a segmented CT scan should give numbers - void fraction, pore count, equivalent diameter, sphericity, distance to the part surface, nearest-neighbour clustering - with the same numbers one threshold step either side, as a table and charts.
keywords:
- level:L2
- ct
- porosity
---

`scripts/pore_statistics.py` reads a label volume (see `read-ct-volume`) and
writes a table with one row per pore, a summary, and chart specs.
`SKILL_ROOT` is this skill's directory:

```text
uv run --no-project "SKILL_ROOT/scripts/pore_statistics.py" LABELS.nrrd --out DIR [--grey GREY.nrrd --threshold T [--step S] [--void-is dark|bright]] [--void-name void] [--material-name material] [--connectivity 26] [--min-voxels 1] [--close-surface 0]
```

It prints the summary as JSON and writes `DIR/pores.csv`,
`DIR/pores.parquet`, `DIR/summary.json` and `DIR/charts/`. Those files are
the source for every number you report.

## Void, material, and outside the part

The script tells three things apart, and the summary says how it did
(`material_is`):

- **Void** is the segment named `void`.
- **Material** is the segment named `material` when the file has one, and
  otherwise every voxel that is not void.
- **The part** is the material with every cavity it closes off filled in. A
  void voxel inside the part belongs to a closed pore. A void voxel outside
  it is the air around the part, or a pore open to that air or to the edge of
  the scan; it is counted in `outside_void_voxels` and never as porosity.

So the void fraction is closed-pore volume over the part's volume, and a
threshold segment that also covers the surrounding air gives the same answer
as one that marks only the pores.

Surface-breaking pores are therefore left out by default. `--close-surface N`
closes the material by N voxels first, which brings pores with a neck up to
about 2N voxels wide into the part; it also smooths real surface roughness
into the part, so the choice of N is something to state. When
`part_touches_scan_edge` is true the scan is a crop from inside a larger
part: pores cut by the edge count as outside, and distances to the surface
are distances to the surface this volume shows.

## The numbers

What this script reports is a measurement the person will rely on. With the
science log enabled it belongs to a study (`run-a-study`): the label volume
it was taken from, the threshold and the summary are entered there, not only
written in the answer.

Per pore: `voxels`, `volume_mm3`, `equivalent_diameter_mm` (the sphere of the
same volume), the centre and extent in mm, `surface_area_mm2` and
`sphericity` (1 for a sphere, lower for flat or branching voids),
`distance_to_surface_mm` (from the pore's nearest voxel to the part's
surface) and `nearest_neighbour_mm` (centre to centre).

In the summary: `void_fraction`, `pore_count`, the spread of each quantity
(min, 10th percentile, median, mean, 90th percentile, max), and `clustering`:
the mean nearest-neighbour distance over the value random points of the same
density would give. Below 1 the pores sit closer together than random.

How far to trust them:

- A pore of a few voxels has a diameter and a sphericity set mostly by the
  voxel grid. The `voxels` column is there so small pores can be reported
  apart from resolved ones; `--min-voxels` leaves them out of the table (the
  summary still says how many).
- Pores joined at the chosen `--connectivity` are one pore. Two touching
  pores read as one large, less spherical one.
- The surface area comes from a triangulated surface of the voxel mask, so
  sphericity runs a few percent off even for a true sphere.

## The threshold's effect

With `--grey` and `--threshold` (the grey volume and the value that split
void from material) the summary gains `threshold_sensitivity`: void fraction,
pore count and median diameter at the threshold and one step below and above.
The step is `--step` in grey units; when it is not given the script uses 5%
of the contrast between the two classes and says so. Report the void fraction
with this spread: a number that moves by a third across one step is a
different finding from one that does not move.

## Table and charts

Register `pores.parquet` (or the CSV) as an artifact and show it with the
catalog's table and chart components, which query the registered table.
`DIR/charts/` holds three Vega-Lite specs that read the table as their
`source` data (a diameter histogram, diameter against distance to the
surface, sphericity against diameter); each goes in the `spec` of a
`clio.chart.v1` whose `dataUri` is the registered table. Charts and the table
on one surface share their selection, so a pore picked in a chart is
highlighted in the table. `present-interactive-analysis` covers composing
the view.
