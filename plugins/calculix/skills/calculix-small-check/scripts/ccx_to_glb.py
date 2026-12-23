# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24"]
# ///
"""Turn a CalculiX solve into the 3D view's file: von Mises stress per element.

    python ccx_to_glb.py DECK.inp RESULTS.dat -o OUT.glb --exporter PATH/TO/fea_glb.py
        [--surface] [--units mm]

``--exporter`` is the path of ``fea_glb.py``, the mesh-view exporter in the
``fe-mesh-view`` skill of the ``visuals`` plugin; it reads the deck's mesh
and load case and writes the file.

From the ``.dat`` file (what ``*EL PRINT`` and ``*NODE PRINT`` wrote, last
time point): stresses at the integration points, averaged per element and
reduced to von Mises; displacements when printed; and the total reaction
force when printed with ``TOTALS``. The default is a cells export, with
``S_MISES`` as a cell field beside ``X``, ``Y``, ``Z`` (element centres),
``U_MAG`` and ``SETUP`` as node fields, so the view can threshold on stress
or cut on a coordinate. ``--surface`` writes the outer surface only, with
``S_MISES`` averaged at the nodes from the elements around each.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys

import numpy as np


def load_exporter(path):
    if not os.path.isfile(path):
        raise SystemExit(
            "--exporter %s is not a file; it is scripts/fea_glb.py of the fe-mesh-view skill" % path
        )
    spec = importlib.util.spec_from_file_location("fea_glb", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["fea_glb"] = module
    spec.loader.exec_module(module)
    return module


def read_dat(path):
    """Last block of each printed quantity: ``{"stress": {...}, "displacement": {...}, ...}``.

    ``stress`` maps element id to a list of six-component rows (one per
    integration point); ``displacement`` maps node id to three components;
    ``total_force`` is three components per node set.
    """

    blocks: dict[str, dict] = {}
    totals: dict[str, list[float]] = {}
    kind, current, set_name, time = None, None, None, None
    with open(path) as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            lower = line.lower()
            if lower.startswith(("stresses (elem", "displacements (vx", "total force (fx")):
                kind = lower.split(" (")[0]
                words = line.split()
                set_name = words[words.index("set") + 1] if "set" in words else ""
                time = words[-1]
                if kind != "total force":
                    current = {}
                    blocks[kind] = {"rows": current, "set": set_name, "time": time}
                continue
            parts = line.split()
            try:
                numbers = [float(v) for v in parts]
            except ValueError:
                kind = None  # a heading this reader does not use
                continue
            if kind == "stresses" and len(numbers) >= 8:
                current.setdefault(int(numbers[0]), []).append(numbers[2:8])
            elif kind == "displacements" and len(numbers) >= 4:
                current[int(numbers[0])] = numbers[1:4]
            elif kind == "total force" and len(numbers) >= 3:
                totals[set_name] = numbers[:3]
    return blocks, totals


def von_mises(tensor):
    """Von Mises stress of rows ``(sxx, syy, szz, sxy, sxz, syz)``."""

    sxx, syy, szz, sxy, sxz, syz = np.asarray(tensor, dtype=float).T
    return np.sqrt(
        0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2)
        + 3.0 * (sxy**2 + sxz**2 + syz**2)
    )


def element_stress(deck, stress_rows):
    """Mean stress tensor per element, in the deck's element order (NaN where not printed)."""

    out = np.full((len(deck.element_ids), 6), np.nan)
    for row, element_id in enumerate(deck.element_ids):
        points = stress_rows.get(int(element_id))
        if points:
            out[row] = np.mean(points, axis=0)
    return out


def node_average(deck, cell_values):
    """Average a per-element value at each node over the elements that use it."""

    node_row = {int(n): i for i, n in enumerate(deck.node_ids)}
    total = np.zeros(len(deck.node_ids))
    count = np.zeros(len(deck.node_ids))
    for value, (_, conn) in zip(cell_values, deck.elements):
        if np.isnan(value):
            continue
        rows = [node_row[n] for n in conn]
        total[rows] += value
        count[rows] += 1
    return np.divide(total, count, out=np.zeros_like(total), where=count > 0)


def export(deck_path, dat_path, output, exporter_path, surface=False, units="mm"):
    fea_glb = load_exporter(exporter_path)
    deck = fea_glb.parse_deck(deck_path)
    node_ids = np.asarray(deck.node_ids, dtype=np.int64)
    coords = np.asarray(deck.coords, dtype=np.float64)
    blocks, totals = read_dat(dat_path)
    if "stresses" not in blocks:
        raise SystemExit(
            "%s has no element stresses; the deck needs `*EL PRINT, ELSET=...` with `S`" % dat_path
        )
    tensors = element_stress(deck, blocks["stresses"]["rows"])
    mises = von_mises(tensors)
    missing = int(np.isnan(mises).sum())
    fields = []
    if surface:
        mesh = fea_glb.exterior_mesh(node_ids, coords, deck.elements)
        fields.append(fea_glb.Field("S_MISES", node_average(deck, mises)))
    else:
        mesh = fea_glb.cell_mesh(node_ids, coords, deck.elements)
        fields.append(fea_glb.Field("S_MISES", np.nan_to_num(mises), "cell"))
        fields.extend(fea_glb.centre_fields(node_ids, coords, deck.elements))
    if "displacements" in blocks:
        rows = blocks["displacements"]["rows"]
        moved = np.array([rows.get(int(n), (0.0, 0.0, 0.0)) for n in node_ids])
        fields.append(fea_glb.Field("U_MAG", np.linalg.norm(moved, axis=1)))
    setup, summary = fea_glb.load_case(deck)
    if setup is not None:
        fields.append(fea_glb.Field("SETUP", setup))
    finite = mises[~np.isnan(mises)]
    results = {
        "solver": "CalculiX",
        "dat": os.path.abspath(dat_path),
        "time": blocks["stresses"]["time"],
        "stress": "von Mises of each element's mean integration-point stress"
        + (", averaged at nodes" if surface else ""),
        "elements_with_stress": int(len(finite)),
        "elements_without_stress": missing,
        "s_mises_element_max": float(finite.max()) if len(finite) else None,
        "s_mises_element_mean": float(finite.mean()) if len(finite) else None,
        "total_reaction_force": totals,
    }
    return fea_glb.write_glb(
        output,
        mesh,
        fields,
        stage="baseline",
        units=units,
        source={"kind": "calculix", "path": os.path.abspath(deck_path), "elements": len(deck.elements)},
        extra={"setup": summary, "results": results},
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("deck", help="the deck that was solved")
    parser.add_argument("dat", help="the .dat file the solve wrote")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument(
        "--exporter",
        required=True,
        help="path of fea_glb.py, the exporter in the visuals plugin's fe-mesh-view skill",
    )
    parser.add_argument("--surface", action="store_true", help="outer surface with nodal stress")
    parser.add_argument("--units", default="mm")
    args = parser.parse_args(argv)
    meta = export(args.deck, args.dat, args.output, args.exporter, args.surface, args.units)
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
