---
name: run-many-scans
title: Apply an Accepted Segmentation to Many Scans
description: Use when a segmentation a person accepted on one CT scan should be repeated on other scans - keep it as a recipe, apply it to each scan for its label volume and pore statistics, and list the scans whose numbers stand apart.
keywords:
- level:L2
- ct
- batch
---

A person corrects and accepts a segmentation on one scan. The other scans of
the series should get the same treatment without anyone repeating it by hand,
and the ones that come out different should be the ones a person opens.

## The recipe

A recipe is a JSON file holding the steps that produced the accepted
segmentation, with their values:

```json
{
  "format": "clio.ct-recipe.v1",
  "name": "what this recipe is",
  "accepted_on": "the scan the person accepted it on",
  "steps": [
    {"step": "read", "crop": null, "downsample": 1, "spacing_mm": null, "dataset": null},
    {"step": "threshold", "threshold": 0, "void_is": "dark", "segment": "void"},
    {"step": "pore_statistics", "connectivity": 26, "min_voxels": 1, "close_surface": 0}
  ]
}
```

The segmentation is one of two steps:

- `threshold` is the plain Python path: every voxel darker (or brighter) than
  `threshold`, in the scan's grey units, becomes the segment.
- `slicer_script` holds, in `code`, the Python source that segmented the open
  volume in the Slicer engine. It is the script that was run on the accepted
  scan, kept as text. On another scan it is run in the engine with no view
  attached, with the same names available (`app`, `editor`, `scene`, `np`,
  `open_volume`), and the label volume is exported afterwards.

Keep in the recipe only what was actually done to the accepted scan. A
correction the person painted by hand is not a step that repeats; say so in
`name`, and expect the other scans to differ where that correction mattered.

## Running it

`SKILL_ROOT` is this skill's directory:

```text
uv run --no-project "SKILL_ROOT/scripts/run_recipe.py" new --threshold T --accepted-on SCAN -o RECIPE.json
uv run --no-project "SKILL_ROOT/scripts/run_recipe.py" apply RECIPE.json SCAN [SCAN ...] --out DIR [--slicer-runner 'COMMAND {scan} {script} {labels}'] [--stand-apart 3.5]
```

`apply` gives each scan its own folder under `DIR` with `labels.nrrd` (the
label volume), the pore table, the summary and the charts of
`pore-statistics`, then writes `DIR/scans.csv` and `DIR/scans.json` with one
row per scan.

For a `slicer_script` recipe, `apply` writes the script to
`DIR/<scan>/segment.py` and names the label volume path it expects. Given
`--slicer-runner`, it runs that command for each scan (the command opens
`{scan}` in the engine, runs `{script}` and exports to `{labels}`). Without
one, a scan with no label volume yet is reported as waiting for the Slicer
engine, with the two paths; once the label volume is there, applying the
recipe again measures it.

## Scans that stand apart

`stand_apart` lists scans whose void fraction, pore count or median pore
diameter sits far from the other scans, by a robust score (distance from the
median in units of the median absolute deviation; above 3.5 by default, a
common convention that `--stand-apart` changes). It is a list of scans for a
person to open, not a verdict: a scan can stand apart because the part is
different, because the scan was taken differently (another voxel size or
contrast, which shifts what a fixed threshold means), or because the recipe
does not suit it. With only a few scans the score is indicative, and the
result says so.

## Scans on a site

When the scans are on a cluster or another site, the recipe runs there: the
script and the recipe are small, the scans are not, so the work goes to the
data. Submit `apply` as a batch job on that site, one job per scan or one for
the series, with paths as the site sees them, and bring back `scans.json`,
the summaries and the tables. The label volumes stay beside the scans until
someone needs one.
