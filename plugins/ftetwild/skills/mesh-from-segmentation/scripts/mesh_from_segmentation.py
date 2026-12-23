# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy>=1.24",
#   "pynrrd>=1.0",
#   "scikit-image>=0.21",
#   "pytetwild==0.4.2",
# ]
# ///
"""Tetrahedral mesh of the material in a label volume, with a report on how well it fits.

A label volume in (NRRD, labels indexed x, y, z, segment names in the
``segments`` header field). Marching cubes gives the material's surface,
fTetWild fills it with tetrahedra, node order is fixed so every element has a
positive volume, and two files come out: a ``.vtu`` to look at and a flat
``.inp`` (``*NODE`` and ``*ELEMENT, TYPE=C3D4``, no parts or instances) for a
solver.

    python mesh_from_segmentation.py LABELS.nrrd --out DIR [--name mesh]
        [--edge-length-fac 0.05 | --edge-length-abs MM] [--epsilon 0.001]
        [--no-optimize] [--threads 0] [--material-name material] [--void-name void]
        [--volume-note-percent 0.5] [--outside-step 1]

The report (printed, and written as ``DIR/NAME.report.json``) compares the
mesh with the labels: volume, closed cavities one by one, the lowest scaled
Jacobian, element count, time and peak memory. Nothing in it stops the run.
The run fails (exit 1, no ``.inp``) only when an element has no positive
volume, because no solver can use that mesh.

Material is the segment named ``material`` when the file has one, and
otherwise every voxel that is not ``void``. Coordinates are millimetres in
the label volume's own frame.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import tempfile
import time
import types

import numpy as np

#: Corner triples (the three neighbours of each corner) that give a positive Jacobian.
_CORNER_EDGES = ((0, 1, 2, 3), (1, 2, 0, 3), (2, 0, 1, 3), (3, 0, 2, 1))


# --------------------------------------------------------------- the labels


def read_labels(path):
    """``(labels[x, y, z], spacing, origin, {value: name})`` from a label volume."""

    import nrrd  # noqa: PLC0415

    data, header = nrrd.read(str(path))
    if data.ndim != 3 or data.dtype.kind not in "iu":
        raise ValueError("%s is not a 3-D volume of integer labels" % path)
    directions = header.get("space directions")
    if directions is not None:
        spacing = [float(np.linalg.norm(row)) for row in np.asarray(directions, dtype=float)]
    else:
        spacing = [float(v) for v in header.get("spacings", (1.0, 1.0, 1.0))]
    origin = [float(v) for v in header.get("space origin", (0.0, 0.0, 0.0))]
    raw = header.get("segments")
    if raw is None:
        raise ValueError("%s has no `segments` field naming its labels" % path)
    segments = {int(k): str(v) for k, v in (json.loads(raw) if isinstance(raw, str) else raw).items()}
    return data, np.asarray(spacing), np.asarray(origin), segments


def material_mask(labels, segments, material_name="material", void_name="void"):
    """``(mask, how)``: the named material segment, or everything that is not void."""

    by_name = {name.strip().lower(): value for value, name in segments.items()}
    if material_name.lower() in by_name:
        return labels == by_name[material_name.lower()], "the segment %r" % material_name
    if void_name.lower() in by_name:
        return labels != by_name[void_name.lower()], "every voxel that is not %r" % void_name
    raise ValueError(
        "no segment named %r or %r; the file's segments are %s"
        % (material_name, void_name, json.dumps({str(k): v for k, v in segments.items()}))
    )


def closed_cavities(material, spacing, origin):
    """Voids the material closes off: ``[{centre_mm, voxels, volume_mm3}]``.

    A cavity is a face-connected group of non-material voxels that does not
    reach the edge of the volume.
    """

    from skimage import measure  # noqa: PLC0415

    padded = np.pad(~material, 1, constant_values=True)
    labelled = measure.label(padded, connectivity=1)
    outside = labelled[0, 0, 0]
    counts = np.bincount(labelled.ravel())
    keep = [v for v in range(1, len(counts)) if v != outside and counts[v]]
    if not keep:
        return []
    index = np.nonzero((labelled != 0) & (labelled != outside))
    values = labelled[index]
    voxel = float(np.prod(spacing))
    out = []
    sums = [np.bincount(values, weights=axis, minlength=len(counts)) for axis in index]
    for value in keep:
        centre = np.array([s[value] for s in sums]) / counts[value] - 1.0  # undo the padding
        out.append(
            {
                "centre_mm": [float(v) for v in origin + centre * spacing],
                "voxels": int(counts[value]),
                "volume_mm3": float(counts[value] * voxel),
            }
        )
    return out


def surface_of(material, spacing, origin):
    """Marching-cubes surface of the material, closed at the edges of the volume."""

    from skimage import measure  # noqa: PLC0415

    padded = np.pad(material, 1).astype(np.float32)
    verts, faces, _, _ = measure.marching_cubes(padded, 0.5, spacing=tuple(float(s) for s in spacing))
    verts = verts - np.asarray(spacing) + np.asarray(origin)
    return verts.astype(np.float64), faces.astype(np.int32)


def stage(text):
    """One line on stderr as each stage ends, so a job that is stopped shows how far it got."""
    print("mesh_from_segmentation: " + text, file=sys.stderr, flush=True)


def surface_coarse_outside(material, spacing, origin, step):
    """The part's outside at a coarser grid, its closed cavities at the voxel grid.

    The outside surface of a scanned part is most of the triangles (every voxel
    step of it), and a model of the pores does not need it at voxel detail.
    Here the outside comes from the part with its cavities filled, reduced by
    ``step`` voxels a side, and each closed cavity is surfaced at full
    resolution in its own box, turned inside out so the mesher reads it as a
    hole. Voids open to the outside follow the coarse outside and are not kept.
    Returns ``(vertices, faces, inside)``; ``inside(points)`` says which points
    (mm) lie in the material this surface bounds: in the coarse outside and not
    in a cavity.
    """

    from scipy import ndimage as ndi  # noqa: PLC0415
    from skimage import measure  # noqa: PLC0415

    spacing = np.asarray(spacing, dtype=np.float64)
    origin = np.asarray(origin, dtype=np.float64)
    filled = ndi.binary_fill_holes(material)
    coarse = measure.block_reduce(filled, step, np.mean) >= 0.5
    padded = np.pad(coarse, 1).astype(np.float32)
    verts, faces, _, _ = measure.marching_cubes(padded, 0.5)
    # A coarse voxel i covers fine voxels i*step .. i*step+step-1; its centre is between them.
    verts = ((verts - 1.0) * step + (step - 1) / 2.0) * spacing + origin
    all_verts, all_faces, count = [verts], [faces.astype(np.int64)], len(verts)
    holes, found = ndi.label(filled & ~material)
    for value, box in enumerate(ndi.find_objects(holes), start=1):
        if box is None:
            continue
        grown = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in box)
        block = np.pad(holes[grown] == value, 1).astype(np.float32)
        v, f, _, _ = measure.marching_cubes(block, 0.5)
        start = np.array([g.start for g in grown], dtype=np.float64)
        all_verts.append((v - 1.0 + start) * spacing + origin)
        all_faces.append(f[:, ::-1].astype(np.int64) + count)
        count += len(v)
    cavity = holes > 0
    del holes

    def inside(points):
        index = np.floor((np.asarray(points) - origin) / spacing + 0.5).astype(np.int64)
        ok = ((index >= 0) & (index < np.array(material.shape))).all(axis=1)
        fine = np.clip(index, 0, np.array(material.shape) - 1)
        block = np.clip(fine // step, 0, np.array(coarse.shape) - 1)
        in_part = coarse[block[:, 0], block[:, 1], block[:, 2]]
        in_cavity = cavity[fine[:, 0], fine[:, 1], fine[:, 2]]
        return ok & in_part & ~in_cavity

    return np.concatenate(all_verts).astype(np.float64), np.concatenate(all_faces).astype(np.int32), inside


# ----------------------------------------------------------------- the mesh


def _tetrahedralize(vertices, faces, **options):
    """Call ``pytetwild.tetrahedralize``.

    pytetwild 0.4.2 imports PyVista when it is imported, to register an
    optional accessor, although the NumPy call used here needs none of it.
    When PyVista is absent an empty stand-in module satisfies that import
    (the accessor then registers nothing) and is removed again.

    fTetWild writes a scratch surface file into the working directory, so the
    call runs in a temporary one.
    """

    stand_in = False
    try:
        import pyvista  # noqa: F401, PLC0415
    except ImportError:
        sys.modules["pyvista"] = types.ModuleType("pyvista")
        stand_in = True
    try:
        import pytetwild  # noqa: PLC0415
    finally:
        if stand_in:
            sys.modules.pop("pyvista", None)
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as scratch:
        os.chdir(scratch)
        try:
            return pytetwild.tetrahedralize(vertices, faces, **options)
        finally:
            os.chdir(here)


def signed_volumes(points, tets):
    a, b, c, d = (points[tets[:, i]] for i in range(4))
    return np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6.0


def orient(points, tets):
    """Swap two nodes of every inverted element; returns ``(tets, flipped, volumes)``."""

    tets = np.array(tets, dtype=np.int64)
    volumes = signed_volumes(points, tets)
    inverted = volumes < 0
    tets[inverted] = tets[inverted][:, [0, 2, 1, 3]]
    return tets, int(inverted.sum()), np.abs(volumes)


def scaled_jacobian(points, tets):
    """Scaled Jacobian of each linear tetrahedron: 1 for a regular one, 0 for a flat one."""

    best = np.full(len(tets), np.inf)
    for corner, i, j, k in _CORNER_EDGES:
        p = points[tets[:, corner]]
        e1, e2, e3 = points[tets[:, i]] - p, points[tets[:, j]] - p, points[tets[:, k]] - p
        jac = np.einsum("ij,ij->i", np.cross(e1, e2), e3)
        lengths = (
            np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1) * np.linalg.norm(e3, axis=1)
        )
        best = np.minimum(best, np.divide(jac, lengths, out=np.zeros_like(jac), where=lengths > 0))
    return best * np.sqrt(2.0)


def compact(points, tets):
    """Drop nodes no element uses."""

    used, inverse = np.unique(tets, return_inverse=True)
    return points[used], inverse.reshape(tets.shape)


def boundary_shells(points, tets):
    """Closed boundary surfaces of the mesh: ``[{enclosed_mm3, centre_mm, triangles}]``.

    Each shell's volume is signed with normals pointing out of the material:
    the outside of the part is positive and a cavity is negative.
    """

    faces = np.concatenate(
        [tets[:, [1, 2, 3]], tets[:, [0, 3, 2]], tets[:, [0, 1, 3]], tets[:, [0, 2, 1]]]
    )
    key = np.sort(faces, axis=1)
    _, first, counts = np.unique(key, axis=0, return_index=True, return_counts=True)
    outer = faces[first[counts == 1]]
    if len(outer) == 0:
        return []
    nodes, local = np.unique(outer, return_inverse=True)
    local = local.reshape(-1, 3)
    parent = np.arange(len(nodes))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in np.concatenate([local[:, [0, 1]], local[:, [1, 2]]]):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    root = np.array([find(i) for i in range(len(nodes))])
    shell_of = root[local[:, 0]]
    a, b, c = (points[outer[:, i]] for i in range(3))
    signed = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0
    shells = []
    for value in np.unique(shell_of):
        chosen = shell_of == value
        corners = np.unique(outer[chosen])
        shells.append(
            {
                "enclosed_mm3": float(signed[chosen].sum()),
                "centre_mm": [float(v) for v in points[corners].mean(axis=0)],
                "triangles": int(chosen.sum()),
            }
        )
    return shells


def compare_cavities(in_labels, in_mesh, spacing):
    """Pair label cavities with mesh cavities by position; list what has no partner."""

    reach = 2.0 * float(np.max(spacing))
    free = list(range(len(in_mesh)))
    missing, paired = [], 0
    for cavity in sorted(in_labels, key=lambda c: -c["voxels"]):
        radius = (3.0 * cavity["volume_mm3"] / (4.0 * np.pi)) ** (1.0 / 3.0)
        centre = np.asarray(cavity["centre_mm"])
        best, best_distance = None, radius + reach
        for index in free:
            distance = float(np.linalg.norm(centre - np.asarray(in_mesh[index]["centre_mm"])))
            if distance <= best_distance:
                best, best_distance = index, distance
        if best is None:
            missing.append(
                {
                    "what": "closed in the labels, no cavity in the mesh",
                    "centre_mm": cavity["centre_mm"],
                    "label_voxels": cavity["voxels"],
                }
            )
        else:
            free.remove(best)
            paired += 1
    extra = [
        {
            "what": "cavity in the mesh, no closed void of its own in the labels",
            "centre_mm": in_mesh[index]["centre_mm"],
            "mesh_volume_mm3": abs(in_mesh[index]["enclosed_mm3"]),
        }
        for index in free
    ]
    return paired, missing + extra


# -------------------------------------------------------------------- files


def write_inp(path, points, tets, source=""):
    """A flat deck: every node, then every element as C3D4, numbered from 1."""

    with open(path, "w") as handle:
        handle.write("*HEADING\n")
        handle.write("Tetrahedral mesh of %s; lengths in mm\n" % (source or "a label volume"))
        handle.write("*NODE\n")
        ids = np.arange(1, len(points) + 1)
        np.savetxt(handle, np.column_stack([ids, points]), fmt="%d, %.9g, %.9g, %.9g")
        handle.write("*ELEMENT, TYPE=C3D4, ELSET=MATERIAL\n")
        ids = np.arange(1, len(tets) + 1)
        np.savetxt(handle, np.column_stack([ids, tets + 1]), fmt="%d, %d, %d, %d, %d")


def _vtk_array(name, values, vtk_type, components=None):
    data = np.ascontiguousarray(values).tobytes()
    header = np.array([len(data)], dtype="<u4").tobytes()
    extra = "" if components is None else ' NumberOfComponents="%d"' % components
    return '<DataArray type="%s" Name="%s"%s format="binary">%s</DataArray>\n' % (
        vtk_type,
        name,
        extra,
        base64.b64encode(header + data).decode("ascii"),
    )


def write_vtu(path, points, tets, cell_data=None):
    """A VTK unstructured grid of linear tetrahedra (uncompressed inline binary)."""

    count = len(tets)
    with open(path, "w") as handle:
        handle.write(
            '<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
            'byte_order="LittleEndian" header_type="UInt32">\n<UnstructuredGrid>\n'
            '<Piece NumberOfPoints="%d" NumberOfCells="%d">\n<Points>\n' % (len(points), count)
        )
        handle.write(_vtk_array("Points", points.astype("<f8"), "Float64", 3))
        handle.write("</Points>\n<Cells>\n")
        handle.write(_vtk_array("connectivity", tets.astype("<i8").ravel(), "Int64"))
        handle.write(_vtk_array("offsets", np.arange(4, 4 * count + 1, 4, dtype="<i8"), "Int64"))
        handle.write(_vtk_array("types", np.full(count, 10, dtype="u1"), "UInt8"))
        handle.write("</Cells>\n<CellData>\n")
        for name, values in (cell_data or {}).items():
            handle.write(_vtk_array(name, np.asarray(values, dtype="<f8"), "Float64"))
        handle.write("</CellData>\n</Piece>\n</UnstructuredGrid>\n</VTKFile>\n")


def peak_memory_bytes():
    """Peak resident memory of this process, or None where the system does not say."""

    try:
        import resource  # noqa: PLC0415

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(peak if sys.platform == "darwin" else peak * 1024)
    except ImportError:
        pass
    try:  # Windows
        import ctypes  # noqa: PLC0415
        from ctypes import wintypes  # noqa: PLC0415

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                )
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        # Declared types: the process handle is pointer-sized, and an undeclared call
        # passes it as a 32-bit int, which the system refuses on 64-bit Windows.
        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype = wintypes.HANDLE
        info = ctypes.windll.psapi.GetProcessMemoryInfo
        info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        info.restype = wintypes.BOOL
        if info(current(), ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize)
    except (ImportError, AttributeError, OSError):
        pass
    return None


# ---------------------------------------------------------------------- run


def mesh_labels(
    labels_path,
    out_dir,
    *,
    name="mesh",
    edge_length_fac=0.05,
    edge_length_abs=None,
    epsilon=1e-3,
    optimize=True,
    threads=0,
    material_name="material",
    void_name="void",
    volume_note_percent=0.5,
    outside_step=1,
):
    """Mesh one label volume; returns ``(report, exit code)``."""

    started = time.perf_counter()
    labels, spacing, origin, segments = read_labels(labels_path)
    material, how = material_mask(labels, segments, material_name, void_name)
    voxels = int(material.sum())
    if voxels == 0:
        raise ValueError("the material segment of %s is empty" % labels_path)
    label_volume_mm3 = voxels * float(np.prod(spacing))
    stage("read %s, %d material voxels" % (labels.shape, voxels))
    cavities = closed_cavities(material, spacing, origin)
    stage("%d closed cavities in the labels" % len(cavities))
    inside = None
    if outside_step > 1:
        vertices, faces, inside = surface_coarse_outside(material, spacing, origin, outside_step)
    else:
        vertices, faces = surface_of(material, spacing, origin)
    surfaced = time.perf_counter()
    stage("surface of %d triangles in %.0f s; tetrahedralizing" % (len(faces), surfaced - started))
    points, tets = _tetrahedralize(
        vertices,
        faces,
        edge_length_fac=edge_length_fac,
        edge_length_abs=edge_length_abs,
        epsilon=epsilon,
        optimize=optimize,
        num_threads=threads,
        # With a surface of two resolutions the mesher's own inside test (a winding number
        # over the whole soup) emptied a real part; the labels say what is material.
        **({"disable_filtering": True} if inside is not None else {}),
    )
    if inside is not None:
        points, tets = np.asarray(points, dtype=np.float64), np.asarray(tets)
        kept = inside(points[tets].mean(axis=1))
        stage("%d of %d tetrahedra are in the material" % (int(kept.sum()), len(tets)))
        tets = tets[kept]
    meshed = time.perf_counter()
    stage("%d tetrahedra in %.0f s" % (len(tets), meshed - surfaced))
    points, tets = compact(np.asarray(points, dtype=np.float64), np.asarray(tets))
    tets, flipped, volumes = orient(points, tets)
    quality = scaled_jacobian(points, tets)
    flat = np.flatnonzero(volumes <= 0)
    shells = boundary_shells(points, tets)
    mesh_cavities = [s for s in shells if s["enclosed_mm3"] < 0]
    paired, differences = compare_cavities(cavities, mesh_cavities, spacing)
    mesh_volume = float(volumes.sum())
    difference = 100.0 * (mesh_volume - label_volume_mm3) / label_volume_mm3
    extent = points.max(axis=0) - points.min(axis=0)

    os.makedirs(out_dir, exist_ok=True)
    vtu_path = os.path.join(out_dir, name + ".vtu")
    inp_path = os.path.join(out_dir, name + ".inp")
    report_path = os.path.join(out_dir, name + ".report.json")
    write_vtu(vtu_path, points, tets, {"scaled_jacobian": quality, "volume": volumes})
    usable = len(flat) == 0
    if usable:
        write_inp(inp_path, points, tets, os.path.basename(str(labels_path)))
    finished = time.perf_counter()
    peak = peak_memory_bytes()
    report = {
        "labels": os.path.abspath(str(labels_path)),
        "material_is": how,
        "usable": usable,
        "files": {"vtu": vtu_path, "inp": inp_path if usable else None, "report": report_path},
        "parameters": {
            "edge_length_fac": None if edge_length_abs else edge_length_fac,
            "edge_length_abs_mm": edge_length_abs,
            "epsilon": epsilon,
            "optimize": optimize,
            "threads": threads,
            "outside_step_voxels": outside_step,
        },
        "surface_triangles": int(len(faces)),
        "elements": int(len(tets)),
        "nodes": int(len(points)),
        "element_type": "C3D4",
        "bounding_box_mm": [float(v) for v in extent],
        "ideal_edge_length_mm": float(
            edge_length_abs or edge_length_fac * np.linalg.norm(vertices.max(0) - vertices.min(0))
        ),
        "voxel_size_mm": [float(v) for v in spacing],
        "volume": {
            "mesh_mm3": mesh_volume,
            "labels_mm3": label_volume_mm3,
            "material_voxels": voxels,
            "difference_percent": difference,
            "worth_a_second_look_above_percent": volume_note_percent,
            "worth_a_second_look": abs(difference) > volume_note_percent,
        },
        "cavities": {
            "closed_in_labels": len(cavities),
            "in_mesh": len(mesh_cavities),
            "paired": paired,
            "differences": differences,
            "outer_surfaces_in_mesh": len(shells) - len(mesh_cavities),
        },
        "quality": {
            "lowest_scaled_jacobian": float(quality.min()),
            "elements_below_0_1": int((quality < 0.1).sum()),
            "median_scaled_jacobian": float(np.median(quality)),
        },
        "node_order_reversed_elements": flipped,
        "elements_without_positive_volume": {
            "count": int(len(flat)),
            "first_centres_mm": [
                [float(v) for v in points[tets[i]].mean(axis=0)] for i in flat[:20]
            ],
        },
        "seconds": {
            "surface": round(surfaced - started, 2),
            "tetrahedralize": round(meshed - surfaced, 2),
            "checks_and_files": round(finished - meshed, 2),
            "total": round(finished - started, 2),
        },
        "peak_memory_bytes": peak,
        "peak_memory_gb": None if peak is None else round(peak / 1e9, 3),
    }
    with open(report_path, "w") as handle:
        json.dump(report, handle, indent=2)
    return report, 0 if usable else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("labels", help="a label volume (NRRD)")
    parser.add_argument("--out", required=True, help="folder for the mesh files and the report")
    parser.add_argument("--name", default="mesh", help="file name stem")
    size = parser.add_mutually_exclusive_group()
    size.add_argument(
        "--edge-length-fac",
        type=float,
        default=0.05,
        help="target edge length as a fraction of the bounding-box diagonal",
    )
    size.add_argument("--edge-length-abs", type=float, help="target edge length in mm")
    parser.add_argument(
        "--epsilon",
        type=float,
        default=1e-3,
        help="how far the mesh surface may sit from the input surface, as a fraction of the "
        "bounding-box diagonal",
    )
    parser.add_argument("--no-optimize", action="store_true", help="skip quality optimization")
    parser.add_argument("--threads", type=int, default=0, help="0 uses every core")
    parser.add_argument("--material-name", default="material")
    parser.add_argument("--void-name", default="void")
    parser.add_argument(
        "--volume-note-percent",
        type=float,
        default=0.5,
        help="volume difference the report marks as worth a second look",
    )
    parser.add_argument(
        "--outside-step",
        type=int,
        default=1,
        help="take the part's outside surface from a grid this many voxels coarser, keeping "
        "closed cavities at voxel detail (for a whole scanned part; 1 keeps every voxel step)",
    )
    args = parser.parse_args(argv)
    try:
        report, code = mesh_labels(
            args.labels,
            args.out,
            name=args.name,
            edge_length_fac=args.edge_length_fac,
            edge_length_abs=args.edge_length_abs,
            epsilon=args.epsilon,
            optimize=not args.no_optimize,
            threads=args.threads,
            material_name=args.material_name,
            void_name=args.void_name,
            volume_note_percent=args.volume_note_percent,
            outside_step=max(1, args.outside_step),
        )
    except (ValueError, OSError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
