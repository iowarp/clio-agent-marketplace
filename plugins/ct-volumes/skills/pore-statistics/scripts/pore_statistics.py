# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy>=1.24",
#   "scipy>=1.10",
#   "scikit-image>=0.21",
#   "pynrrd>=1.0",
#   "pyarrow>=14",
# ]
# ///
"""Pore statistics from a label volume.

How the three classes are told apart:

* **void** is the segment named ``void`` (``--void-name``);
* **material** is the segment named ``material`` when the file has one, and
  otherwise every voxel that is not void;
* **the part** is the material with every cavity that the material closes off
  filled in. A void voxel inside the part belongs to a **closed pore**. A void
  voxel outside it (the air around the part, and any pore open to that air or
  to the edge of the scan) is **outside** and is counted separately, never as
  porosity. ``--close-surface N`` first closes the material by N voxels, which
  brings pores with a neck up to about 2N voxels wide into the part.

So a threshold that marks pores and the surrounding air with one segment gives
the same pores as a segmentation that marks only the pores.

Per pore the table holds: voxels, volume, equivalent diameter (the sphere of
the same volume), centre, extent, sphericity, distance from the pore to the
part's surface, and the distance to the nearest other pore's centre. The
summary adds the void fraction, the count, the size distribution, and a
nearest-neighbour clustering index.

With ``--grey`` and ``--threshold`` the summary also holds the same headline
numbers one threshold step either side, which is how sensitive the answer is
to the threshold.

    python pore_statistics.py LABELS.nrrd --out DIR
        [--grey GREY.nrrd --threshold T [--step S] [--void-is dark|bright]]
        [--void-name void] [--material-name material]
        [--connectivity 26] [--min-voxels 1] [--close-surface 0]

Writes ``DIR/pores.csv``, ``DIR/pores.parquet``, ``DIR/summary.json`` and
Vega-Lite chart specs under ``DIR/charts/`` that read the table as their
``source`` data.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

import numpy as np

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "read-ct-volume",
        "scripts",
    ),
)
import label_volume  # noqa: E402

COLUMNS = (
    "pore",
    "voxels",
    "volume_mm3",
    "equivalent_diameter_mm",
    "x_mm",
    "y_mm",
    "z_mm",
    "extent_x_mm",
    "extent_y_mm",
    "extent_z_mm",
    "surface_area_mm2",
    "sphericity",
    "distance_to_surface_mm",
    "nearest_neighbour_mm",
)

#: Mean nearest-neighbour distance of points placed at random in 3-D, times density^(1/3).
RANDOM_NN_3D = math.gamma(4.0 / 3.0) * (4.0 * math.pi / 3.0) ** (-1.0 / 3.0)


def _structure(connectivity: int):
    from scipy import ndimage  # noqa: PLC0415

    rank = {6: 1, 18: 2, 26: 3}.get(int(connectivity))
    if rank is None:
        raise ValueError("connectivity is 6, 18 or 26")
    return ndimage.generate_binary_structure(3, rank)


def split_classes(void: np.ndarray, material: np.ndarray | None = None, close_surface: int = 0):
    """Return ``(part, pores, outside_void)`` boolean arrays; see the module text."""

    from scipy import ndimage  # noqa: PLC0415

    void = np.asarray(void, dtype=bool)
    solid = ~void if material is None else np.asarray(material, dtype=bool)
    if close_surface > 0:
        solid = ndimage.binary_closing(
            np.pad(solid, close_surface), ndimage.generate_binary_structure(3, 1), close_surface
        )[(slice(close_surface, -close_surface),) * 3]
    part = ndimage.binary_fill_holes(solid)
    pores = void & part
    return part, pores, void & ~part


def _surface_area(mask: np.ndarray, spacing) -> float:
    from skimage import measure  # noqa: PLC0415

    padded = np.pad(mask, 1).astype(np.float32)
    verts, faces, _, _ = measure.marching_cubes(padded, 0.5, spacing=tuple(spacing))
    return float(measure.mesh_surface_area(verts, faces))


#: Largest neighbourhood, in voxels, searched for the part's surface around one pore.
DEPTH_SEARCH_VOXELS = 2**27


def _depth_to_surface(part, labels, label, box, spacing) -> tuple[float, bool]:
    """Smallest distance from a pore to the part's surface, and whether it is exact.

    The distance is taken in a neighbourhood of the pore that doubles until the
    surface found is nearer than the neighbourhood's margin (then no nearer
    surface can lie outside it) or the neighbourhood is the whole scan. Past
    ``DEPTH_SEARCH_VOXELS`` the margin reached is returned as a lower bound.
    """

    from scipy import ndimage  # noqa: PLC0415

    margin = 8
    smallest = float(np.min(spacing))
    while True:
        low = [max(0, box[a].start - margin) for a in range(3)]
        high = [min(part.shape[a], box[a].stop + margin) for a in range(3)]
        around = tuple(slice(low[a], high[a]) for a in range(3))
        whole = all(low[a] == 0 and high[a] == part.shape[a] for a in range(3))
        crop = part[around]
        if not crop.all():
            depth = ndimage.distance_transform_edt(crop, sampling=spacing)
            value = float(depth[labels[around] == label].min())
            if whole or value <= margin * smallest:
                return value, True
        if whole or crop.size * 8 > DEPTH_SEARCH_VOXELS:
            return margin * smallest, False
        margin *= 2


def measure_pores(
    void,
    spacing,
    origin=(0.0, 0.0, 0.0),
    material=None,
    *,
    connectivity: int = 26,
    min_voxels: int = 1,
    close_surface: int = 0,
    shape: bool = True,
):
    """Measure the closed pores of a void mask ``[x, y, z]``; returns ``(rows, summary)``.

    ``shape=False`` skips surface area, sphericity and the distance to the
    surface, for the quick repeats at neighbouring thresholds.
    """

    from scipy import ndimage  # noqa: PLC0415
    from scipy.spatial import cKDTree  # noqa: PLC0415

    spacing = np.asarray(spacing, dtype=float)
    origin = np.asarray(origin, dtype=float)
    voxel = float(spacing.prod())
    part, pores, outside = split_classes(void, material, close_surface)
    outside_voxels = int(outside.sum())
    del outside
    part_voxels = int(part.sum())
    pore_voxels = int(pores.sum())
    labels, count = ndimage.label(pores, _structure(connectivity), output=np.int32)
    # Every per-pore number is taken inside the pore's own box, so the memory
    # needed stays near the volume's own size however large the scan is.
    boxes = ndimage.find_objects(labels)
    sizes = np.zeros(count, dtype=np.int64)
    centres_all = np.zeros((count, 3), dtype=float)
    for index, box in enumerate(boxes):
        where = np.nonzero(labels[box] == index + 1)
        sizes[index] = len(where[0])
        centres_all[index] = [where[axis].mean() + box[axis].start for axis in range(3)]
    keep = np.flatnonzero(sizes >= max(1, int(min_voxels))) + 1
    rows: list[dict] = []
    lower_bounds = 0
    if len(keep):
        centres_mm = origin + centres_all[keep - 1] * spacing
        surface_in_scan = shape and not bool(part.all())
        if len(keep) > 1:
            distance, _ = cKDTree(centres_mm).query(centres_mm, k=2)
            nearest = distance[:, 1]
        else:
            nearest = np.full(len(keep), np.nan)
        for row, label in enumerate(keep):
            box = boxes[label - 1]
            voxels = int(sizes[label - 1])
            volume = voxels * voxel
            entry = {
                "pore": row + 1,
                "voxels": voxels,
                "volume_mm3": volume,
                "equivalent_diameter_mm": (6.0 * volume / math.pi) ** (1.0 / 3.0),
                "x_mm": float(centres_mm[row, 0]),
                "y_mm": float(centres_mm[row, 1]),
                "z_mm": float(centres_mm[row, 2]),
                "extent_x_mm": (box[0].stop - box[0].start) * float(spacing[0]),
                "extent_y_mm": (box[1].stop - box[1].start) * float(spacing[1]),
                "extent_z_mm": (box[2].stop - box[2].start) * float(spacing[2]),
                "surface_area_mm2": None,
                "sphericity": None,
                "distance_to_surface_mm": None,
                "nearest_neighbour_mm": None if math.isnan(nearest[row]) else float(nearest[row]),
            }
            if shape:
                area = _surface_area(labels[box] == label, spacing)
                entry["surface_area_mm2"] = area
                entry["sphericity"] = (
                    math.pi ** (1.0 / 3.0) * (6.0 * volume) ** (2.0 / 3.0) / area if area else None
                )
                if surface_in_scan:
                    depth, certain = _depth_to_surface(part, labels, label, box, spacing)
                    entry["distance_to_surface_mm"] = depth
                    lower_bounds += 0 if certain else 1
            rows.append(entry)
    diameters = np.asarray([r["equivalent_diameter_mm"] for r in rows], dtype=float)
    part_volume = part_voxels * voxel
    summary = {
        "void_fraction": pore_voxels / part_voxels if part_voxels else None,
        "void_volume_mm3": pore_voxels * voxel,
        "part_volume_mm3": part_volume,
        "material_volume_mm3": (part_voxels - pore_voxels) * voxel,
        "part_voxels": part_voxels,
        "closed_pore_voxels": pore_voxels,
        "outside_void_voxels": outside_voxels,
        "pore_count": len(rows),
        "pores_below_min_voxels": int(count - len(keep)),
        "equivalent_diameter_mm": _spread(diameters),
        "clustering": _clustering(rows, part_volume),
        "part_touches_scan_edge": bool(_touches_edge(part)),
    }
    if shape:
        summary["sphericity"] = _spread(
            np.asarray([r["sphericity"] for r in rows if r["sphericity"] is not None])
        )
        summary["distance_to_surface_mm"] = _spread(
            np.asarray(
                [
                    r["distance_to_surface_mm"]
                    for r in rows
                    if r["distance_to_surface_mm"] is not None
                ],
                dtype=float,
            )
        )
        summary["distance_to_surface_note"] = (
            None
            if not rows or (surface_in_scan and not lower_bounds)
            else "the part fills the scan, so its surface is not in it"
            if not surface_in_scan
            else "%d pores lie deeper than the largest neighbourhood searched; their distance "
            "is a lower bound" % lower_bounds
        )
    return rows, summary


def _touches_edge(mask: np.ndarray) -> bool:
    return any(
        bool(np.take(mask, index, axis=axis).any()) for axis in range(3) for index in (0, -1)
    )


def _spread(values: np.ndarray) -> dict | None:
    if len(values) == 0:
        return None
    p10, median, p90 = (float(v) for v in np.percentile(values, [10, 50, 90]))
    return {
        "min": float(values.min()),
        "p10": p10,
        "median": median,
        "mean": float(values.mean()),
        "p90": p90,
        "max": float(values.max()),
    }


def _clustering(rows: list[dict], part_volume: float) -> dict | None:
    """Nearest-neighbour index: observed mean spacing over the spacing of random points."""

    nearest = [r["nearest_neighbour_mm"] for r in rows if r["nearest_neighbour_mm"] is not None]
    if len(nearest) < 2 or part_volume <= 0:
        return None
    observed = float(np.mean(nearest))
    expected = RANDOM_NN_3D * (len(rows) / part_volume) ** (-1.0 / 3.0)
    return {
        "mean_nearest_neighbour_mm": observed,
        "expected_if_random_mm": expected,
        "index": observed / expected,
        "reading": "below 1 the pores sit closer together than random points would, above 1 "
        "they are more evenly spread; pores near the surface have fewer neighbours, which "
        "raises the index a little",
    }


def at_threshold(grey, threshold: float, void_is: str = "dark") -> np.ndarray:
    grey = np.asarray(grey)
    return grey < threshold if void_is == "dark" else grey > threshold


def threshold_sensitivity(grey, spacing, threshold, step=None, void_is="dark", **options) -> dict:
    """The headline numbers at ``threshold`` and one ``step`` either side."""

    grey = np.asarray(grey)
    void = at_threshold(grey, threshold, void_is)
    step_from = "given"
    if step is None:
        contrast = (
            abs(float(grey.mean(where=~void)) - float(grey.mean(where=void)))
            if void.any() and not void.all()
            else 0.0
        )
        step = 0.05 * contrast
        step_from = "5% of the grey-value contrast between the two classes at the threshold"
    del void
    rows = []
    for value in (threshold - step, threshold, threshold + step):
        _, summary = measure_pores(
            at_threshold(grey, value, void_is), spacing, shape=False, **options
        )
        diameters = summary["equivalent_diameter_mm"]
        rows.append(
            {
                "threshold": float(value),
                "void_fraction": summary["void_fraction"],
                "pore_count": summary["pore_count"],
                "median_equivalent_diameter_mm": diameters["median"] if diameters else None,
            }
        )
    centre = rows[1]["void_fraction"] or 0.0
    return {
        "threshold": float(threshold),
        "step": float(step),
        "step_from": step_from,
        "void_is": void_is,
        "at": rows,
        "void_fraction_change": {
            "lower": rows[0]["void_fraction"] - centre if centre else None,
            "upper": rows[2]["void_fraction"] - centre if centre else None,
        },
    }


# ------------------------------------------------------------------ outputs


def chart_specs() -> dict[str, dict]:
    """Vega-Lite specs over the pore table; the rows arrive as the ``source`` data."""

    source = {"name": "source"}
    return {
        "diameter-histogram": {
            "data": source,
            "mark": "bar",
            "encoding": {
                "x": {
                    "field": "equivalent_diameter_mm",
                    "type": "quantitative",
                    "bin": {"maxbins": 30},
                    "title": "Equivalent diameter (mm)",
                },
                "y": {"aggregate": "count", "type": "quantitative", "title": "Pores"},
            },
        },
        "diameter-vs-distance-to-surface": {
            "data": source,
            "mark": {"type": "point", "filled": True, "opacity": 0.6},
            "encoding": {
                "x": {
                    "field": "distance_to_surface_mm",
                    "type": "quantitative",
                    "title": "Distance to the part surface (mm)",
                },
                "y": {
                    "field": "equivalent_diameter_mm",
                    "type": "quantitative",
                    "title": "Equivalent diameter (mm)",
                },
                "tooltip": [
                    {"field": "pore", "type": "nominal"},
                    {"field": "voxels", "type": "quantitative"},
                    {"field": "sphericity", "type": "quantitative"},
                ],
            },
        },
        "sphericity-vs-diameter": {
            "data": source,
            "mark": {"type": "point", "filled": True, "opacity": 0.6},
            "encoding": {
                "x": {
                    "field": "equivalent_diameter_mm",
                    "type": "quantitative",
                    "title": "Equivalent diameter (mm)",
                },
                "y": {"field": "sphericity", "type": "quantitative", "title": "Sphericity"},
                "tooltip": [
                    {"field": "pore", "type": "nominal"},
                    {"field": "voxels", "type": "quantitative"},
                ],
            },
        },
    }


def write_outputs(out_dir: str, rows: list[dict], summary: dict) -> dict:
    os.makedirs(os.path.join(out_dir, "charts"), exist_ok=True)
    paths = {"table_csv": os.path.join(out_dir, "pores.csv")}
    with open(paths["table_csv"], "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    try:
        import pyarrow as pa  # noqa: PLC0415
        import pyarrow.parquet as pq  # noqa: PLC0415

        paths["table_parquet"] = os.path.join(out_dir, "pores.parquet")
        integer = {"pore", "voxels"}
        table = pa.table(
            {
                name: pa.array(
                    [row[name] for row in rows], pa.int64() if name in integer else pa.float64()
                )
                for name in COLUMNS
            }
        )
        pq.write_table(table, paths["table_parquet"])
    except ImportError:
        pass
    paths["charts"] = {}
    for name, spec in chart_specs().items():
        path = os.path.join(out_dir, "charts", name + ".vl.json")
        with open(path, "w") as handle:
            json.dump(spec, handle, indent=2)
        paths["charts"][name] = path
    paths["summary"] = os.path.join(out_dir, "summary.json")
    summary = dict(summary, outputs=paths)
    with open(paths["summary"], "w") as handle:
        json.dump(summary, handle, indent=2)
    return summary


def masks_of(volume, void_name: str = "void", material_name: str = "material"):
    """``(void, material or None, how)`` from a label volume's named segments."""

    void_value = volume.value_of(void_name)
    if void_value is None:
        raise ValueError(
            "no segment named %r; the file's segments are %s"
            % (void_name, json.dumps({str(k): v for k, v in volume.segments.items()}))
        )
    material_value = volume.value_of(material_name)
    void = volume.data == void_value
    if material_value is None:
        return void, None, "every voxel that is not %r" % void_name
    return void, volume.data == material_value, "the segment %r" % material_name


def run(
    labels_path: str,
    out_dir: str,
    *,
    grey_path: str | None = None,
    threshold: float | None = None,
    step: float | None = None,
    void_is: str = "dark",
    void_name: str = "void",
    material_name: str = "material",
    connectivity: int = 26,
    min_voxels: int = 1,
    close_surface: int = 0,
) -> dict:
    """Measure one label volume and write the table, charts and summary."""

    volume = label_volume.read_label_volume(labels_path)
    void, material, how = masks_of(volume, void_name, material_name)
    options = {
        "connectivity": connectivity,
        "min_voxels": min_voxels,
        "close_surface": close_surface,
    }
    rows, summary = measure_pores(void, volume.spacing, volume.origin, material, **options)
    summary = {
        "labels": os.path.abspath(labels_path),
        "size_voxels": list(volume.data.shape),
        "spacing_mm": list(volume.spacing),
        "segments": {str(k): v for k, v in volume.segments.items()},
        "material_is": how,
        "options": options,
        **summary,
    }
    if grey_path and threshold is not None:
        shape, spacing = volume.data.shape, volume.spacing
        del volume, void, material  # the grey volume takes their place in memory
        grey = label_volume.read_volume(grey_path)
        if grey.data.shape != shape:
            raise ValueError("the grey volume is %s and the labels are %s" % (grey.data.shape, shape))
        summary["threshold_sensitivity"] = threshold_sensitivity(
            grey.data, spacing, threshold, step, void_is, **options
        )
    return write_outputs(out_dir, rows, summary)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("labels", help="a label volume (NRRD)")
    parser.add_argument("--out", required=True, help="folder for the table, charts and summary")
    parser.add_argument("--grey", help="the grey volume the labels were made from (NRRD)")
    parser.add_argument("--threshold", type=float, help="the grey value that split void from material")
    parser.add_argument("--step", type=float, help="threshold step for the sensitivity rows")
    parser.add_argument("--void-is", choices=("dark", "bright"), default="dark")
    parser.add_argument("--void-name", default="void")
    parser.add_argument("--material-name", default="material")
    parser.add_argument("--connectivity", type=int, choices=(6, 18, 26), default=26)
    parser.add_argument("--min-voxels", type=int, default=1)
    parser.add_argument("--close-surface", type=int, default=0, metavar="VOXELS")
    args = parser.parse_args(argv)
    try:
        summary = run(
            args.labels,
            args.out,
            grey_path=args.grey,
            threshold=args.threshold,
            step=args.step,
            void_is=args.void_is,
            void_name=args.void_name,
            material_name=args.material_name,
            connectivity=args.connectivity,
            min_voxels=args.min_voxels,
            close_surface=args.close_surface,
        )
    except (ValueError, OSError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
