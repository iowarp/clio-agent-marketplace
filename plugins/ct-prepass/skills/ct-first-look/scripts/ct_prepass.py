# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "numpy>=1.24",
#   "scipy>=1.10",
#   "pynrrd>=1.0",
#   "zarr>=3.0",
#   "xarray>=2024.10",
# ]
# ///
"""A quick first look at a grey CT volume, for small volumes or a rough answer.

Reads a grey NRRD volume (indexed ``[x, y, z]``, spacing in the header), and
writes into ``--out``:

* ``histogram.csv``: the grey-value histogram;
* ``labels.nrrd``: a label volume with one segment, ``void``, from a threshold
  (Otsu's, or the one given with ``--threshold``), at the volume's own
  resolution;
* ``components.csv``: the connected void components, largest first;
* ``first-look.zarr.zip``: the volume and the labels in one zipped Zarr store,
  variables ``intensity`` and ``labels`` on (z, y, x) with coordinates in mm,
  for a slice view. It is downsampled when the volume is over the view's
  limits, and the factor is in the printed summary;
* ``summary.json``: everything printed.

    ct_prepass.py GREY.nrrd --out DIR [--threshold T] [--void-is dark|bright]
        [--connectivity 6|18|26] [--min-voxels 1] [--bins 256] [--downsample F]
        [--max-plane-cells 40000000] [--max-store-mib 256]
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
import zipfile
from typing import Any

import numpy as np

PLANE_CELLS = 40_000_000  # the slice view's limit on one plane
STORE_MIB = 256  # the slice view's limit on one file
STORE_NAME = "first-look.zarr.zip"


def read_grey(path: str) -> tuple[np.ndarray, tuple[float, ...], tuple[float, ...]]:
    """The array ``[x, y, z]`` with its spacing and origin (mm)."""

    import nrrd  # noqa: PLC0415

    data, header = nrrd.read(path)
    if data.ndim != 3:
        raise ValueError("a volume has three axes (x, y, z); got %d" % data.ndim)
    directions = header.get("space directions")
    if directions is not None:
        spacing = tuple(float(np.linalg.norm(row)) for row in np.asarray(directions, dtype=float))
    elif header.get("spacings") is not None:
        spacing = tuple(float(v) for v in header["spacings"])
    else:
        spacing = (1.0, 1.0, 1.0)
    origin = header.get("space origin")
    origin = (0.0, 0.0, 0.0) if origin is None else tuple(float(v) for v in origin)
    return data, spacing, origin


def write_labels(path: str, labels: np.ndarray, spacing, origin, extra: dict[str, Any]) -> None:
    """A label volume: integer labels ``[x, y, z]``, geometry in mm, a ``segments`` field."""

    import nrrd  # noqa: PLC0415

    header: dict[str, Any] = {
        "space dimension": 3,
        "space directions": np.diag([float(v) for v in spacing]),
        "space origin": np.asarray([float(v) for v in origin]),
        "space units": ["mm", "mm", "mm"],
        "segments": json.dumps({"1": "void"}),
    }
    for key, value in extra.items():
        header[key] = value if isinstance(value, str) else json.dumps(value)
    nrrd.write(path, labels.astype(np.uint8, copy=False), header)


def histogram(data: np.ndarray, bins: int) -> tuple[np.ndarray, np.ndarray]:
    low, high = float(data.min()), float(data.max())
    if high <= low:
        high = low + 1.0
    counts, edges = np.histogram(data, bins=bins, range=(low, high))
    return counts, edges


def otsu(counts: np.ndarray, edges: np.ndarray) -> float:
    """Otsu's threshold: the grey value that best separates two classes."""

    centres = (edges[:-1] + edges[1:]) / 2.0
    weights = counts.astype(float)
    below = np.cumsum(weights)
    above = below[-1] - below
    sums = np.cumsum(weights * centres)
    with np.errstate(divide="ignore", invalid="ignore"):
        mean_below = sums / below
        mean_above = (sums[-1] - sums) / above
        between = below * above * (mean_below - mean_above) ** 2
    between[~np.isfinite(between)] = -1.0
    # Between two well-separated groups every value in the gap scores the same;
    # the middle of that stretch is the threshold least sensitive to noise.
    best = np.flatnonzero(between >= between.max() * (1.0 - 1e-9))
    return float((edges[best[0] + 1] + edges[best[-1] + 1]) / 2.0)


def components(void: np.ndarray, connectivity: int, min_voxels: int):
    """Connected void components: (label array, voxel counts, centres in voxels)."""

    from scipy import ndimage  # noqa: PLC0415

    rank = {6: 1, 18: 2, 26: 3}[connectivity]
    labelled, count = ndimage.label(void, structure=ndimage.generate_binary_structure(3, rank))
    if count == 0:
        return labelled, np.zeros(0, dtype=np.int64), np.zeros((0, 3))
    sizes = np.bincount(labelled.ravel())[1:]
    keep = np.flatnonzero(sizes >= min_voxels) + 1
    centres = np.asarray(ndimage.center_of_mass(void, labelled, keep)).reshape(-1, 3)
    return labelled, sizes[keep - 1], centres


def view_factor(shape, max_plane_cells: int, asked: int | None) -> int:
    """The smallest whole factor that brings one (y, x) plane under the limit."""

    if asked:
        return max(1, int(asked))
    factor = 1
    while (-(-shape[0] // factor)) * (-(-shape[1] // factor)) > max_plane_cells:
        factor += 1
    return factor


def _blocks(array: np.ndarray, factor: int, how: str) -> np.ndarray:
    if factor == 1:
        return array
    trimmed = tuple((n // factor) * factor for n in array.shape)
    if 0 in trimmed:
        raise ValueError("a downsample factor of %d is larger than the volume" % factor)
    array = array[: trimmed[0], : trimmed[1], : trimmed[2]]
    shaped = array.reshape(
        trimmed[0] // factor, factor, trimmed[1] // factor, factor, trimmed[2] // factor, factor
    )
    if how == "any":
        return shaped.max(axis=(1, 3, 5))
    return shaped.mean(axis=(1, 3, 5), dtype=np.float32)


def write_store(path: str, grey, void, spacing, origin, factor: int) -> dict[str, Any]:
    """Write intensity and labels on (z, y, x) into one zipped Zarr store."""

    import xarray as xr  # noqa: PLC0415

    small = _blocks(grey, factor, "mean")
    if factor == 1 and small.dtype.kind not in "f":
        small = small.astype(grey.dtype)
    labels = _blocks(void.astype(np.uint8), factor, "any")
    coords = {}
    for axis, name in enumerate("xyz"):
        first = origin[axis] + spacing[axis] * (factor - 1) / 2.0
        coords[name] = first + spacing[axis] * factor * np.arange(small.shape[axis])
    dims = ("z", "y", "x")
    plane = (1, small.shape[1], small.shape[0])
    dataset = xr.Dataset(
        {
            "intensity": (dims, np.ascontiguousarray(small.transpose(2, 1, 0))),
            "labels": (dims, np.ascontiguousarray(labels.transpose(2, 1, 0))),
        },
        coords={name: (name, coords[name], {"units": "mm"}) for name in dims},
        attrs={"downsample_factor": factor},
    )
    dataset["intensity"].attrs["long_name"] = "grey value"
    dataset["labels"].attrs["segments"] = json.dumps({"1": "void"})
    # Written as a folder first and zipped after: writing straight into a zip
    # leaves a second copy of every metadata entry that was updated.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(path))) as folder:
        tree = os.path.join(folder, "store.zarr")
        dataset.to_zarr(
            tree,
            consolidated=False,
            encoding={"intensity": {"chunks": plane}, "labels": {"chunks": plane}},
        )
        partial = path + ".partial"
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
            for root, _, names in sorted(os.walk(tree)):
                for name in sorted(names):
                    full = os.path.join(root, name)
                    archive.write(full, os.path.relpath(full, tree).replace(os.sep, "/"))
        os.replace(partial, path)
    z = coords["z"]
    return {
        "path": path,
        "bytes": os.path.getsize(path),
        "downsample_factor": factor,
        "shape_zyx": [int(small.shape[2]), int(small.shape[1]), int(small.shape[0])],
        "voxel_mm_xyz": [float(s * factor) for s in spacing],
        "variables": ["intensity", "labels"],
        "slider": {
            "field": "z",
            "min": float(z[0]),
            "max": float(z[-1]),
            "step": float(spacing[2] * factor),
            "start": float(z[len(z) // 2]),
            "unit": "mm",
        },
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    grey, spacing, origin = read_grey(args.volume)
    os.makedirs(args.out, exist_ok=True)
    counts, edges = histogram(grey, args.bins)
    with open(os.path.join(args.out, "histogram.csv"), "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["grey_from", "grey_to", "voxels"])
        writer.writerows(zip(edges[:-1].tolist(), edges[1:].tolist(), counts.tolist()))

    suggested = otsu(counts, edges)
    threshold = suggested if args.threshold is None else float(args.threshold)
    void = grey < threshold if args.void_is == "dark" else grey > threshold
    labels_path = os.path.join(args.out, "labels.nrrd")
    write_labels(
        labels_path,
        void,
        spacing,
        origin,
        {"threshold": repr(threshold), "void_is": args.void_is, "made_by": "ct-prepass"},
    )

    labelled, sizes, centres = components(void, args.connectivity, args.min_voxels)
    order = np.argsort(sizes)[::-1]
    voxel = float(spacing[0] * spacing[1] * spacing[2])
    with open(os.path.join(args.out, "components.csv"), "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["rank", "voxels", "volume_mm3", "centre_x_mm", "centre_y_mm", "centre_z_mm"])
        for rank, index in enumerate(order, start=1):
            centre = [origin[a] + spacing[a] * centres[index][a] for a in range(3)]
            writer.writerow([rank, int(sizes[index]), sizes[index] * voxel, *centre])
    edge = np.zeros(int(labelled.max()) + 1, dtype=bool)
    for axis in range(3):
        for face in (0, -1):
            edge[np.unique(np.take(labelled, face, axis=axis))] = True
    edge[0] = False
    touching = int(edge.sum())

    factor = view_factor(grey.shape, args.max_plane_cells, args.downsample)
    limit = int(args.max_store_mib * 1024 * 1024)
    store_path = os.path.join(args.out, STORE_NAME)
    why = []
    if factor > 1:
        why.append(
            "asked for" if args.downsample else "one slice is over %d cells" % args.max_plane_cells
        )
    while True:
        store = write_store(store_path, grey, void, spacing, origin, factor)
        if store["bytes"] <= limit or min(store["shape_zyx"]) <= 1:
            break
        factor += 1
        why.append("the file was over %d MiB" % args.max_store_mib)
    store["why_downsampled"] = why
    store["note"] = (
        "at the volume's own resolution"
        if factor == 1
        else "each view voxel is the mean of %d x %d x %d scan voxels, and is marked void "
        "when any of them is" % (factor, factor, factor)
    )

    summary = {
        "volume": {
            "path": args.volume,
            "shape_xyz": [int(n) for n in grey.shape],
            "voxel_mm_xyz": [float(s) for s in spacing],
            "dtype": str(grey.dtype),
            "grey_min": float(grey.min()),
            "grey_max": float(grey.max()),
        },
        "threshold": {
            "used": threshold,
            "origin": "Otsu's method on the histogram" if args.threshold is None else "given",
            "otsu": suggested,
            "void_is": args.void_is,
        },
        "void": {
            "voxels": int(void.sum()),
            "fraction_of_volume": float(void.mean()),
            "components": int(len(sizes)),
            "components_touching_the_edge": touching,
            "largest_voxels": int(sizes[order[0]]) if len(sizes) else 0,
            "connectivity": args.connectivity,
            "min_voxels": args.min_voxels,
            "note": "void is everything on one side of the threshold, the air around the "
            "part included; pore-statistics separates closed pores from it",
        },
        "files": {
            "histogram": os.path.join(args.out, "histogram.csv"),
            "labels": labels_path,
            "components": os.path.join(args.out, "components.csv"),
            "view": store_path,
        },
        "view": store,
    }
    with open(os.path.join(args.out, "summary.json"), "w") as handle:
        json.dump(summary, handle, indent=2)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("volume", help="grey volume, NRRD")
    parser.add_argument("--out", required=True, help="output folder")
    parser.add_argument("--threshold", type=float, help="grey value; default Otsu's")
    parser.add_argument("--void-is", choices=("dark", "bright"), default="dark")
    parser.add_argument("--connectivity", type=int, choices=(6, 18, 26), default=26)
    parser.add_argument("--min-voxels", type=int, default=1)
    parser.add_argument("--bins", type=int, default=256)
    parser.add_argument("--downsample", type=int, help="view factor; default the smallest that fits")
    parser.add_argument("--max-plane-cells", type=int, default=PLANE_CELLS)
    parser.add_argument("--max-store-mib", type=float, default=STORE_MIB)
    args = parser.parse_args(argv)
    try:
        summary = run(args)
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 2
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
