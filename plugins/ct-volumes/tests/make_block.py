"""Generate a CT test block: a solid part with seeded spherical pores and a known mask.

Not shipped as a skill; tests and qualification runs use it.

    python make_block.py --size 64 --seed 1 --spacing 0.02 --out DIR

Writes into ``DIR``:

``grey.nrrd``
    The grey volume, ``uint16``, indexed ``[x, y, z]``: material bright, pores
    and the air around the part dark, with Gaussian noise far smaller than the
    contrast, so the threshold in ``truth.json`` reproduces the mask exactly.
``truth.nrrd``
    The label volume: ``1`` = ``void`` (the pores only), ``2`` = ``material``,
    ``0`` = the air outside the part.
``truth.json``
    Pore centres and diameters in mm, the voxel counts, the void fraction and
    the threshold.

The part fills the volume except for a thin air margin on every side. Pores do
not touch each other, the part's surface or the margin, so every pore is
closed. The same size and seed give the same files.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

_SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "read-ct-volume" / "scripts"
sys.path.insert(0, str(_SCRIPTS))
import label_volume  # noqa: E402

MATERIAL_GREY = 40000
VOID_GREY = 8000
NOISE_SIGMA = 1500
THRESHOLD = (MATERIAL_GREY + VOID_GREY) // 2


def default_pores(size: int) -> int:
    return max(1, round(12 * (size / 64) ** 2.5))


def make_block(size: int, seed: int, spacing: float, pores: int | None = None, margin=None):
    """Return ``(grey, labels, truth)`` for a cube of ``size`` voxels."""

    rng = np.random.default_rng(seed)
    margin = max(2, size // 16) if margin is None else int(margin)
    wanted = default_pores(size) if pores is None else int(pores)
    labels = np.zeros((size, size, size), dtype=np.uint8)
    labels[margin : size - margin, margin : size - margin, margin : size - margin] = 2
    low_d, high_d = 4.0, max(5.0, min(12.0, size / 6))
    placed: list[tuple[np.ndarray, float]] = []
    attempts = 0
    while len(placed) < wanted and attempts < wanted * 400:
        attempts += 1
        diameter = float(rng.uniform(low_d, high_d))
        radius = diameter / 2
        reach = margin + radius + 2
        if size - 2 * reach <= 0:
            continue
        centre = rng.uniform(reach, size - reach, 3)
        if any(np.linalg.norm(centre - c) < radius + r + 2.5 for c, r in placed):
            continue
        placed.append((centre, radius))
        low = np.floor(centre - radius - 1).astype(int)
        high = np.ceil(centre + radius + 2).astype(int)
        grid = np.ogrid[tuple(slice(a, b) for a, b in zip(low, high))]
        inside = sum((g - c) ** 2 for g, c in zip(grid, centre)) <= radius**2
        box = labels[low[0] : high[0], low[1] : high[1], low[2] : high[2]]
        box[inside] = 1
    grey = np.where(labels == 2, MATERIAL_GREY, VOID_GREY).astype(np.float32)
    grey += rng.normal(0.0, NOISE_SIGMA, grey.shape).astype(np.float32)
    grey = np.clip(np.rint(grey), 0, 65535).astype(np.uint16)
    void = int((labels == 1).sum())
    material = int((labels == 2).sum())
    truth = {
        "size_voxels": [size, size, size],
        "spacing_mm": [spacing] * 3,
        "seed": seed,
        "margin_voxels": margin,
        "threshold": THRESHOLD,
        "void_is": "dark",
        "pore_count": len(placed),
        "void_voxels": void,
        "material_voxels": material,
        "outside_voxels": int((labels == 0).sum()),
        "dark_voxels_at_threshold": int((grey < THRESHOLD).sum()),
        "void_fraction": void / (void + material),
        "material_volume_mm3": material * spacing**3,
        "pores": [
            {
                "centre_mm": [float(v) * spacing for v in centre],
                "centre_voxels": [float(v) for v in centre],
                "diameter_mm": 2 * radius * spacing,
                "diameter_voxels": 2 * radius,
            }
            for centre, radius in placed
        ],
    }
    return grey, labels, truth


def write_block(out, size: int, seed: int, spacing: float, pores=None, margin=None) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    grey, labels, truth = make_block(size, seed, spacing, pores, margin)
    label_volume.write_volume(out / "grey.nrrd", grey, [spacing] * 3)
    label_volume.write_label_volume(
        out / "truth.nrrd", labels, [spacing] * 3, segments={1: "void", 2: "material"}
    )
    truth["files"] = {"grey": str(out / "grey.nrrd"), "truth": str(out / "truth.nrrd")}
    (out / "truth.json").write_text(json.dumps(truth, indent=2))
    return truth


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--size", type=int, default=64, help="voxels along each side")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--spacing", type=float, default=0.02, help="voxel size in mm")
    parser.add_argument("--out", required=True)
    parser.add_argument("--pores", type=int, help="number of pores (default grows with size)")
    parser.add_argument("--margin", type=int, help="air margin in voxels (default size/16)")
    args = parser.parse_args(argv)
    truth = write_block(args.out, args.size, args.seed, args.spacing, args.pores, args.margin)
    print(json.dumps({k: v for k, v in truth.items() if k != "pores"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
