---
name: segment-with-a-person
title: Segment a Scan Together With the Person
description: Use when a CT scan is to be segmented, or its porosity, pores or defects measured, and a person can look at it - open the 3D Slicer tab, propose a threshold from the histogram, apply it as one script, let the person correct it, read back what changed, report the void fraction with its sensitivity, and on acceptance export the label volume and keep the recipe.
keywords:
- level:L2
- slicer
- segmentation
- ct
---

A segmentation is a judgment about where material ends, and every later
number inherits it. The person looking at the slices is the one who can make
that judgment; your part is to make a good first proposal, do the mechanical
work, and keep the numbers honest about how much they depend on it. Both of
you work on one scene: what a script changes appears in the tab, and what
the person paints is there for the next script to read.

## The loop

1. **Look at the file before opening it.** `read-ct-volume` gives the size in
   memory and the voxel size from the header. `slicer-segmentation` has the
   memory figure for segmenting; tell the person the need and what is free
   when the scan is large, with the alternatives if it does not fit.
2. **Open the view when the segmentation starts**, with `open_view`, so the
   person watches from the first step rather than being shown a finished
   result. If it returns the two memory numbers instead of loading, pass them
   on with the alternatives and let the person decide.
3. **Propose a threshold from the histogram.** A script reads the grey values
   and returns a histogram (`slicer-segmentation` shows how). Two separated
   peaks, material and void, put the proposal between them. For a volume
   measurement the usual choice is the value half-way between the two peaks'
   grey levels: a blurred edge passes through half-way where the real surface
   is. Otsu's method on the histogram counts finds the valley without knowing
   the peaks, but when pores are a small share of the voxels it lands nearer
   the void peak and under-counts them (`segment-ct-volume` says more). Say
   the value, in the scan's grey units, and why: where the peaks are and how
   deep the valley is. A single broad peak means the threshold is a weak
   criterion for this scan; say that too.
4. **Apply it as one script** with `run_slicer_script`: a segment named
   `void`, the threshold effect over the dark range, the voxel count as
   `result`. One script is one undo step, so the person can take the whole
   proposal back with a single undo.
5. **Ask the person to correct it.** Say what to look for: pores the
   threshold missed or merged, noise speckle counted as pores, the part's
   edge, artefacts (rings, streaks, a brighter rim). They paint and erase in
   the tab; nothing needs to be handed back and forth.
6. **Read back what changed.** The view reports the segments, their voxel
   counts and a revision that rises with every change, and your next turn
   carries them. When the revision has moved since your last script, the
   person edited: read the segment again in a script and say what differs
   (voxels added or removed) before computing anything from it. A question
   like "and now?" after an edit is answered from the scene as it is now, not
   from the numbers of the previous turn.
7. **Report the void fraction with its sensitivity.** `export_label_volume`
   to a working file, then `pore-statistics` with the grey volume and the
   threshold gives the void fraction at the chosen threshold and one step
   either side. Report all three. Once the person has painted corrections,
   the segmentation is no longer a pure threshold: the exported labels give
   the number that counts, and the sensitivity rows describe the threshold
   underneath it. These numbers, the threshold and what the person changed
   are the study's measurements and decisions: with the science log enabled
   they are entered there (`run-a-study`), so the person can trace the
   reported fraction to the segmentation that gave it.
8. **When the person accepts**, export the label volume to its place in the
   workspace, `save_scene` so the work can be reopened with its segment
   names, and keep the recipe (`run-many-scans`): the script that was run,
   with its values. Hand-painted corrections are not part of a recipe; note
   in it that the accepted result included them.

`capture` gives a PNG of a view for the record, for example the slice the
person and you discussed.

## What the numbers mean here

- A threshold's `void` segment covers the air around the part as well as the
  pores. That is expected. `pore-statistics` counts as porosity only the void
  the material closes off, so the void fraction is not the segment's voxel
  count over the volume's.
- The first number is a proposal's number. Until the person has looked, say
  so when you report it.
- A void fraction that moves a great deal across one threshold step is a
  finding about the scan (contrast, resolution against pore size), and worth
  more to the person than a single confident figure.

## When it does not fit, or the scan is elsewhere

A scan too large for this machine, or one that lives on a cluster, is
segmented where it is: Slicer as a service on a node there, reached with the
same tools (`slicer-segmentation`, "Where the engine runs": paths are
then paths on that machine, and the scan is not copied here). A cropped or
downsampled copy made with `read-ct-volume` is the local alternative. A
result from a downsampled copy carries its factor: pores below the new voxel
size are not in it.
