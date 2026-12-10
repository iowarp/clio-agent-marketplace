---
name: ct-first-look
title: Take a Quick First Look at a CT Volume
description: Use for a small-scale, rough first look at a small CT volume in Python - a histogram, a threshold, connected components and a slice view with the result over the scan. Not for a segmentation a person must see and correct; that goes to 3D Slicer.
keywords:
- level:L2
- ct
- small-scale
- first-look
---

A first look answers "what is in this scan, roughly": where the grey values
sit, what one threshold separates, how many separate dark regions there are,
and what a slice looks like with that result drawn over it. It is a
small-scale tool: one script, the whole volume in memory, one global
threshold. It suits a small volume, a crop, or a rough answer that will be
checked. When the person needs to see the segmentation in 3D, correct it by
hand, or sign off on it, that work goes to 3D Slicer; say so rather than
stretching this.

## The script

`SKILL_ROOT` is this skill's directory, as `load_skill` reports it.

```text
uv run --no-project "SKILL_ROOT/scripts/ct_prepass.py" GREY.nrrd --out DIR
    [--threshold T] [--void-is dark|bright] [--connectivity 6|18|26] [--min-voxels 1]
    [--bins 256] [--downsample F] [--max-plane-cells 40000000] [--max-store-mib 256]
```

`GREY.nrrd` is a grey volume as `read-ct-volume` writes it (its `convert`
command turns an image stack or an HDF5 dataset into one, cropped or
downsampled when the scan is larger than memory allows). The script loads all
of it, so read the size first.

It writes into `DIR` and prints the same summary as JSON:

- `histogram.csv`: `grey_from`, `grey_to`, `voxels`.
- `labels.nrrd`: a label volume with one segment, `void`, at the volume's own
  resolution. It is the same label volume the other CT skills read, so
  `pore-statistics` can measure it.
- `components.csv`: each connected void region, largest first, with voxels,
  volume and centre.
- `first-look.zarr.zip`: the scan and the labels in one store, for the slice
  view below.
- `summary.json`.

## The threshold

Without `--threshold` the script uses Otsu's method, which picks the grey
value that best splits the histogram into two groups. The summary says which
it used (`threshold.origin`) and always gives Otsu's value. Otsu is a
starting point: it assumes two populations of comparable size, and a scan
that is nearly all material, or has three phases, will put it somewhere
unhelpful. Look at the histogram, and say where the threshold came from when
you report anything that depends on it.

`void` is everything on the chosen side of the threshold, the air around the
part included. So `void.fraction_of_volume` is not porosity, and the largest
component is usually the surrounding air (`components_touching_the_edge`
counts the regions that reach the edge of the scan). `pore-statistics` is
what separates closed pores from the outside.

## The slice view

The store holds two variables, `intensity` and `labels`, on the dimensions
(`z`, `y`, `x`) with coordinates in millimetres. The slice view has limits on
what it will open: one file up to 256 MiB, one slice up to 40 million cells.
When the volume is over either, the script downsamples the store by a whole
factor and reports it (`view.downsample_factor`, `view.why_downsampled`,
`view.note`): each view voxel is then the mean of a block of scan voxels, and
is marked void when any voxel of the block is. Tell the person the factor;
`labels.nrrd` and the numbers are still at full resolution. `--downsample`
sets the factor yourself.

Register `first-look.zarr.zip` as an artifact and show it with a slider on
`z`. `view.slider` in the summary has the slider's `min`, `max`, `step` and a
starting value. A worked surface, with the artifact id and the numbers from
the summary filled in:

```json
[
  {"id": "root", "component": "Column", "children": ["slice", "z"]},
  {"id": "slice", "component": "clio.raster-viewport.v1", "title": "Scan with the thresholded void", "rasterUri": "artifact://artifact_first_look", "variable": "intensity", "colormap": "grayscale", "overlay": {"variable": "labels", "opacity": 0.4}, "selection": {"path": "/slice/z"}, "selectionField": "z", "height": 520},
  {"id": "z", "component": "clio.slider.v1", "label": "Slice height (z)", "value": {"path": "/slice/z"}, "min": 0.0, "max": 1.26, "step": 0.02, "unit": "mm"}
]
```

with the surface's data model started at the middle slice:

```json
{"slice": {"z": 0.64}}
```

The viewport draws the slice of `variable` nearest the selected `z`; the
`overlay` colors every cell whose `labels` value is not 0 over it, at the
given opacity. The slider and the viewport's `selection` are bound to the
same path, which holds one `z` in mm: the slider writes it and the viewport
reads it. Keep them on one path; a slider that writes inside a selection's
`values` list does not move the view. Without the `overlay` the same surface shows the scan alone,
which is worth offering next to it when the overlay hides what the person
wants to judge.

## What a first look is

One global threshold on grey values, no correction for beam hardening, ring
artefacts or partial-volume voxels, and no human edit. The count and sizes of
components move with the threshold; a difference of a few grey levels can
merge or split them. Report it as a first look, with the threshold and where
it came from, and with the downsample factor of anything shown. A result that
will carry a decision is segmented where the person can see and correct it.
