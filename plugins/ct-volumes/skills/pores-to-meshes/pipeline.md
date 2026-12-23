# Pipeline notes

Related skills: `run-a-study`, `read-ct-volume`, `size-a-run`, `use-relay`, `segment-ct-volume`, `segment-with-a-person`, `mesh-from-segmentation`, `image-based-fe`, `pore-statistics`. Mesh acceptance thresholds live in `mesh-from-segmentation` and `image-based-fe`; use those, not numbers copied here.

## Script outputs (in `--out` on the site)

- `pore_blocks.json`: per pore: name, label, voxels, eqdiam_um, min_depth_vox, centre_zyx, block_lo_zyx, block_shape_zyx, outside_body_frac, pores_in_block, mean_raw_grey; plus parameters used, sensitivity counts and runtime.
- `poreNN_L<label>.nrrd`: uint8 block, 0 outside body, 1 material, 2 void, `segments` header, spacing in mm.
- `kept_pores_gallery.png`: three orthogonal crops per pore, outline in red, first 20 pores.
- `preprocess_check.png`: slices with body outline and candidate voids.

## Checks before meshing

- Void voxels of the pore itself equal `voxels` in the table (other pores in the same block are also labelled 2; see `pores_in_block`).
- Pores shallower than the `--min_depth` used are rim artefacts and are already excluded; a pore only just past that depth deserves a second look in the gallery.
