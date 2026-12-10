# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "pynrrd>=1.0"]
# ///
"""The label volume: the one file every CT step hands to the next.

A label volume is an NRRD file of integer labels:

* the array is indexed ``[x, y, z]``, which is what ``nrrd.read`` and
  ``nrrd.write`` give with their default ``index_order="F"``;
* ``uint8``, or ``uint16`` when a label value is above 255;
* the header has ``space dimension: 3``, ``space directions`` (a diagonal
  matrix of the voxel spacing), ``space origin`` and ``space units`` (mm);
* one key/value field, ``segments``, is a JSON object that maps each label
  value (as a string) to its segment name, for example
  ``segments:={"1": "void"}``. Label 0 is background and is not listed.

Grey volumes written by this plugin use the same geometry fields, so a grey
volume and its labels can be compared voxel for voxel.

Other scripts of this plugin import this module; it is also a small command::

    python label_volume.py info LABELS.nrrd
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from typing import Any

import numpy as np

SEGMENTS_KEY = "segments"
UNITS = ["mm", "mm", "mm"]


@dataclass
class Volume:
    """An array indexed ``[x, y, z]`` with its geometry and NRRD header."""

    data: np.ndarray
    spacing: tuple[float, float, float]
    origin: tuple[float, float, float]
    segments: dict[int, str] = field(default_factory=dict)
    header: dict[str, Any] = field(default_factory=dict)

    @property
    def voxel_volume(self) -> float:
        return float(self.spacing[0] * self.spacing[1] * self.spacing[2])

    def value_of(self, name: str) -> int | None:
        """The label value of the segment called ``name`` (case-insensitive)."""

        for value, segment in self.segments.items():
            if segment.strip().lower() == name.strip().lower():
                return value
        return None


def _nrrd():
    import nrrd  # noqa: PLC0415 - keeps `--help` working without pynrrd

    return nrrd


def geometry_header(spacing, origin=(0.0, 0.0, 0.0)) -> dict[str, Any]:
    """The geometry fields shared by label and grey volumes."""

    sx, sy, sz = (float(v) for v in spacing)
    return {
        "space dimension": 3,
        "space directions": np.diag([sx, sy, sz]),
        "space origin": np.asarray([float(v) for v in origin]),
        "space units": list(UNITS),
    }


def _geometry(header: dict[str, Any]) -> tuple[tuple[float, ...], tuple[float, ...]]:
    directions = header.get("space directions")
    if directions is not None:
        matrix = np.asarray(directions, dtype=float)
        spacing = tuple(float(np.linalg.norm(row)) for row in matrix)
    elif header.get("spacings") is not None:
        spacing = tuple(float(v) for v in header["spacings"])
    else:
        spacing = (1.0, 1.0, 1.0)
    origin = header.get("space origin")
    origin = (0.0, 0.0, 0.0) if origin is None else tuple(float(v) for v in origin)
    return spacing, origin


def parse_segments(header: dict[str, Any]) -> dict[int, str]:
    """The ``segments`` field as ``{label value: name}`` (empty when absent)."""

    raw = header.get(SEGMENTS_KEY)
    if raw is None:
        return {}
    data = json.loads(raw) if isinstance(raw, str) else raw
    return {int(value): str(name) for value, name in data.items()}


def write_label_volume(
    path, labels, spacing, origin=(0.0, 0.0, 0.0), segments=None, extra=None
) -> dict[str, Any]:
    """Write ``labels`` (indexed ``[x, y, z]``) as a label volume; returns the header.

    ``segments`` maps label values to names; label 0 is never listed. ``extra``
    adds key/value fields (strings), such as the crop or downsample factor a
    conversion applied.
    """

    labels = np.asarray(labels)
    if labels.ndim != 3:
        raise ValueError("a label volume has three axes (x, y, z); got %d" % labels.ndim)
    if labels.dtype.kind not in "iub":
        raise ValueError("labels must be integers; got %s" % labels.dtype)
    top = int(labels.max()) if labels.size else 0
    if labels.size and int(labels.min()) < 0:
        raise ValueError("label values cannot be negative")
    if top > 65535:
        raise ValueError("label value %d does not fit in uint16" % top)
    labels = labels.astype(np.uint16 if top > 255 else np.uint8, copy=False)
    names = {int(v): str(n) for v, n in (segments or {}).items() if int(v) != 0}
    header = geometry_header(spacing, origin)
    header[SEGMENTS_KEY] = json.dumps({str(v): names[v] for v in sorted(names)})
    for key, value in (extra or {}).items():
        header[str(key)] = value if isinstance(value, str) else json.dumps(value)
    _nrrd().write(str(path), labels, header)
    return header


def write_volume(path, data, spacing, origin=(0.0, 0.0, 0.0), extra=None) -> dict[str, Any]:
    """Write a grey volume (indexed ``[x, y, z]``) with the same geometry fields."""

    data = np.asarray(data)
    if data.ndim != 3:
        raise ValueError("a volume has three axes (x, y, z); got %d" % data.ndim)
    header = geometry_header(spacing, origin)
    for key, value in (extra or {}).items():
        header[str(key)] = value if isinstance(value, str) else json.dumps(value)
    _nrrd().write(str(path), data, header)
    return header


def read_volume(path) -> Volume:
    """Read any 3-D NRRD as ``[x, y, z]`` with spacing, origin and segments if present."""

    data, header = _nrrd().read(str(path))
    if data.ndim != 3:
        raise ValueError("%s has %d axes; a volume has three" % (path, data.ndim))
    spacing, origin = _geometry(header)
    return Volume(data, spacing, origin, parse_segments(header), dict(header))


def read_label_volume(path) -> Volume:
    """Read a label volume; raises when the file is not one."""

    volume = read_volume(path)
    if volume.data.dtype.kind not in "iu":
        raise ValueError("%s holds %s values, not integer labels" % (path, volume.data.dtype))
    if SEGMENTS_KEY not in volume.header:
        raise ValueError(
            "%s has no `segments` field, so its label values have no names; "
            "write it with write_label_volume or convert it with ct_volume.py labels" % path
        )
    return volume


def read_header(path) -> dict[str, Any]:
    """Header only, without reading the voxels."""

    return dict(_nrrd().read_header(str(path)))


def describe(path) -> dict[str, Any]:
    """What a label volume says about itself, from its header alone."""

    header = read_header(path)
    spacing, origin = _geometry(header)
    sizes = [int(v) for v in header["sizes"]]
    return {
        "path": str(path),
        "axis_order": "x, y, z",
        "size_voxels": sizes,
        "dtype": str(header.get("type")),
        "spacing_mm": list(spacing),
        "origin_mm": list(origin),
        "segments": {str(k): v for k, v in parse_segments(header).items()},
        "is_label_volume": SEGMENTS_KEY in header,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    info = sub.add_parser("info", help="print a label volume's header facts as JSON")
    info.add_argument("path")
    args = parser.parse_args(argv)
    print(json.dumps(describe(args.path), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
