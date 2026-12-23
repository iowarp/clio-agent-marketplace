"""ftetwild: mesh a generated block and check the report against the known mask."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("nrrd")
pytest.importorskip("skimage")

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "skills" / "mesh-from-segmentation" / "scripts" / "mesh_from_segmentation.py"
MAKE_BLOCK = PLUGIN.parent / "ct-volumes" / "tests" / "make_block.py"
EXPORTER = PLUGIN.parent / "visuals" / "skills" / "fe-mesh-view" / "scripts" / "fea_glb.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


mesher = _load("mesh_from_segmentation", SCRIPT)
make_block = _load("make_block", MAKE_BLOCK)


# ------------------------------------------------- checks that need no mesher


def test_inverted_elements_are_reversed_and_quality_is_scaled() -> None:
    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    tets, flipped, volumes = mesher.orient(points, np.array([[0, 2, 1, 3], [0, 1, 2, 3]]))
    assert flipped == 1 and volumes == pytest.approx([1 / 6, 1 / 6])
    assert (mesher.signed_volumes(points, tets) > 0).all()
    regular = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], dtype=float)
    assert mesher.scaled_jacobian(regular, mesher.orient(regular, [[0, 1, 2, 3]])[0])[
        0
    ] == pytest.approx(1.0)
    sliver = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0.3, 0.3, 1e-6]], dtype=float)
    assert mesher.scaled_jacobian(sliver, np.array([[0, 1, 2, 3]]))[0] < 1e-5


def test_closed_cavities_are_counted_and_located() -> None:
    material = np.ones((12, 12, 12), dtype=bool)
    material[3:5, 3:5, 3:5] = False  # closed
    material[8:10, 8:10, 10:] = False  # reaches the edge: open
    found = mesher.closed_cavities(material, np.array([0.5, 0.5, 0.5]), np.array([10.0, 0, 0]))
    assert len(found) == 1 and found[0]["voxels"] == 8
    assert found[0]["centre_mm"] == pytest.approx([11.75, 1.75, 1.75])


def test_material_is_the_named_segment_or_the_complement_of_void() -> None:
    labels = np.array([[[0, 1, 2]]], dtype=np.uint8)
    mask, how = mesher.material_mask(labels, {1: "void", 2: "material"})
    assert mask.tolist() == [[[False, False, True]]] and "material" in how
    mask, how = mesher.material_mask(labels, {1: "Void"})
    assert mask.tolist() == [[[True, False, True]]] and "not 'void'" in how
    with pytest.raises(ValueError, match="pores"):
        mesher.material_mask(labels, {1: "pores"})


def test_cavity_differences_are_listed_with_coordinates() -> None:
    labels = [{"centre_mm": [1.0, 1, 1], "voxels": 30, "volume_mm3": 0.03}] + [
        {"centre_mm": [5.0, 5, 5], "voxels": 9, "volume_mm3": 0.009}
    ]
    mesh = [{"enclosed_mm3": -0.03, "centre_mm": [1.02, 1, 1]}] + [
        {"enclosed_mm3": -0.01, "centre_mm": [8.0, 8, 8]}
    ]
    paired, differences = mesher.compare_cavities(labels, mesh, np.array([0.02, 0.02, 0.02]))
    assert paired == 1
    assert [(d["what"].split(",")[0], d["centre_mm"]) for d in differences] == [
        ("closed in the labels", [5.0, 5, 5]),
        ("cavity in the mesh", [8.0, 8, 8]),
    ]


# ------------------------------------------------------------- a real mesh


@pytest.fixture(scope="module")
def meshed(tmp_path_factory):
    if importlib.util.find_spec("pytetwild") is None:
        pytest.skip("pytetwild is not installed")
    folder = tmp_path_factory.mktemp("mesh")
    truth = make_block.write_block(folder, 64, 1, 0.02)
    before = set(os.listdir())
    report, code = mesher.mesh_labels(folder / "truth.nrrd", folder / "out")
    assert set(os.listdir()) == before, "the mesher leaves nothing in the working directory"
    return folder, truth, report, code


def test_the_block_meshes_and_the_report_matches_the_mask(meshed) -> None:
    folder, truth, report, code = meshed
    assert code == 0 and report["usable"] is True
    assert report["elements"] > 1000 and report["element_type"] == "C3D4"
    volume = report["volume"]
    assert volume["labels_mm3"] == pytest.approx(truth["material_volume_mm3"])
    assert abs(volume["difference_percent"]) < 0.5 and volume["worth_a_second_look"] is False
    cavities = report["cavities"]
    assert cavities["closed_in_labels"] == truth["pore_count"]
    assert cavities["in_mesh"] == truth["pore_count"] and cavities["differences"] == []
    assert cavities["outer_surfaces_in_mesh"] == 1
    assert 0 < report["quality"]["lowest_scaled_jacobian"] <= 1
    assert report["elements_without_positive_volume"]["count"] == 0
    assert report["seconds"]["total"] > 0 and report["peak_memory_bytes"]
    assert json.loads(Path(report["files"]["report"]).read_text())["elements"] == report["elements"]


def test_the_inp_is_flat_with_positive_c3d4_elements(meshed) -> None:
    _, _, report, _ = meshed
    text = Path(report["files"]["inp"]).read_text()
    keywords = [line.split(",")[0].upper() for line in text.splitlines() if line.startswith("*")]
    assert keywords == ["*HEADING", "*NODE", "*ELEMENT"]
    assert "*ELEMENT, TYPE=C3D4" in text
    nodes, elements, mode = {}, [], None
    for line in text.splitlines():
        if line.startswith("*"):
            mode = line.split(",")[0].upper()
        elif mode == "*NODE":
            parts = line.split(",")
            nodes[int(parts[0])] = [float(v) for v in parts[1:]]
        elif mode == "*ELEMENT":
            elements.append([int(v) for v in line.split(",")][1:])
    assert len(nodes) == report["nodes"] and len(elements) == report["elements"]
    points = np.array([nodes[i] for i in range(1, len(nodes) + 1)])
    volumes = mesher.signed_volumes(points, np.array(elements) - 1)
    assert (volumes > 0).all()
    assert volumes.sum() == pytest.approx(report["volume"]["mesh_mm3"], rel=1e-6)


def test_the_vtu_reads_back(meshed) -> None:
    meshio = pytest.importorskip("meshio")
    _, _, report, _ = meshed
    mesh = meshio.read(report["files"]["vtu"])
    assert len(mesh.points) == report["nodes"]
    assert mesh.cells[0].type == "tetra" and len(mesh.cells[0].data) == report["elements"]
    assert mesh.cell_data["scaled_jacobian"][0].min() == pytest.approx(
        report["quality"]["lowest_scaled_jacobian"]
    )


def test_the_mesh_view_exporter_reads_the_flat_inp(meshed, tmp_path: Path) -> None:
    if not EXPORTER.is_file():
        pytest.skip("the fe-mesh-view exporter is not in this checkout")
    fea_glb = _load("fea_glb", EXPORTER)
    _, _, report, _ = meshed
    node_ids, coords, elements = fea_glb.read_inp(report["files"]["inp"])
    assert len(node_ids) == report["nodes"] and len(elements) == report["elements"]
    assert {family for family, _ in elements} == {"tet"}


def test_a_threshold_segment_that_covers_the_air_meshes_the_same_part(meshed, tmp_path) -> None:
    """Only `void` is named and it includes the air around the part."""

    import nrrd

    folder, truth, _, _ = meshed
    labels, header = nrrd.read(str(folder / "truth.nrrd"))
    header["segments"] = json.dumps({"1": "void"})
    nrrd.write(str(tmp_path / "t.nrrd"), (labels != 2).astype(np.uint8), header)
    data, spacing, origin, segments = mesher.read_labels(tmp_path / "t.nrrd")
    mask, _ = mesher.material_mask(data, segments)
    assert int(mask.sum()) == truth["material_voxels"]
    assert len(mesher.closed_cavities(mask, spacing, origin)) == truth["pore_count"]


@pytest.mark.skipif(not os.environ.get("CLIO_SLOW_TESTS"), reason="minutes; set CLIO_SLOW_TESTS=1")
def test_a_256_block_meshes(tmp_path: Path) -> None:
    if importlib.util.find_spec("pytetwild") is None:
        pytest.skip("pytetwild is not installed")
    truth = make_block.write_block(tmp_path, 256, 1, 0.02)
    report, code = mesher.mesh_labels(tmp_path / "truth.nrrd", tmp_path / "out")
    assert code == 0
    assert abs(report["volume"]["difference_percent"]) < 0.5
    assert abs(report["cavities"]["in_mesh"] - truth["pore_count"]) <= 3


def test_a_coarse_outside_keeps_every_closed_cavity_at_voxel_detail(tmp_path: Path) -> None:
    """A whole part: the outside from a grid 4 voxels coarser, the pores unchanged."""

    nrrd = pytest.importorskip("nrrd")
    size = 96
    z, y, x = np.mgrid[:size, :size, :size]
    body = (x - 48) ** 2 + (y - 48) ** 2 < 40**2
    body &= (z > 4) & (z < 92)
    labels = np.where(body, 1, 0).astype(np.uint8)
    centres = [(30, 40, 44), (60, 56, 50), (48, 30, 70)]
    for cx, cy, cz in centres:
        labels[((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2 <= 9) & body] = 2
    header = {"space directions": np.eye(3) * 0.005, "space origin": np.zeros(3),
              "segments": json.dumps({"1": "material", "2": "void"})}  # fmt: skip
    nrrd.write(str(tmp_path / "part.nrrd"), labels, header)

    fine = mesher.surface_of(labels == 1, [0.005] * 3, [0.0] * 3)
    coarse = mesher.surface_coarse_outside(labels == 1, [0.005] * 3, [0.0] * 3, 4)
    inside = coarse[2]
    probes = np.array([[44, 40, 30], [48, 48, 48], [1, 1, 1], [48, 48, 2]]) * 0.005  # [z, y, x]
    assert inside(probes).tolist() == [False, True, False, False]  # pore, metal, air, air
    assert len(coarse[1]) < len(fine[1]) / 3  # far fewer triangles to mesh from

    report, code = mesher.mesh_labels(
        tmp_path / "part.nrrd", tmp_path / "out", outside_step=4, edge_length_fac=0.08
    )
    assert code == 0 and report["usable"]
    assert report["cavities"]["closed_in_labels"] == 3 and report["cavities"]["in_mesh"] == 3
    assert abs(report["volume"]["difference_percent"]) < 3.0
    assert report["parameters"]["outside_step_voxels"] == 4

