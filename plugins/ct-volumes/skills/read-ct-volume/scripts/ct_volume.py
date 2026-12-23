# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy>=1.24",
#   "pynrrd>=1.0",
#   "tifffile>=2023.7",
#   "pillow>=10",
#   "h5py>=3.8",
# ]
# ///
"""Inspect, crop, downsample and convert reconstructed CT volumes.

Three sources are read: a folder of slice images (TIFF or PNG, one file per
z), an NRRD file, and an HDF5 dataset. ``info`` reads headers only and never
the voxels. ``convert`` writes a grey NRRD; ``labels`` writes the label
volume (see ``label_volume.py``). Both read one slice at a time where the
source allows it, and both record any crop and downsample factor in the
output header.

Commands::

    python ct_volume.py info SOURCE [--dataset /path/in/file]
    python ct_volume.py convert SOURCE -o grey.nrrd [--spacing SX SY SZ]
        [--crop X0:X1,Y0:Y1,Z0:Z1] [--downsample F] [--method mean|stride]
    python ct_volume.py labels SOURCE -o labels.nrrd --names 1=void,2=material
        [--spacing SX SY SZ] [--crop ...] [--downsample F]

Axes: an image's columns are x, its rows are y, and the file order (sorted by
name, numbers compared as numbers) is z. Arrays are written ``[x, y, z]``.
An HDF5 dataset is taken as ``[z, y, x]`` unless ``--h5-order xyz`` is given.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import label_volume  # noqa: E402

IMAGE_SUFFIXES = (".tif", ".tiff", ".png")


# ------------------------------------------------------------------ sources


def _natural(name: str):
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def stack_files(folder: str) -> list[str]:
    names = [n for n in os.listdir(folder) if n.lower().endswith(IMAGE_SUFFIXES)]
    return [os.path.join(folder, n) for n in sorted(names, key=_natural)]


def _read_slice(path: str) -> np.ndarray:
    """One slice image as ``[y, x]``."""

    if path.lower().endswith((".tif", ".tiff")):
        import tifffile  # noqa: PLC0415

        image = tifffile.imread(path)
    else:
        from PIL import Image  # noqa: PLC0415

        image = np.asarray(Image.open(path))
    if image.ndim == 3:  # an RGB(A) export of a grey or label image
        if not (image[..., :3] == image[..., :1]).all():
            raise ValueError("%s is a colour image; a CT slice has one channel" % path)
        image = image[..., 0]
    if image.ndim != 2:
        raise ValueError("%s has %d axes; a slice has two" % (path, image.ndim))
    return image


def _slice_header(path: str) -> dict:
    """Shape, dtype and any pixel size of one slice file, without its pixels."""

    out: dict = {}
    if path.lower().endswith((".tif", ".tiff")):
        import tifffile  # noqa: PLC0415

        with tifffile.TiffFile(path) as tif:
            page = tif.pages[0]
            out.update(rows=int(page.shape[0]), columns=int(page.shape[1]), dtype=str(page.dtype))
            out["pages_in_file"] = len(tif.pages)
            tags = page.tags
            if "XResolution" in tags and "YResolution" in tags:
                unit = int(tags["ResolutionUnit"].value) if "ResolutionUnit" in tags else 1
                per = {2: 25.4, 3: 10.0}.get(unit)  # inch or centimetre, in mm
                xn, xd = tags["XResolution"].value
                yn, yd = tags["YResolution"].value
                if per and xn and yn:
                    out["pixel_size_mm"] = [per * xd / xn, per * yd / yn]
                    out["pixel_size_from"] = "TIFF resolution tags"
    else:
        from PIL import Image  # noqa: PLC0415

        with Image.open(path) as image:
            width, height = image.size
            mode = image.mode
        dtype = {"L": "uint8", "P": "uint8", "1": "bool", "I;16": "uint16", "I": "int32"}.get(
            mode, mode
        )
        out.update(rows=int(height), columns=int(width), dtype=dtype)
    return out


SIDECAR_SUFFIXES = (".txt", ".log", ".ini", ".cfg", ".pca", ".xtekct", ".vgi")
SIDECAR_MAX_BYTES = 200_000
SIDECAR_UNIT_WORDS = (
    "um",
    "µm",
    "μm",
    "micron",
    "micrometre",
    "micrometer",
    "mm",
    "nm",
)


def sidecars(folder: str) -> list[dict]:
    """The scanner's own text records beside the slices, as ``name = value`` lines.

    A slice export often leaves the voxel size out of the images and in a small
    text file next to them. Nothing is interpreted here: each file's values are
    reported as written, with whether any value or name states a length unit.
    """

    found: list[dict] = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not name.lower().endswith(SIDECAR_SUFFIXES) or not os.path.isfile(path):
            continue
        if os.path.getsize(path) > SIDECAR_MAX_BYTES:
            found.append({"file": name, "skipped": "larger than %d bytes" % SIDECAR_MAX_BYTES})
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        values: dict[str, str] = {}
        for line in text.splitlines():
            for mark in ("=", ":"):
                if mark in line:
                    key, value = line.split(mark, 1)
                    if key.strip() and value.strip():
                        values[key.strip()] = value.strip()
                    break
        size_keys = [k for k in values if "pixel" in k.lower() or "voxel" in k.lower()]
        stated = any(
            word in (key + " " + values[key]).lower().replace("(", " ").replace(")", " ").split()
            for key in size_keys
            for word in SIDECAR_UNIT_WORDS
        )
        entry: dict = {"file": name, "values": values}
        if size_keys:
            entry["size_values"] = {key: values[key] for key in size_keys}
            entry["units_stated"] = stated
        found.append(entry)
    return found


class Source:
    """A volume read one z slice at a time: ``shape`` is ``(nx, ny, nz)``."""

    kind = "?"
    shape: tuple[int, int, int]
    dtype: np.dtype
    spacing: tuple[float, float, float] | None = None
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def plane(self, z: int) -> np.ndarray:  # ``[x, y]``
        raise NotImplementedError


class StackSource(Source):
    kind = "image stack"

    def __init__(self, folder: str):
        self.files = stack_files(folder)
        if not self.files:
            raise ValueError("no TIFF or PNG slices in %s" % folder)
        first = _read_slice(self.files[0])
        self.shape = (first.shape[1], first.shape[0], len(self.files))
        self.dtype = first.dtype

    def plane(self, z: int) -> np.ndarray:
        image = _read_slice(self.files[z])
        if image.shape != (self.shape[1], self.shape[0]):
            raise ValueError(
                "%s is %s, the first slice is %s"
                % (self.files[z], image.shape, (self.shape[1], self.shape[0]))
            )
        return image.T


class NrrdSource(Source):
    kind = "NRRD"

    def __init__(self, path: str):
        volume = label_volume.read_volume(path)  # pynrrd reads the whole array
        self.data = volume.data
        self.shape = tuple(int(v) for v in volume.data.shape)
        self.dtype = volume.data.dtype
        self.spacing, self.origin = volume.spacing, volume.origin
        self.segments = volume.segments

    def plane(self, z: int) -> np.ndarray:
        return self.data[:, :, z]


class H5Source(Source):
    kind = "HDF5"

    def __init__(self, path: str, dataset: str | None, order: str):
        import h5py  # noqa: PLC0415

        self.file = h5py.File(path, "r")
        name = dataset or _only_volume(self.file)
        self.dataset = self.file[name]
        if self.dataset.ndim != 3:
            raise ValueError("%s%s has %d axes" % (path, name, self.dataset.ndim))
        self.order = order
        shape = tuple(int(v) for v in self.dataset.shape)
        self.shape = shape if order == "xyz" else shape[::-1]
        self.dtype = self.dataset.dtype

    def plane(self, z: int) -> np.ndarray:
        if self.order == "xyz":
            return np.asarray(self.dataset[:, :, z])
        return np.asarray(self.dataset[z, :, :]).T


def _h5_volumes(handle) -> list[dict]:
    found: list[dict] = []

    def visit(name, node):
        if hasattr(node, "shape") and len(node.shape) == 3:
            found.append(
                {
                    "dataset": "/" + name,
                    "shape": [int(v) for v in node.shape],
                    "dtype": str(node.dtype),
                    "chunks": list(node.chunks) if node.chunks else None,
                    "compression": node.compression,
                    "attributes": {k: _plain(v) for k, v in node.attrs.items()},
                }
            )

    handle.visititems(visit)
    return found


def _only_volume(handle) -> str:
    volumes = _h5_volumes(handle)
    if len(volumes) != 1:
        names = ", ".join(v["dataset"] for v in volumes) or "none"
        raise ValueError("pass --dataset: the file's 3-D datasets are %s" % names)
    return volumes[0]["dataset"]


def _plain(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def open_source(path: str, dataset: str | None = None, h5_order: str = "zyx") -> Source:
    if os.path.isdir(path):
        return StackSource(path)
    lower = path.lower()
    if lower.endswith((".nrrd", ".nhdr")):
        return NrrdSource(path)
    if lower.endswith((".h5", ".hdf5", ".hdf", ".nxs")):
        return H5Source(path, dataset, h5_order)
    raise ValueError("%s is not a slice folder, an NRRD file or an HDF5 file" % path)


# --------------------------------------------------------------------- info


def _memory(shape, dtype) -> dict:
    count = int(np.prod([int(v) for v in shape]))
    size = count * np.dtype(dtype).itemsize
    return {"voxels": count, "bytes": size, "gigabytes": round(size / 1e9, 3)}


def info(path: str, dataset: str | None = None) -> dict:
    """Header facts of a volume; no voxels are read."""

    out: dict = {"path": path}
    if os.path.isdir(path):
        files = stack_files(path)
        if not files:
            raise ValueError("no TIFF or PNG slices in %s" % path)
        head = _slice_header(files[0])
        dtype = head["dtype"]
        out.update(
            kind="image stack",
            slices=len(files),
            first_slice=os.path.basename(files[0]),
            last_slice=os.path.basename(files[-1]),
            size_voxels=[head["columns"], head["rows"], len(files)],
            axis_order="x = image columns, y = image rows, z = file order",
            dtype=dtype,
        )
        try:
            out["bits"] = np.dtype(dtype).itemsize * 8
            out["in_memory"] = _memory(out["size_voxels"], dtype)
        except TypeError:
            out["in_memory"] = None
        if head.get("pages_in_file", 1) > 1:
            out["note"] = "the first file holds %d pages; this reader takes one page per file" % (
                head["pages_in_file"]
            )
        if "pixel_size_mm" in head:
            out["pixel_size_mm"] = head["pixel_size_mm"]
            out["pixel_size_from"] = head["pixel_size_from"]
        else:
            out["pixel_size_mm"] = None
        out["slice_spacing_mm"] = None
        out["voxel_size_known"] = False
        beside = sidecars(path)
        if beside:
            out["sidecar"] = beside
        return out
    lower = path.lower()
    if lower.endswith((".nrrd", ".nhdr")):
        facts = label_volume.describe(path)
        header = label_volume.read_header(path)
        dtype = np.dtype(header["type"]) if _is_dtype(header["type"]) else None
        out.update(
            kind="NRRD",
            size_voxels=facts["size_voxels"],
            axis_order="x, y, z (as written in the file)",
            dtype=str(header["type"]),
            encoding=str(header.get("encoding")),
            spacing_mm=facts["spacing_mm"],
            origin_mm=facts["origin_mm"],
            voxel_size_known="space directions" in header or "spacings" in header,
            segments=facts["segments"],
            is_label_volume=facts["is_label_volume"],
        )
        if dtype is not None:
            out["bits"] = dtype.itemsize * 8
            out["in_memory"] = _memory(facts["size_voxels"], dtype)
        for key in ("crop", "downsample", "source"):
            if key in header:
                out[key] = header[key]
        return out
    if lower.endswith((".h5", ".hdf5", ".hdf", ".nxs")):
        import h5py  # noqa: PLC0415

        with h5py.File(path, "r") as handle:
            volumes = _h5_volumes(handle)
        for volume in volumes:
            volume["bits"] = np.dtype(volume["dtype"]).itemsize * 8
            volume["in_memory"] = _memory(volume["shape"], volume["dtype"])
        chosen = [v for v in volumes if dataset in (None, v["dataset"])]
        out.update(
            kind="HDF5",
            volumes=chosen,
            axis_order="as stored; taken as z, y, x unless --h5-order xyz is given",
            voxel_size_known=False,
            note="voxel size, if recorded, is in the attributes or a sibling dataset",
        )
        return out
    raise ValueError("%s is not a slice folder, an NRRD file or an HDF5 file" % path)


def _is_dtype(name) -> bool:
    try:
        np.dtype(name)
    except TypeError:
        return False
    return True


# ------------------------------------------------------------------ convert


def parse_crop(text: str | None, shape) -> tuple[tuple[int, int], ...]:
    """``X0:X1,Y0:Y1,Z0:Z1`` in voxels of the source; an empty side keeps the edge."""

    full = tuple((0, int(n)) for n in shape)
    if not text:
        return full
    parts = text.split(",")
    if len(parts) != 3:
        raise ValueError("--crop takes X0:X1,Y0:Y1,Z0:Z1")
    out = []
    for part, (low, high) in zip(parts, full):
        start, _, stop = part.partition(":")
        a = int(start) if start.strip() else low
        b = int(stop) if stop.strip() else high
        a, b = max(low, a), min(high, b)
        if b <= a:
            raise ValueError("crop %r is empty for an axis of %d voxels" % (part, high))
        out.append((a, b))
    return tuple(out)


def read_block(source: Source, crop, factor: int = 1, method: str = "stride") -> np.ndarray:
    """The cropped, downsampled volume ``[x, y, z]``, read slice by slice.

    ``stride`` keeps every ``factor``-th voxel (the only choice that keeps
    label values); ``mean`` averages ``factor``-cubed blocks of a grey volume.
    """

    (x0, x1), (y0, y1), (z0, z1) = crop
    if factor < 1:
        raise ValueError("the downsample factor is a whole number of 1 or more")
    if factor == 1 or method == "stride":
        planes = [source.plane(z)[x0:x1:factor, y0:y1:factor] for z in range(z0, z1, factor)]
        return np.stack(planes, axis=2)
    nx, ny, nz = ((b - a) // factor for a, b in crop)
    if min(nx, ny, nz) < 1:
        raise ValueError("factor %d leaves no voxels" % factor)
    out = np.empty((nx, ny, nz), dtype=np.float32)
    for k in range(nz):
        total = np.zeros((nx, ny), dtype=np.float64)
        for z in range(z0 + k * factor, z0 + (k + 1) * factor):
            plane = source.plane(z)[x0 : x0 + nx * factor, y0 : y0 + ny * factor]
            total += plane.reshape(nx, factor, ny, factor).sum(axis=(1, 3), dtype=np.float64)
        out[:, :, k] = total / factor**3
    if np.dtype(source.dtype).kind in "iu":
        return np.rint(out).astype(source.dtype)
    return out.astype(source.dtype)


def _geometry(source: Source, spacing, crop, factor: int):
    base = tuple(float(v) for v in spacing) if spacing else source.spacing
    known = base is not None
    base = base or (1.0, 1.0, 1.0)
    new_spacing = tuple(s * factor for s in base)
    # Voxel centres: a strided or block-averaged voxel sits at the centre of its block.
    origin = tuple(
        o + (c[0] + (factor - 1) / 2.0) * s for o, c, s in zip(source.origin, crop, base)
    )
    return new_spacing, origin, known


def _record(source_path: str, crop, factor: int, method: str) -> dict:
    return {
        "source": os.path.abspath(source_path),
        "crop": json.dumps([list(c) for c in crop]),
        "downsample": str(factor),
        "downsample_method": method if factor > 1 else "none",
    }


def convert(args) -> dict:
    source = open_source(args.source, args.dataset, args.h5_order)
    crop = parse_crop(args.crop, source.shape)
    data = read_block(source, crop, args.downsample, args.method)
    spacing, origin, known = _geometry(source, args.spacing, crop, args.downsample)
    label_volume.write_volume(
        args.output, data, spacing, origin, _record(args.source, crop, args.downsample, args.method)
    )
    return {
        "output": args.output,
        "kind": "grey volume",
        "size_voxels": list(data.shape),
        "dtype": str(data.dtype),
        "spacing_mm": list(spacing),
        "origin_mm": list(origin),
        "voxel_size_known": known,
        "crop_voxels": [list(c) for c in crop],
        "downsample": args.downsample,
        "downsample_method": args.method if args.downsample > 1 else "none",
        "in_memory": _memory(data.shape, data.dtype),
    }


def parse_names(text: str | None) -> dict[int, str]:
    names: dict[int, str] = {}
    for part in (text or "").split(","):
        if not part.strip():
            continue
        value, _, name = part.partition("=")
        names[int(value)] = name.strip()
    return names


def labels(args) -> dict:
    source = open_source(args.source, args.dataset, args.h5_order)
    if np.dtype(source.dtype).kind not in "iub":
        raise ValueError("%s holds %s values, not integer labels" % (args.source, source.dtype))
    crop = parse_crop(args.crop, source.shape)
    data = read_block(source, crop, args.downsample, "stride")
    spacing, origin, known = _geometry(source, args.spacing, crop, args.downsample)
    values, counts = np.unique(data, return_counts=True)
    names = parse_names(args.names) or dict(getattr(source, "segments", {}) or {})
    named = {
        int(v): names.get(int(v), "label-%d" % int(v)) for v in values if int(v) != 0
    }
    label_volume.write_label_volume(
        args.output, data, spacing, origin, named, _record(args.source, crop, args.downsample, "stride")
    )
    return {
        "output": args.output,
        "kind": "label volume",
        "size_voxels": list(data.shape),
        "spacing_mm": list(spacing),
        "origin_mm": list(origin),
        "voxel_size_known": known,
        "crop_voxels": [list(c) for c in crop],
        "downsample": args.downsample,
        "values": {str(int(v)): int(c) for v, c in zip(values, counts)},
        "segments": {str(v): n for v, n in sorted(named.items())},
        "unnamed_values": [int(v) for v in values if int(v) != 0 and int(v) not in names],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    cmd_info = sub.add_parser("info", help="header facts only; no voxels are read")
    cmd_info.add_argument("source")
    cmd_info.add_argument("--dataset", help="HDF5 dataset path")
    for name, text in (
        ("convert", "write a grey NRRD, optionally cropped or downsampled"),
        ("labels", "write the label volume from a label stack, NRRD or HDF5 dataset"),
    ):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("source")
        cmd.add_argument("-o", "--output", required=True)
        cmd.add_argument("--dataset", help="HDF5 dataset path")
        cmd.add_argument("--h5-order", choices=("zyx", "xyz"), default="zyx")
        cmd.add_argument(
            "--spacing", type=float, nargs=3, metavar=("SX", "SY", "SZ"), help="voxel size in mm"
        )
        cmd.add_argument("--crop", help="X0:X1,Y0:Y1,Z0:Z1 in source voxels")
        cmd.add_argument("--downsample", type=int, default=1, metavar="F")
        if name == "convert":
            cmd.add_argument("--method", choices=("mean", "stride"), default="mean")
        else:
            cmd.add_argument("--names", help="label names, e.g. 1=void,2=material")
    args = parser.parse_args(argv)
    try:
        if args.command == "info":
            result = info(args.source, args.dataset)
        elif args.command == "convert":
            result = convert(args)
        else:
            result = labels(args)
    except (ValueError, OSError, KeyError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, default=_plain))
    return 0


if __name__ == "__main__":
    sys.exit(main())
