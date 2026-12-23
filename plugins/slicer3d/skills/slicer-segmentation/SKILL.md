---
name: slicer-segmentation
title: Script a Segmentation in 3D Slicer
description: Use when writing a script for the 3D Slicer engine behind the tab - which segmentation calls exist there (segments, threshold, islands, smoothing, logical effects, undo, reading a segment as an array), which desktop Slicer snippets do not apply, how much memory a volume needs, and where the engine runs when the scan is on a cluster or too large for this machine.
keywords:
- level:L2
- slicer
- segmentation
---

The 3D Slicer connector runs Slicer's core as one engine with one scene, and
shows it in a tab: three slice views and a 3D view the person scrolls, paints
and erases in. The engine is Slicer's libraries driven through a web
application, not the desktop program. Most of what is written about scripting
Slicer assumes the desktop program, so this skill says what exists here.

## Where the engine runs: decide this first

The engine runs where the scan is. A scan that is a file on this machine, and
fits its memory, is opened here. A scan on a cluster, or one too large for
this machine, is opened by an engine that runs there as a service, and these
same tools work on it. **The scan is not copied here**, whatever its size: the
page in the tab is drawn on that machine, and only pictures and clicks cross
the link. Where the scan is decides this, so start the engine there without
asking: it is not a question for the person. A local copy of a scan on a site
is made only when the person asks for one.

For a scan on a site:

1. **Start the engine** with relay's `serve`: the `slicer3d` service package
   of the site's packages (install it first if the site does not have it),
   one port named `engine` (`http`, health path `/clio/health`; its
   protection is a bearer token the package makes on the node). Choose the
   node by the volume's memory need, not by ranks: the engine is one process.
   The result gives the port's address on this machine and the execution's
   folder on the site. Two package parameters matter on some sites, and the
   package's description explains both: `renderer_dir`, for nodes that have
   no EGL library, and `install_python`, where the site's own Python cannot
   make an environment. A start that fails says which one it needs.
2. **Bring its endpoint record here, into your scratch folder.** The service
   writes `slicer3d-endpoint.json` in its state folder: under the execution's
   folder, `shared/<step>/slicer3d/` (list it when unsure), or the
   `state_dir` you gave the package. Use relay's `files` with `download` and
   a `local_path` in this conversation's scratch folder. **Never the
   workspace:** a file that lands in the workspace is kept as an output of
   the conversation, and this record holds the engine's secret. It is never
   read, printed, edited or shown, by you or to the person.
3. **Name it.** Call `open_view` with the scan's path on the site and `engine`
   set to the downloaded file's path. The server takes the record into its own
   folder and removes the file. Keep giving the same `engine` path on every
   `open_view` and `export_label_volume`; it tells CLIO those paths are the
   site's. The other tools need nothing: they work on that engine until
   another record is named.
4. **If the engine does not answer** (`endpoint_not_answering`), the port's
   address on this machine may have changed since the service started: a
   forward that was started again can listen on another port. Read the
   service's current address from relay (`serve` with the operation, or
   `describe`) and pass it as `engine_address` with the same `engine`. The
   record is not edited.
5. **Stop it** with `serve`'s `stop` when the work is done. The engine saves
   its scene on the site first, and the result names the file. A service that
   was started again has a new record: download it to the same path.

Every `open_view` result says where the engine runs. While the engine runs a
long script or saves a scene it answers nothing else, and the person's tab
shows a timeout or keeps loading until it is done: say so before a long step,
and keep steps short while the person is looking.

## The tools

| Tool | What it does |
| --- | --- |
| `open_view` | Starts the engine if needed, loads the volume at `path`, opens the tab. Returns dimensions and spacing. |
| `run_slicer_script` | Runs Python `code` in the engine, on the scene the person sees. |
| `export_label_volume` | Writes the segments to `path` as the label volume `ct-volumes` defines, with axes in x, y, z order. |
| `save_scene` | Saves the scene (volume, segments and their names) and returns its path. |
| `capture` | A PNG of one of the four views as it is now. |

Building or changing a segmentation is a script. Opening, saving, exporting
and capturing are tools.

## Memory, before opening

Segmenting a volume peaks at about 3.5 times its size in memory. Before opening a large scan, compare that figure with the machine's free memory and tell the person both numbers. If it does not fit, recommend running Slicer on a remote node through the `slicer3d` package, and offer a cropped or downsampled copy as the local alternative.

The figure comes from the threshold effect, measured at 3.4 times the
volume's size. `read-ct-volume` gives the size in memory from the file's
header and makes the cropped or downsampled copy. `open_view` makes the same
comparison itself: when the volume's expected peak exceeds free memory it
loads nothing and returns both numbers with the alternatives, and loads when
called again with `confirm_memory` set to true. That is the person's call to
make, with the numbers in front of them; an engine that runs out of memory is
stopped by the system and takes unsaved work with it.

## What a script sees

`run_slicer_script` runs the code with these names already defined:

| Name | What it is |
| --- | --- |
| `app` | the segmentation application the tab shows |
| `editor` | the segmentation editor: segments, effects, undo |
| `scene` | the MRML scene |
| `np` | NumPy |
| `open_volume` | loads a volume file into the scene, replacing what was there |

A script returns a value by assigning `result`; keep it small and plain
(numbers, strings, lists, dicts), since it comes back as the tool's result.

What the tool does around the script:

- It runs inside the application's state context, so every change appears in
  the open tab. Code that changes the scene needs no state handling of its
  own.
- The whole script is one undo step. The person presses undo once and the
  script's change is gone, however many effects it applied.
- A script that raises is undone, and the tool returns `script_error` with
  the last frames of the traceback. The scene is as it was before.
- It also runs with no tab open, which is how a kept recipe is applied to
  other scans.

## Calls that exist

The desktop module `slicer` is only partly here: **`slicer.util` is present;
`slicer.app` and `slicer.mrmlScene` are not.** Use `scene` where a desktop
snippet says `slicer.mrmlScene`, and `editor` where it reaches for the
Segment Editor widget (`slicer.modules.segmenteditor...`, `slicer.qMRML...`,
anything Qt): there are no widgets and no Qt in the engine.

Segments, through `editor`:

```python
segment_id = editor.add_empty_segment(segment_name="void")
editor.set_active_segment_id(segment_id)
ids = editor.get_segment_ids()
names = editor.get_segment_names()
```

`add_empty_segment` takes the name as a keyword and returns the new segment's
id, and the new segment becomes the active one. `editor.remove_segment(id)`
removes one, and `editor.get_segment_properties(id).name` reads a name.

Threshold, the usual first step for a CT scan. The effect fills the active
segment with every voxel whose grey value lies in a range:

```python
from trame_slicer.segmentation import SegmentationEffectThreshold

segment_id = editor.add_empty_segment(segment_name="void")
editor.set_active_segment_id(segment_id)
effect = editor.set_active_effect_type(SegmentationEffectThreshold)
effect.set_threshold_min_max_values((low, high))
effect.apply()
editor.deactivate_effect()
```

Deactivate an effect when the script is done with it, so the person's tab is
left on their own tool.

Reading a segment as an array, for counting voxels or any NumPy work:

```python
mask = editor.get_segment_labelmap(segment_id, as_numpy_array=True)
result = {"voxels": int(np.count_nonzero(mask)), "shape_kji": list(mask.shape)}
```

**The array is in k, j, i order**: its first axis is the slice axis (z) and
its last is x. `mask.transpose(2, 1, 0)` is x, y, z. The same call without
`as_numpy_array` returns an oriented image that also carries the spacing. A
segment made by the threshold effect equals a NumPy threshold of the volume,
voxel for voxel, once the axes are reversed, so a count from either is the
same count.

The volume's own grey values, for a histogram:

```python
import slicer.util

volume_node = scene.GetFirstNodeByClass("vtkMRMLScalarVolumeNode")
grey = slicer.util.arrayFromVolume(volume_node)  # k, j, i
counts, edges = np.histogram(grey[::4, ::4, ::4], bins=256)
result = {"counts": counts.tolist(), "edges": edges.tolist()}
```

`editor.active_volume_node` is the same node once a segment exists. NumPy is
the only array library in the engine: SciPy and scikit-image are not installed
there, so heavier array work belongs in a `ct-volumes` script on the exported
label volume.

Sampling every fourth voxel along each axis keeps a histogram of a large
volume cheap and changes its shape very little.

Other effects that exist: **paint, erase, scissors, draw, islands,
smoothing, logical operators** and **intensity mask**. Each is an effect class
in `trame_slicer.segmentation`, made active on `editor` with
`set_active_effect_type` and then called; it works on the active segment.

```python
from trame_slicer.segmentation import (
    SegmentationEffectIslands,
    SegmentationEffectLogicalOperators,
)

editor.set_active_segment_id(segment_id)
islands = editor.set_active_effect_type(SegmentationEffectIslands)
islands.remove_small_islands(200)      # drop islands under 200 voxels
# also: keep_largest_island(), keep_n_largest_islands(n), split_islands_to_segments()

logic = editor.set_active_effect_type(SegmentationEffectLogicalOperators)
logic.copy(other_segment_id)           # also: add, subtract, intersect, invert(), clear(), fill()
editor.deactivate_effect()
```

The smoothing effect (`SegmentationEffectSmoothing`, with `apply_closing`,
`apply_opening`, `apply_median_smoothing` and `apply_gaussian_smoothing`, each
taking a kernel size in millimetres and a segment id) can empty a segment of
small pores when the kernel is near the pore size. Count the voxels before and
after, and say what changed.

Writing an array back into a segment, for anything the effects do not cover:

```python
mask = editor.get_segment_labelmap(segment_id, as_numpy_array=True).copy()
mask[:10] = 0                           # k, j, i, like the array read
editor.active_segment_modifier.set_segment_labelmap(segment_id, mask)
```

The array has the volume's shape in k, j, i order, nonzero where the segment
is. It replaces the segment and is part of the script's undo step.
`slicer.util.updateSegmentBinaryLabelmapFromArray` does not work here.

**Absent, against desktop Slicer:** grow from seeds, fill between slices,
margin (grow or shrink), hollow, level tracing, and mask volume. A method that
depends on one of them needs another route: a margin or a hollow is an
operation on the array, written back as above; growing from seeds has no short
equivalent, and saying so is better than approximating it silently.

Undo belongs to the person: the undo and redo buttons in the tab step through
whole scripts and single strokes. A script cannot undo an earlier step (the
stack is held as one group while the script runs); to take back the script's
own work, raise, and the tool undoes it.

## Loading and saving

- `open_view` and `open_volume` clear the scene and then load. A volume
  loaded into a scene that was not cleared leaves the paint tool unattached,
  so the person cannot paint; loading through these two avoids it. One engine
  holds one scene and one segmentation; opening another volume replaces it.
- A volume is one file: NRRD (including files written by `pynrrd`), NIfTI,
  MetaImage, or a DICOM series. A folder of slice images (TIFF, PNG) does not
  load: this engine has no reader for them, and `open_view` answers
  `slice_images_not_read`. `read-ct-volume` turns the folder into one NRRD
  with its voxel spacing, on the machine that holds it; open that.
- With an engine on another machine, paths are paths on that machine.
- `save_scene` writes a scene file that keeps the segments with their names,
  including empty ones. A segmentation written to its own file keeps the
  voxels and loses segment names and empty segments, so it is not the way to
  keep work between sessions.
- `export_label_volume` is the handoff to everything after Slicer: one NRRD
  of labels in x, y, z order with spacing, origin and segment names. Name the
  pore segment `void` before exporting; the statistics and the meshers look
  it up by that name.

## When the engine is gone

If the engine stops (most often memory), the next tool call returns
`engine_gone` with its exit code, and the call after that starts a fresh
engine. The scene saved last is what can be reopened. Tell the person what
happened and what was saved before reopening.
