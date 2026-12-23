# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy>=1.24",
#   "scipy>=1.10",
#   "pynrrd>=1.0",
#   "pillow>=10",
# ]
# ///
"""Pore candidates from a grey CT volume, with what the scan itself says about each cut-off.

    python pore_candidates.py GREY.nrrd --out DIR [--ladder 3,4,5,6,8]
        [--smooth 1.0] [--margin 3] [--box 31] [--write-labels K[,K]] [--min-voxels 8]

A pore that is a few voxels across is only a little darker than the material
around it, and the material is noisy. Which cut-off separates the two cannot
be read from a histogram, and a cut-off or a smallest size picked by feel
either drowns the pores in noise or deletes them. This script measures
instead:

* **The part** is the bright body: voxels above the valley between the
  material and what is darker than it, its largest piece, with enclosed holes
  filled. The analysis stays ``--margin`` voxels inside its surface, where the
  scan's blur would otherwise read as dark.
* **The drop** of a voxel is how far it is below the local material level, as
  a fraction of that level, after a Gaussian of ``--smooth`` voxels. The local
  level follows a brighter rim or a drift along the part.
* **The noise** is the spread of the drop over the material (a robust sigma).
  Cut-offs are multiples of it (``--ladder``), so the same ladder means the
  same thing on any scan.
* **At each cut-off** dark objects (candidates) and bright objects are counted
  by size class. Noise makes a bright blob as often as a dark one; a pore is
  only dark. So the bright count estimates how many of the dark candidates in
  that class are noise, from this scan alone.
* **The cut-off finds a pore; it does not draw it.** Each object is drawn on
  the unsmoothed volume, where a voxel is at least half as deep as the
  object's deepest smoothed voxel, so a deep pore is not swollen by the blur
  around it and a small one is not rounded away by the smoothing.
* **Micropores are kept.** The smallest class (8 to 26 voxels) is reported
  with its own estimate; it is not dropped by a size rule.
* **A picture sheet per cut-off** shows candidates of every size class at pore
  scale, plain and outlined, picked at random. Look at them, and show them to
  the person, before a cut-off is chosen.

Writes ``candidates.json`` and ``sheet_k<K>.png`` into ``--out``. With
``--write-labels K`` also ``labels_k<K>.nrrd``: the label volume of the pack,
``void`` (candidates of ``--min-voxels`` or more at that cut-off) and
``material``. Regions of 50,000 voxels or more are listed apart: they are not
pores, and are left out of the labels.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "read-ct-volume" / "scripts"))
import label_volume

CLASSES = (("8 to 26", 8, 26), ("27 to 99", 27, 99), ("100 to 999", 100, 999), ("1000 or more", 1000, 49_999))
REGION = 50_000
STRUCTURE = np.ones((3, 3, 3), dtype=bool)


def valley(sample: np.ndarray) -> float:
    """Otsu's threshold of a sample: the valley between the material and what is darker."""
    counts, edges = np.histogram(sample, bins=512)
    centres = (edges[:-1] + edges[1:]) / 2
    weight = np.cumsum(counts)
    total = np.cumsum(counts * centres)
    below = total / np.maximum(weight, 1)
    above = (total[-1] - total) / np.maximum(weight[-1] - weight, 1)
    between = weight * (weight[-1] - weight) * (below - above) ** 2
    return float(centres[int(np.argmax(between))])


def part_mask(smooth: np.ndarray) -> tuple[np.ndarray, float]:
    """The bright body with enclosed holes filled, and the threshold that found it."""
    sample = smooth[::4, ::4, ::4]
    sample = sample[sample > 0]
    level = valley(sample)
    labels, count = ndi.label(smooth > level)
    if count == 0:
        raise SystemExit("no material found: the volume has nothing above its own valley")
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    body = labels == int(np.argmax(sizes))
    del labels
    return ndi.binary_fill_holes(body), level


OFFSETS = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)], dtype=np.int64)


def objects(
    drop: np.ndarray, raw: np.ndarray, region: np.ndarray, centre: float, cutoff: float, sign: int
) -> tuple[np.ndarray, np.ndarray]:
    """Objects deeper than ``cutoff`` in the smoothed volume, drawn on the unsmoothed one.

    ``sign`` is 1 for dark objects (a drop below the level) and -1 for bright
    ones; depth is ``sign * (value - centre)``.

    The cut-off decides whether an object is there. It does not say where its
    edge is: around a deep pore the scan's blur is above any low cut-off for
    several voxels, which would swell the pore and join it to its neighbours,
    and the smoothing that finds a small pore also rounds its edge away. So
    each object is drawn again on the unsmoothed depth ``raw``: the voxels of
    the object and of its one-voxel rim that are at least half as deep as the
    object's own deepest smoothed voxel. Returns the labels (0 outside every
    object) and each object's size.

    Candidates are a small part of a scan, so the drawing works on their
    coordinates and never filters the whole volume.
    """
    seed = region & ((drop >= centre + cutoff) if sign > 0 else (drop <= centre - cutoff))
    labels, count = ndi.label(seed, structure=STRUCTURE)
    if count == 0:
        return labels, np.zeros(0, dtype=np.int64)
    where = np.argwhere(seed)
    del seed
    owner = labels[where[:, 0], where[:, 1], where[:, 2]]
    depth = sign * (drop[where[:, 0], where[:, 1], where[:, 2]] - centre)
    peak = np.zeros(count + 1, dtype=np.float32)
    np.maximum.at(peak, owner, depth)
    half = 0.5 * peak[owner]
    drawn = np.zeros(drop.shape, dtype=bool)
    limit = np.array(drop.shape, dtype=np.int64)
    for offset in OFFSETS:
        at = where + offset
        inside = ((at >= 0) & (at < limit)).all(axis=1)
        x, y, z = at[inside, 0], at[inside, 1], at[inside, 2]
        keep = region[x, y, z] & (sign * (raw[x, y, z] - centre) >= half[inside])
        drawn[x[keep], y[keep], z[keep]] = True
    # Two pores that one low cut-off joined are two objects again once drawn.
    labels, count = ndi.label(drawn, structure=STRUCTURE)
    return labels, np.bincount(labels.ravel(), minlength=count + 1)[1:]


def by_class(sizes: np.ndarray) -> list[int]:
    """Count objects per size class."""
    return [int(((sizes >= low) & (sizes <= high)).sum()) for _, low, high in CLASSES]


def sheet(grey, labels, slices, sizes, window, path, rng, per_class=8, half=16, zoom=5) -> int:
    """Write crops of random candidates of each size class, plain and outlined. Returns the tile count."""
    from PIL import Image, ImageDraw

    low, high = window
    side = (2 * half + 1) * zoom
    rows = []
    for name, small, large in CLASSES:
        ids = np.flatnonzero((sizes >= small) & (sizes <= large)) + 1
        if ids.size == 0:
            continue
        rows.append((name, rng.choice(ids, size=min(per_class, ids.size), replace=False)))
    if not rows:
        return 0
    image = Image.new("RGB", (per_class * (2 * side + 6) + 4, len(rows) * (side + 22) + 4), (24, 24, 24))
    draw = ImageDraw.Draw(image)
    tiles = 0
    for row, (name, ids) in enumerate(rows):
        top = row * (side + 22) + 20
        draw.text((4, top - 16), f"{name} voxels", fill=(230, 230, 230))
        for column, identity in enumerate(ids):
            where = slices[identity - 1]
            centre = [(s.start + s.stop) // 2 for s in where]
            x0, y0, z = centre[0] - half, centre[1] - half, centre[2]
            crop = np.zeros((2 * half + 1, 2 * half + 1), dtype=np.float32)
            mask = np.zeros(crop.shape, dtype=bool)
            xs = slice(max(x0, 0), min(x0 + crop.shape[0], grey.shape[0]))
            ys = slice(max(y0, 0), min(y0 + crop.shape[1], grey.shape[1]))
            crop[xs.start - x0 : xs.stop - x0, ys.start - y0 : ys.stop - y0] = grey[xs, ys, z]
            mask[xs.start - x0 : xs.stop - x0, ys.start - y0 : ys.stop - y0] = labels[xs, ys, z] == identity
            shade = np.clip((crop - low) / max(high - low, 1) * 255, 0, 255).astype(np.uint8)
            plain = np.repeat(np.repeat(shade.T, zoom, 0), zoom, 1)
            colour = np.stack([plain] * 3, axis=-1)
            big = np.repeat(np.repeat(mask.T, zoom, 0), zoom, 1)
            edge = big & ~ndi.binary_erosion(big, iterations=1)
            colour[edge] = (255, 200, 0)
            left = column * (2 * side + 6) + 4
            image.paste(Image.fromarray(plain).convert("RGB"), (left, top))
            image.paste(Image.fromarray(colour), (left + side + 2, top))
            draw.text((left + 2, top + 2), str(int(sizes[identity - 1])), fill=(255, 255, 255))
            tiles += 1
    image.save(path)
    return tiles


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("grey")
    parser.add_argument("--out", required=True)
    parser.add_argument("--ladder", default="3,4,5,6,8", help="cut-offs in multiples of the noise")
    parser.add_argument("--smooth", type=float, default=1.0, help="Gaussian sigma in voxels")
    parser.add_argument("--margin", type=int, default=3, help="voxels kept clear of the part's surface")
    parser.add_argument("--box", type=int, default=31, help="side of the local-level box in voxels")
    parser.add_argument("--write-labels", default="", help="also write the label volume at these cut-offs (comma-separated)")
    parser.add_argument("--min-voxels", type=int, default=8, help="smallest candidate kept in the labels")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ladder = [float(v) for v in args.ladder.split(",")]
    write_at = [float(v) for v in args.write_labels.split(",") if v.strip()]
    if any(all(abs(w - k) > 1e-9 for k in ladder) for w in write_at):
        raise SystemExit("--write-labels names a cut-off that is not on the ladder")
    rng = np.random.default_rng(args.seed)

    volume = label_volume.read_volume(args.grey)
    grey = volume.data
    smooth = ndi.gaussian_filter(grey.astype(np.float32), args.smooth) if args.smooth > 0 else grey.astype(np.float32)
    part, level = part_mask(smooth)
    region = ndi.binary_erosion(part, iterations=args.margin) if args.margin > 0 else part
    weight = ndi.uniform_filter(part.astype(np.float32), size=args.box, mode="constant")
    total = ndi.uniform_filter(np.where(part, smooth, 0).astype(np.float32), size=args.box, mode="constant")
    background = total / np.maximum(weight, 1e-6)
    del total
    drop = np.zeros(grey.shape, dtype=np.float32)
    np.divide(background - smooth, background, out=drop, where=region & (weight > 0.3))
    raw = np.zeros(grey.shape, dtype=np.float32)
    np.divide(background - grey, background, out=raw, where=region & (weight > 0.3))
    del background, weight, smooth
    sample = drop[region][:: max(1, int(region.sum()) // 5_000_000)]
    centre = float(np.median(sample))
    noise = float(1.4826 * np.median(np.abs(sample - centre)))
    material_level = float(np.median(grey[region][:: max(1, int(region.sum()) // 2_000_000)]))
    part_voxels = int(part.sum())
    result: dict[str, object] = {
        "volume": args.grey,
        "size_voxels": list(grey.shape),
        "spacing_mm": list(volume.spacing),
        "part_voxels": part_voxels,
        "part_threshold": level,
        "analysed_voxels": int(region.sum()),
        "margin_voxels": args.margin,
        "smooth_sigma_voxels": args.smooth,
        "material_level": material_level,
        "noise_sigma_of_drop": noise,
        "size_classes_voxels": [name for name, _, _ in CLASSES],
        "how_to_read": (
            "At each cut-off, dark objects are the candidates and bright objects are what noise alone "
            "makes at that depth. estimated_real is dark minus bright, per size class. A class whose "
            "estimated_real_share is low is mostly noise at that cut-off, whatever its count."
        ),
        "cutoffs": [],
    }
    for k in ladder:
        bright_labels, bright_sizes = objects(drop, raw, region, centre, k * noise, -1)
        del bright_labels
        dark_labels, dark_sizes = objects(drop, raw, region, centre, k * noise, 1)
        dark, light = by_class(dark_sizes), by_class(bright_sizes)
        voxels = [int(dark_sizes[(dark_sizes >= low) & (dark_sizes <= high)].sum()) for _, low, high in CLASSES]
        rows = []
        for index, (name, _, _) in enumerate(CLASSES):
            real = max(dark[index] - light[index], 0)
            rows.append({
                "size_class_voxels": name,
                "dark_objects": dark[index],
                "bright_objects": light[index],
                "estimated_real": real,
                "estimated_real_share": round(real / dark[index], 3) if dark[index] else None,
                "void_voxels": voxels[index],
                "void_fraction_percent": round(100 * voxels[index] / part_voxels, 5),
            })
        slices = ndi.find_objects(dark_labels, max_label=len(dark_sizes))
        dark_sizes = np.asarray(dark_sizes)
        name = f"sheet_k{k:g}.png"
        tiles = sheet(grey, dark_labels, slices, dark_sizes, (0.45 * material_level, 1.25 * material_level), out / name, rng)
        entry = {
            "cutoff_in_noise": k,
            "drop_percent": round(100 * (centre + k * noise), 2),
            "by_size": rows,
            "objects_under_8_voxels": int((dark_sizes < 8).sum()),
            "regions_of_50000_voxels_or_more": [int(v) for v in dark_sizes[dark_sizes >= REGION]],
            "sheet": name if tiles else None,
        }
        if any(abs(wanted - k) < 1e-9 for wanted in write_at):
            keep = (dark_sizes >= args.min_voxels) & (dark_sizes < REGION)
            void = np.concatenate([[False], keep])[dark_labels]
            labels = np.where(void, 1, np.where(part, 2, 0)).astype(np.uint8)
            target = out / f"labels_k{k:g}.nrrd"
            label_volume.write_label_volume(
                target, labels, volume.spacing, volume.origin, {1: "void", 2: "material"},
                extra={"pore_candidates": {"cutoff_in_noise": k, "min_voxels": args.min_voxels, "margin_voxels": args.margin}},
            )
            entry["labels"] = str(target)
            entry["labels_void_voxels"] = int(void.sum())
            del labels, void
        result["cutoffs"].append(entry)
        del dark_labels
    (out / "candidates.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
