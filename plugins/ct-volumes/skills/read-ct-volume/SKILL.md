---
name: read-ct-volume
title: Read a CT Volume Before Loading It
description: Use when a reconstructed CT scan arrives as a folder of slice images (TIFF, PNG), an NRRD file or an HDF5 dataset - to learn its size, voxel size, bit depth, axis order and memory need before loading, to crop or downsample it, or to turn a folder of segmented images into the label volume.
keywords:
- level:L2
- ct
- volume
- nrrd
---

A CT volume is large enough that loading it is a decision. A scan of a
thousand slices of a thousand by a thousand 16-bit voxels is two gigabytes
before any program has made a working copy, and segmentation programs make
several. This skill reads what a volume says about itself from its headers,
makes smaller copies when one is wanted, and writes the one file the rest of
the chain reads.

## The scripts

`SKILL_ROOT` is this skill's directory, as `load_skill` reports it. The
scripts carry their dependencies inline, so `uv` runs them from its shared
cache:

```text
uv run --no-project "SKILL_ROOT/scripts/ct_volume.py" info SOURCE [--dataset /PATH/IN/FILE]
uv run --no-project "SKILL_ROOT/scripts/ct_volume.py" convert SOURCE -o GREY.nrrd [--spacing SX SY SZ] [--crop X0:X1,Y0:Y1,Z0:Z1] [--downsample F] [--method mean|stride]
uv run --no-project "SKILL_ROOT/scripts/ct_volume.py" labels SOURCE -o LABELS.nrrd --names 1=void,2=material [--spacing SX SY SZ] [--crop ...] [--downsample F]
uv run --no-project "SKILL_ROOT/scripts/label_volume.py" info LABELS.nrrd
```

`SOURCE` is a folder of slices, an `.nrrd` file, or an HDF5 file. Every
command prints JSON; that output is the source for any number quoted about
the volume.

## What `info` tells you, and what it cannot

`info` opens headers only. For a slice folder it reads the first file's header
and counts the files; for NRRD the header; for HDF5 each 3-D dataset's shape,
type, chunking and attributes. It reports:

- **Size in voxels and in memory** (`in_memory`): the size of one copy of the
  array. A program that segments it needs a multiple of that; the skill for
  that program says which.
- **Bit depth and type.** An 8-bit stack exported from a 16-bit scan has lost
  grey levels; the person may have the original.
- **Axis order.** A slice image's columns are x and its rows y; file order is
  z, with numbers in names compared as numbers. An HDF5 dataset is taken as
  z, y, x unless `--h5-order xyz` says otherwise. NRRD files are x, y, z.
- **Voxel size**, with `voxel_size_known`. NRRD carries it. A TIFF may carry
  the in-plane pixel size in its resolution tags (reported as
  `pixel_size_mm`), and never the slice spacing. HDF5 may hold it in an
  attribute. For a slice folder `info` also reports the text files beside
  the slices (`sidecar`): the scanner's own record, with each `name = value`
  line as written. A `Pixel Size` there is the voxel size the instrument
  reconstructed at, which already includes its magnification; these files
  often give the number without a unit (`units_stated: false`), and for a
  micro-CT scanner it is micrometres. That is a reading to put to the person
  in one line with the number, not a reason to call the size unknown or to
  derive another from the source and detector distances. In a study it is
  a hypothesis of the study (the reading, and what would show it wrong: a
  feature of known size in the scan, the instrument's own project file),
  which the person's answer settles. A volume written
  with a guessed voxel size gives wrong diameters and volumes that look
  right, so `--spacing` takes the confirmed value in mm.

## Cropping and downsampling

A crop is given in source voxels (`X0:X1,Y0:Y1,Z0:Z1`; an empty side keeps
the edge). `--downsample F` keeps one voxel for every F along each axis: for
a grey volume the mean of each block (`--method mean`, the default) or every
F-th voxel (`stride`); for labels always every F-th voxel, since a mean of
label values means nothing. The output header records the source, the crop
and the factor (`crop`, `downsample`, `downsample_method`), and the spacing
and origin are updated, so a smaller copy still sits in the scan's own
millimetres.

What a factor costs: a pore narrower than F voxels can vanish, and the void
fraction of fine porosity drops. A result from a downsampled copy says so,
with the factor.

## The label volume

One file is the handoff between every step: an NRRD file of integer labels
indexed x, y, z, with the voxel spacing and origin in its header and a
`segments` field naming each label value, such as `{"1": "void"}`. Label 0
is background. Every segmenter writes it; the statistics and every mesher
read it. `scripts/label_volume.py` is the reader and writer the other scripts
of this plugin import; its module text is the full definition.

A segmentation that arrives in another form is converted with `labels`. A
folder of segmented images often looks black in a viewer because its values
are small label numbers, not grey levels; `labels` prints the distinct values
it found with their voxel counts, and `--names` says what each one is. What a
value means is in the segmenting program's export notes or the person knows
it; a value written without a name is listed in `unnamed_values`.

## What comes next

Reading a scan answers what it is and whether it fits. What is in it (its
porosity, its pores, a defect) is read from a segmentation, and a threshold
you choose and apply yourself is the weakest one: on a noisy scan the number
it gives moves by orders of magnitude with the cut, and nobody but you sees
where the cut fell. Load `segment-ct-volume` before writing any thresholding
of your own. It says what a segmentation has to deliver, and which segmenter
this conversation has; with 3D Slicer enabled that is `segment-with-a-person`,
where the scan and your proposal are in front of the person, on this machine
or on the site where the scan is.

When the scan is on a compute site, the facts above come from the site: the
folder listing, one slice's header and the text files beside the slices, read
there.
