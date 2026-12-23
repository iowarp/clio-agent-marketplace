# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24"]
# ///
"""Write a small linear static deck around a flat mesh: one face held, the opposite pulled.

    python pull_deck.py MESH.inp -o DECK.inp --young E --poisson NU
        [--axis x|y|z] [--strain 0.01] [--face-tolerance 0.005] [--material NAME]

The mesh is a flat ``.inp`` (``*NODE`` and ``*ELEMENT`` blocks). The deck
copies it and adds: node sets for the two faces at the ends of ``--axis``
(nodes within ``--face-tolerance`` of the part's length from each end), one
elastic material, a ``*STATIC`` step that fixes the low face in every
direction and moves the high face along the axis by ``--strain`` times the
part's length, and output requests for displacements, stresses and the
reaction on the held face. Units are whatever the mesh and ``--young`` use
together (mm with MPa gives N).

It prints what it chose as JSON, so the load case can be stated before it is run.
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np

AXES = {"x": 0, "y": 1, "z": 2}


def read_mesh(path):
    """``(node ids, coordinates, element ids, mesh lines)`` of a flat mesh's blocks."""

    node_ids, coords, element_ids, kept = [], [], [], []
    mode, continued = None, False
    with open(path) as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            if line.startswith("*"):
                keyword = line.split(",")[0].strip().upper()
                if keyword in ("*PART", "*INSTANCE"):
                    raise ValueError("%s has *Part/*Instance blocks; a flat mesh is needed" % path)
                mode = {"*NODE": "node", "*ELEMENT": "element"}.get(keyword)
                continued = False
                if mode:
                    kept.append(line)
                continue
            if mode == "node":
                values = [v for v in line.split(",") if v.strip()]
                node_ids.append(int(values[0]))
                coords.append([float(v) for v in values[1:4]])
                kept.append(line)
            elif mode == "element":
                if not continued:
                    element_ids.append(int(line.split(",")[0]))
                continued = line.endswith(",")
                kept.append(line)
    if not node_ids or not element_ids:
        raise ValueError("%s has no *NODE and *ELEMENT blocks" % path)
    return np.asarray(node_ids), np.asarray(coords, dtype=float), element_ids, kept


def _set_lines(ids, per_line=12):
    ids = [int(v) for v in ids]
    return [", ".join(str(v) for v in ids[i : i + per_line]) for i in range(0, len(ids), per_line)]


def write_deck(mesh_path, out_path, *, young, poisson, axis="x", strain=0.01, face_tolerance=0.005,
               material="MATERIAL-1"):
    node_ids, coords, element_ids, mesh_lines = read_mesh(mesh_path)
    column = coords[:, AXES[axis]]
    low, high = float(column.min()), float(column.max())
    length = high - low
    reach = face_tolerance * length
    held = node_ids[column <= low + reach]
    pulled = node_ids[column >= high - reach]
    move = strain * length
    dof = AXES[axis] + 1
    lines = ["*HEADING", "Pull along %s by %g of the length; one face held" % (axis, strain)]
    lines += mesh_lines
    lines += ["*NSET, NSET=NALL", *_set_lines(node_ids)]
    lines += ["*ELSET, ELSET=EALL", *_set_lines(element_ids)]
    lines += ["*NSET, NSET=NFIX", *_set_lines(held)]
    lines += ["*NSET, NSET=NLOAD", *_set_lines(pulled)]
    lines += ["*MATERIAL, NAME=%s" % material, "*ELASTIC", "%.9g, %.9g" % (young, poisson)]
    lines += ["*SOLID SECTION, ELSET=EALL, MATERIAL=%s" % material]
    lines += ["*STEP", "*STATIC", "*BOUNDARY", "NFIX, 1, 3"]
    lines += ["*BOUNDARY", "NLOAD, %d, %d, %.9g" % (dof, dof, move)]
    lines += ["*NODE PRINT, NSET=NALL", "U"]
    lines += ["*NODE PRINT, NSET=NFIX, TOTALS=ONLY", "RF"]
    lines += ["*EL PRINT, ELSET=EALL", "S"]
    lines += ["*NODE FILE", "U", "*EL FILE", "S", "*END STEP"]
    with open(out_path, "w") as handle:
        handle.write("\n".join(lines) + "\n")
    return {
        "deck": out_path,
        "nodes": int(len(node_ids)),
        "elements": len(element_ids),
        "axis": axis,
        "length": length,
        "held": {"set": "NFIX", "nodes": int(len(held)), "at": low, "directions": [1, 2, 3]},
        "pulled": {
            "set": "NLOAD",
            "nodes": int(len(pulled)),
            "at": high,
            "direction": dof,
            "displacement": move,
            "strain": strain,
        },
        "material": {"name": material, "young": young, "poisson": poisson},
        "analysis": "linear static",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("mesh", help="a flat .inp mesh")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--young", type=float, required=True, help="Young's modulus")
    parser.add_argument("--poisson", type=float, required=True, help="Poisson's ratio")
    parser.add_argument("--axis", choices=sorted(AXES), default="x")
    parser.add_argument("--strain", type=float, default=0.01, help="pull as a fraction of length")
    parser.add_argument(
        "--face-tolerance",
        type=float,
        default=0.005,
        help="nodes within this fraction of the length from an end belong to that face",
    )
    parser.add_argument("--material", default="MATERIAL-1")
    args = parser.parse_args(argv)
    try:
        report = write_deck(
            args.mesh,
            args.output,
            young=args.young,
            poisson=args.poisson,
            axis=args.axis,
            strain=args.strain,
            face_tolerance=args.face_tolerance,
            material=args.material,
        )
    except (ValueError, OSError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
