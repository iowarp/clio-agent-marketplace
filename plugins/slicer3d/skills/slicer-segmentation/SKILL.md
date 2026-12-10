---
name: slicer-segmentation
title: Script a Segmentation in 3D Slicer
description: Use when writing a script for the 3D Slicer engine behind the tab - which segmentation calls exist there (segments, threshold, islands, smoothing, logical effects, undo, reading a segment as an array), which desktop Slicer snippets do not apply, and how much memory a volume needs.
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

<!-- verify: add_empty_segment's keyword and return value; set_active_segment_id; get_segment_ids / get_segment_names -->

Threshold, the usual first step for a CT scan. The effect fills the active
segment with every voxel whose grey value lies in a range:

```python
from trame_slicer.segmentation import SegmentationEffectThreshold

segment_id = editor.add_empty_segment(segment_name="void")
editor.set_active_segment_id(segment_id)
effect = editor.set_active_effect_type(SegmentationEffectThreshold)
effect.set_threshold_min_max_values((low, high))
effect.apply()
```

<!-- verify: the threshold effect's import path, how it is made active, and the names of its range setter and apply call -->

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

<!-- verify: slicer.util.arrayFromVolume works in the engine; whether a script should get the volume node from the scene or from app -->

Sampling every fourth voxel along each axis keeps a histogram of a large
volume cheap and changes its shape very little.

Other effects that exist: **paint, erase, scissors, draw, islands** (keep the
largest, remove small ones, split), **smoothing**, **logical operators**
(copy, add, subtract, intersect between segments) and **intensity mask**. Each
is an effect class made active on `editor` and then applied, like the
threshold.

<!-- verify: class names and parameters of the islands, smoothing and logical effects -->

**Absent, against desktop Slicer:** grow from seeds, fill between slices,
margin (grow or shrink), hollow, level tracing, and mask volume. A method that
depends on one of them needs another route: a margin or a hollow is a
morphological operation on the array from `get_segment_labelmap` with NumPy
or SciPy, written back to the segment; growing from seeds has no short
equivalent, and saying so is better than approximating it silently.

<!-- verify: the call that writes a NumPy array back into a segment -->

Undo and redo: `editor.undo()` and `editor.redo()` step through the same
stack the person's buttons use. Inside a script,
`editor.active_segmentation.group_undo_commands(...)` groups changes into one
step; `run_slicer_script` already does that for the whole script, so it is
only needed for finer steps.

<!-- verify: editor.undo / editor.redo names; how group_undo_commands is used (context manager or call) -->

## Loading and saving

- `open_view` and `open_volume` clear the scene and then load. A volume
  loaded into a scene that was not cleared leaves the paint tool unattached,
  so the person cannot paint; loading through these two avoids it. One engine
  holds one scene and one segmentation; opening another volume replaces it.
- NRRD, including files written by `pynrrd`, and image stacks load. With a
  remote engine, paths are paths on that machine.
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
