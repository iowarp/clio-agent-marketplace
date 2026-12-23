# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy>=1.24",
#   "scipy>=1.10",
#   "scikit-image>=0.21",
#   "pynrrd>=1.0",
#   "pyarrow>=14",
#   "tifffile>=2023.7",
#   "pillow>=10",
#   "h5py>=3.8",
# ]
# ///
"""Keep an accepted segmentation as a recipe and apply it to other scans.

A recipe is a JSON file (``"format": "clio.ct-recipe.v1"``) with the steps
that produced a segmentation a person accepted, in order:

``read``
    ``crop`` (``X0:X1,Y0:Y1,Z0:Z1`` or null), ``downsample`` (a whole number),
    ``spacing_mm`` (three numbers, or null to use the file's own), ``dataset``
    (for HDF5).
``threshold``
    The plain Python segmentation: ``threshold`` (a grey value), ``void_is``
    (``dark`` or ``bright``) and ``segment`` (the name written, ``void``).
``slicer_script``
    The same job done in the Slicer engine: ``code`` holds Python source text
    that segments the open volume. It is run with no view attached, with the
    names ``app``, ``editor``, ``scene``, ``np`` and ``open_volume``. The
    label volume is then exported to the path this script names.
``pore_statistics``
    ``connectivity``, ``min_voxels``, ``close_surface``, ``void_name``,
    ``material_name``, and optionally ``threshold``, ``step`` and ``void_is``
    for the sensitivity rows.

A recipe has one of ``threshold`` or ``slicer_script``.

    python run_recipe.py new --threshold T --accepted-on SCAN -o recipe.json
    python run_recipe.py apply recipe.json SCAN [SCAN ...] --out DIR
        [--slicer-runner 'COMMAND with {scan} {script} {labels}'] [--stand-apart 3.5]

``apply`` writes, for each scan, ``DIR/<scan>/labels.nrrd`` and the pore
statistics beside it, then ``DIR/scans.csv`` and ``DIR/scans.json`` with one
row per scan and the scans whose numbers stand apart from the rest.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shlex
import subprocess
import sys

import numpy as np

_SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_SKILLS, "read-ct-volume", "scripts"))
sys.path.insert(0, os.path.join(_SKILLS, "pore-statistics", "scripts"))
import ct_volume  # noqa: E402
import label_volume  # noqa: E402
import pore_statistics  # noqa: E402

FORMAT = "clio.ct-recipe.v1"
COMPARED = ("void_fraction", "pore_count", "median_equivalent_diameter_mm")


def new_recipe(threshold: float, accepted_on: str, void_is: str = "dark", name: str = "") -> dict:
    return {
        "format": FORMAT,
        "name": name or "threshold %g" % threshold,
        "accepted_on": accepted_on,
        "steps": [
            {"step": "read", "crop": None, "downsample": 1, "spacing_mm": None, "dataset": None},
            {"step": "threshold", "threshold": threshold, "void_is": void_is, "segment": "void"},
            {
                "step": "pore_statistics",
                "connectivity": 26,
                "min_voxels": 1,
                "close_surface": 0,
                "void_name": "void",
                "material_name": "material",
            },
        ],
    }


def load_recipe(path: str) -> dict:
    with open(path) as handle:
        recipe = json.load(handle)
    if recipe.get("format") != FORMAT:
        raise ValueError("%s is not a %s recipe" % (path, FORMAT))
    kinds = [step.get("step") for step in recipe.get("steps", [])]
    segmenters = [k for k in kinds if k in ("threshold", "slicer_script")]
    if len(segmenters) != 1:
        raise ValueError("a recipe has one threshold or slicer_script step; found %s" % segmenters)
    return recipe


def _step(recipe: dict, kind: str) -> dict:
    return next((s for s in recipe["steps"] if s.get("step") == kind), {})


def _scan_name(path: str, taken: set[str]) -> str:
    base = os.path.basename(os.path.normpath(path))
    for suffix in (".nrrd", ".nhdr", ".h5", ".hdf5", ".hdf", ".nxs"):
        if base.lower().endswith(suffix):
            base = base[: -len(suffix)]
    name, index = base, 2
    while name in taken:
        name, index = "%s-%d" % (base, index), index + 1
    taken.add(name)
    return name


def apply_to_scan(recipe: dict, scan: str, folder: str, runner: str | None) -> dict:
    """Run the recipe on one scan; returns its row for the table."""

    os.makedirs(folder, exist_ok=True)
    read = _step(recipe, "read")
    stats = dict(_step(recipe, "pore_statistics"))
    stats.pop("step", None)
    labels_path = os.path.join(folder, "labels.nrrd")
    row: dict = {"scan": scan, "folder": folder, "labels": labels_path}
    threshold = _step(recipe, "threshold")
    grey_path = None
    if threshold:
        source = ct_volume.open_source(scan, read.get("dataset"))
        crop = ct_volume.parse_crop(read.get("crop"), source.shape)
        factor = int(read.get("downsample") or 1)
        grey = ct_volume.read_block(source, crop, factor, "mean")
        spacing, origin, known = ct_volume._geometry(source, read.get("spacing_mm"), crop, factor)
        void = pore_statistics.at_threshold(
            grey, threshold["threshold"], threshold.get("void_is", "dark")
        )
        label_volume.write_label_volume(
            labels_path,
            void.astype(np.uint8),
            spacing,
            origin,
            {1: threshold.get("segment", "void")},
            {"recipe": recipe.get("name", ""), "threshold": str(threshold["threshold"])},
        )
        row["voxel_size_known"] = known
        stats.setdefault("threshold", threshold["threshold"])
        stats.setdefault("void_is", threshold.get("void_is", "dark"))
        if isinstance(source, ct_volume.NrrdSource) and factor == 1 and not read.get("crop"):
            grey_path = scan
        else:
            grey_path = os.path.join(folder, "grey.nrrd")
            label_volume.write_volume(grey_path, grey, spacing, origin)
        # The statistics read the label volume back; holding the scan too would
        # double the memory a large scan needs.
        del grey, void
    else:
        script = os.path.join(folder, "segment.py")
        with open(script, "w") as handle:
            handle.write(_step(recipe, "slicer_script")["code"])
        row["script"] = script
        if runner and not os.path.exists(labels_path):
            # The command goes to the system's shell: cmd.exe does not read POSIX quoting.
            quote = (lambda text: subprocess.list2cmdline([text])) if os.name == "nt" else shlex.quote
            command = runner.format(
                scan=quote(scan), script=quote(script), labels=quote(labels_path)
            )
            done = subprocess.run(command, shell=True, capture_output=True, text=True)  # noqa: S602
            if done.returncode != 0:
                row["status"] = "the Slicer runner failed"
                row["detail"] = (done.stderr or done.stdout)[-2000:]
                return row
        if not os.path.exists(labels_path):
            row["status"] = "waiting for the Slicer engine"
            row["detail"] = (
                "open the scan in the engine, run %s there, and export the label volume to %s; "
                "then apply the recipe again" % (script, labels_path)
            )
            return row
        if stats.get("threshold") is not None and scan.lower().endswith((".nrrd", ".nhdr")):
            grey_path = scan
    sensitivity = stats.get("threshold") is not None and grey_path is not None
    summary = pore_statistics.run(
        labels_path,
        folder,
        grey_path=grey_path if sensitivity else None,
        threshold=stats.get("threshold") if sensitivity else None,
        step=stats.get("step"),
        void_is=stats.get("void_is", "dark"),
        void_name=stats.get("void_name", "void"),
        material_name=stats.get("material_name", "material"),
        connectivity=int(stats.get("connectivity", 26)),
        min_voxels=int(stats.get("min_voxels", 1)),
        close_surface=int(stats.get("close_surface", 0)),
    )
    diameters = summary.get("equivalent_diameter_mm") or {}
    row.update(
        status="done",
        summary=summary["outputs"]["summary"],
        table=summary["outputs"]["table_csv"],
        void_fraction=summary["void_fraction"],
        pore_count=summary["pore_count"],
        median_equivalent_diameter_mm=diameters.get("median"),
        largest_equivalent_diameter_mm=diameters.get("max"),
        part_volume_mm3=summary["part_volume_mm3"],
    )
    return row


def stand_apart(rows: list[dict], limit: float = 3.5) -> list[dict]:
    """Scans whose numbers sit far from the others, by a robust score.

    The score is ``0.6745 * (value - median) / MAD`` over the finished scans.
    When the spread is zero (MAD of 0) any scan that differs at all is listed.
    """

    done = [row for row in rows if row.get("status") == "done"]
    listed: dict[str, dict] = {}
    for key in COMPARED:
        values = np.asarray(
            [np.nan if row.get(key) is None else float(row[key]) for row in done], dtype=float
        )
        if np.isfinite(values).sum() < 3:
            continue
        median = float(np.nanmedian(values))
        mad = float(np.nanmedian(np.abs(values - median)))
        for row, value in zip(done, values):
            if not np.isfinite(value):
                continue
            if mad > 0:
                score = 0.6745 * (value - median) / mad
                apart = abs(score) > limit
            else:
                score = 0.0 if value == median else float("inf") * np.sign(value - median)
                apart = value != median
            if apart:
                entry = listed.setdefault(row["scan"], {"scan": row["scan"], "why": []})
                entry["why"].append(
                    {
                        "quantity": key,
                        "value": value,
                        "median_of_scans": median,
                        "score": None if not np.isfinite(score) else round(float(score), 2),
                    }
                )
    return list(listed.values())


def apply(recipe_path: str, scans: list[str], out: str, runner=None, limit=3.5) -> dict:
    recipe = load_recipe(recipe_path)
    os.makedirs(out, exist_ok=True)
    taken: set[str] = set()
    rows = []
    for scan in scans:
        name = _scan_name(scan, taken)
        try:
            row = apply_to_scan(recipe, scan, os.path.join(out, name), runner)
        except (ValueError, OSError, KeyError) as error:
            row = {"scan": scan, "status": "could not be read", "detail": str(error)}
        rows.append(row)
    columns = ["scan", "status", *COMPARED, "largest_equivalent_diameter_mm", "part_volume_mm3", "labels"]
    table = os.path.join(out, "scans.csv")
    with open(table, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    finished = sum(row.get("status") == "done" for row in rows)
    result = {
        "recipe": os.path.abspath(recipe_path),
        "scans": rows,
        "finished": finished,
        "not_finished": [row["scan"] for row in rows if row.get("status") != "done"],
        "stand_apart": stand_apart(rows, limit),
        "stand_apart_score_above": limit,
        "stand_apart_note": (
            "a robust score needs several scans; with %d finished the list is indicative only"
            % finished
            if finished < 5
            else ""
        ),
        "table": table,
    }
    with open(os.path.join(out, "scans.json"), "w") as handle:
        json.dump(result, handle, indent=2)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="write a threshold recipe")
    new.add_argument("--threshold", type=float, required=True)
    new.add_argument("--void-is", choices=("dark", "bright"), default="dark")
    new.add_argument("--accepted-on", required=True, help="the scan the person accepted it on")
    new.add_argument("--name", default="")
    new.add_argument("-o", "--output", required=True)
    run = sub.add_parser("apply", help="apply a recipe to scans")
    run.add_argument("recipe")
    run.add_argument("scans", nargs="+")
    run.add_argument("--out", required=True)
    run.add_argument(
        "--slicer-runner",
        help="command that runs {script} on {scan} in the Slicer engine and writes {labels}",
    )
    run.add_argument("--stand-apart", type=float, default=3.5, metavar="SCORE")
    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            recipe = new_recipe(args.threshold, args.accepted_on, args.void_is, args.name)
            with open(args.output, "w") as handle:
                json.dump(recipe, handle, indent=2)
            print(json.dumps(recipe, indent=2))
            return 0
        result = apply(args.recipe, args.scans, args.out, args.slicer_runner, args.stand_apart)
    except (ValueError, OSError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
