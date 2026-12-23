---
name: pores-to-meshes
title: From a CT Scan to a Mesh Around Each Pore
description: Use when a person wants finite-element meshes of the pores in a CT scan of a metal part, for a later stress simulation, and the scan is on a compute site - find the interior pores in one job, have the person say which are real, then mesh a small block around each one (the whole scan is too large to mesh at once). Also for "mesh the pores" or "make an FE model with the pores". For the porosity number alone, use pore-statistics.
keywords:
- level:L2
- ct
- porosity
- meshing
---

# From a CT scan to a mesh around each pore

This procedure was captured by CLIO from a session on a titanium micro-CT scan
and then checked against a segmentation of the same scan made by the group that
took it. What that check showed is written into the steps: the first settings
found only real pores but about one in a hundred of them, and loose settings
found most of the void volume with four in five objects being noise. The cut
between those is not a number to carry from one scan to the next.

Two models come out of it, and the person's question says which: the whole
part with every accepted pore in it (`mesh-from-segmentation` with
`--outside-step`, a batch job on the site), for a load on the part; and a
small block round one pore at voxel detail, for the stress field at that pore.

## Inputs (none are fixed; ask for what the person has not given)

- The compute site, and `--src`: the scan folder (TIFF slices) on that site.
- `--pixel_size`: micrometres. `read-ct-volume` says where a scanner writes it;
  put a number without a unit to the person before using it.
- `--part_thr`: grey level separating part from air, read from the histogram
  of a few slices (`read-ct-volume`). Never an earlier scan's value.
- `--frac`, `--min_voxels`, `--min_depth`: a pore is a region darker than
  `frac` times the local material grey level, at least `min_voxels` voxels, at
  least `min_depth` voxels inside the surface. The script's defaults (0.7, 27,
  10) are the strict end: what they keep is real, and most pores are missed.
  Choose them for this scan in step 3.
- `--frac_delta` (0.1): the band reported either side of `frac`.
- `--half` (40): largest half-width of a pore's block in voxels.
- `--nworkers`: threads; take it from the cores `size-a-run` gives the job.
- `--out`: the job's output folder on the site.

## Steps

1. The measurement is a study: open it before the first run (`run-a-study`),
   and enter each run's settings and counts as it returns, so the person can
   trace every number to the job that gave it.
2. Read the scan's size, bit depth and memory need as `read-ct-volume` says.
   Plan the job with `size-a-run` and run everything on the site as a package
   through relay, as `use-relay` says: `scripts/export_pore_blocks.py` becomes
   one with `packages(op="new")`. The script holds the scan and a filtered
   copy in memory, so give the job a node to itself.
3. Choose the cut-off from this scan's own noise before exporting blocks.
   `segment-ct-volume` ("Small pores in a noisy scan") gives, for a ladder of
   cut-offs, how many dark objects there are against bright ones of the same
   size, and a sheet of crops to look at. Where dark objects far outnumber
   bright ones the objects are pores; where the two counts meet they are
   noise. Pick `frac` and `min_voxels` from that and say what was traded: a
   strict cut misses small pores, a loose one admits noise.
4. Run the export. Look at `preprocess_check.png` (body outline green,
   candidates red, at three depths). If the outline misses the part or the
   surface band is flagged, change `part_thr` or `min_depth` and rerun. Do not
   accept a result, in either direction, without the picture.
5. Report the void fraction as a range from `pore_blocks.json` (kept pores and
   void voxels at `frac` plus and minus `frac_delta`), with the pixel size and
   the settings used. A pore's own size is understated by a strict `frac`: it
   keeps the darkest core, and the void the person would draw is larger.
6. The person decides which pores are real. With 3D Slicer enabled, open the
   scan with the kept pores as a segment (`segment-with-a-person`): they
   scroll to each one, erase what is noise and paint what was missed, and the
   corrected segment is what gets meshed. Without it, show
   `kept_pores_gallery.png` in a view and ask which pore numbers to drop. Do
   not mesh before they have answered.
7. Mesh what the person asked for as `mesh-from-segmentation` says: the whole
   part from the accepted label volume with a coarser outside, or the blocks,
   which carry its `segments` header. A scan's voxel count is not a reason to
   leave the whole part out; that skill says what was measured. Edge length near the voxel size; judge each mesh
   with the checks in `image-based-fe`.
8. Final view: the gallery and a table of equivalent diameter, elements,
   volume difference against the labels, cavity match and minimum scaled
   Jacobian. Name every pore whose cavities merged in the mesh. Capture the
   view and look at it.
9. State the limits: a pore a few voxels across is meshed as a blob, so a
   stress peak from it has an error nobody has measured; a finer-edge rerun on
   one pore measures it. No solve has run unless you ran one. Close the
   study's entries, and stop the Slicer engine if you started it.

`pipeline.md` lists the script's output files.
