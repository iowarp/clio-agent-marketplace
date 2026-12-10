"""Tests for the FE mesh-view exporter and renderer in fe-mesh-view/scripts (numpy only)."""

from __future__ import annotations

import importlib.util
import struct
import json
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "fe-mesh-view" / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fea_glb = _load("fea_glb")

# Two C3D8R bricks sharing the face x=1, written the way Abaqus writes a flat .inp.
TWO_BRICKS_INP = """*Heading
*Node
 1, 0., 0., 0.
 2, 1., 0., 0.
 3, 1., 1., 0.
 4, 0., 1., 0.
 5, 0., 0., 1.
 6, 1., 0., 1.
 7, 1., 1., 1.
 8, 0., 1., 1.
 9, 2., 0., 0.
10, 2., 1., 0.
11, 2., 0., 1.
12, 2., 1., 1.
*Element, type=C3D8R
1, 1, 2, 3, 4, 5, 6, 7, 8
2, 2, 9, 10, 3, 6, 11, 12,
7
*Nset, nset=All, generate
1, 12, 1
"""


def _bricks(tmp_path: Path):
    path = tmp_path / "bricks.inp"
    path.write_text(TWO_BRICKS_INP)
    return fea_glb.read_inp(str(path))


def _signed_volume(mesh) -> float:
    a, b, c = (mesh.positions[mesh.triangles[:, i]] for i in range(3))
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def test_exterior_mesh_drops_the_shared_face_and_points_outward(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    assert len(elements) == 2 and elements[1][1][-1] == 7, "continuation line is joined"
    mesh = fea_glb.exterior_mesh(node_ids, coords, elements)
    assert mesh.topology == "surface" and len(mesh.triangles) == 20
    assert _signed_volume(mesh) == pytest.approx(2.0)
    np.testing.assert_allclose(mesh.node_positions()[mesh.node_index], mesh.positions)


def test_keep_mask_removes_elements(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    mesh = fea_glb.exterior_mesh(node_ids, coords, elements, keep=np.array([True, False]))
    assert len(mesh.triangles) == 12
    assert _signed_volume(mesh) == pytest.approx(1.0)


def test_cell_mesh_records_both_sides_of_every_face(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    mesh = fea_glb.cell_mesh(node_ids, coords, elements)
    assert mesh.topology == "cells" and mesh.cells == 2
    assert len(mesh.triangles) == 22, "11 unique quads: 10 outer + the shared one"
    per_face = {(int(a), int(b)) for a, b in zip(mesh.cell_a[::4], mesh.cell_b[::4], strict=False)}
    assert per_face == {(0, -1), (1, -1), (0, 1)}
    boundary = mesh.triangles[mesh.cell_b[mesh.triangles[:, 0]] == -1]
    outer = fea_glb.Mesh(mesh.positions, boundary, mesh.node_index)
    assert _signed_volume(outer) == pytest.approx(2.0), "faces point out of cell a"


def test_hierarchical_inp_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "part.inp"
    path.write_text("*Part, name=Block\n*Node\n1, 0., 0., 0.\n")
    with pytest.raises(ValueError, match="Instance"):
        fea_glb.read_inp(str(path))


def test_glb_roundtrip_with_frames_and_cell_fields(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    mesh = fea_glb.cell_mesh(node_ids, coords, elements)
    density = np.array([[1.0, 1.0], [1.0, 0.4], [1.0, 0.1]])
    mises = np.linspace(0, 11, 12)
    out = tmp_path / "cells.glb"
    meta = fea_glb.write_glb(
        str(out),
        mesh,
        [fea_glb.Field("DENSITY", density), fea_glb.Field("S_MISES", mises)],
        stage="optimized",
        source={"kind": "t"},
        frames=["Cycle 0", "Cycle 1", "Cycle 2"],
    )
    assert meta["topology"] == "cells"
    assert [f["label"] for f in meta["frames"]] == ["Cycle 0", "Cycle 1", "Cycle 2"]
    dens = next(f for f in meta["fields"] if f["name"] == "DENSITY")
    assert (dens["location"], dens["frames"], dens["count"], dens["min"]) == (
        "cell",
        3,
        2,
        pytest.approx(0.1),
    )

    data = out.read_bytes()
    assert struct.unpack("<4sII", data[:12]) == (b"glTF", 2, len(data))
    back, fields, back_meta = fea_glb.read_glb(str(out))
    np.testing.assert_array_equal(back.cell_b, mesh.cell_b)
    np.testing.assert_array_equal(back.node_index, mesh.node_index)
    by_name = {f.name: f for f in fields}
    np.testing.assert_allclose(by_name["DENSITY"].values, density)
    np.testing.assert_allclose(by_name["S_MISES"].values[0], mises)
    assert back_meta["counts"] == {"vertices": 44, "triangles": 22, "nodes": 12, "cells": 2}
    assert back_meta["bounds"] == {"min": [0, 0, 0], "max": [2, 1, 1]}
    assert "enclosed_volume" not in back_meta, "a cells export is not a closed surface"


def test_surface_export_reports_its_enclosed_volume(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    out = tmp_path / "s.glb"
    meta = fea_glb.write_glb(
        str(out), fea_glb.exterior_mesh(node_ids, coords, elements), stage="baseline", source={}
    )
    assert meta["enclosed_volume"] == pytest.approx(2.0)


def test_field_shape_is_checked_against_the_mesh(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    surface = fea_glb.exterior_mesh(node_ids, coords, elements)
    with pytest.raises(ValueError, match="values per frame"):
        fea_glb.write_glb(
            str(tmp_path / "x.glb"),
            surface,
            [fea_glb.Field("S_MISES", np.zeros(3))],
            stage="baseline",
            source={},
        )
    with pytest.raises(ValueError, match="cells-topology"):
        fea_glb.write_glb(
            str(tmp_path / "x.glb"),
            surface,
            [fea_glb.Field("DENSITY", np.ones(2))],
            stage="baseline",
            source={},
        )


def test_ascii_and_binary_stl_weld_to_the_same_mesh(tmp_path: Path) -> None:
    tri = np.array([[[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[1, 0, 0], [1, 1, 0], [0, 1, 0]]], float)
    ascii_path = tmp_path / "a.stl"
    lines = ["solid s"]
    for face in tri:
        lines += ["facet normal 0 0 1", " outer loop"]
        lines += [f"  vertex {x} {y} {z}" for x, y, z in face]
        lines += [" endloop", "endfacet"]
    ascii_path.write_text("\n".join(lines + ["endsolid s"]))
    binary_path = tmp_path / "b.stl"
    body = b"".join(
        struct.pack("<3f", 0, 0, 1) + face.astype("<f4").tobytes() + b"\0\0" for face in tri
    )
    binary_path.write_bytes(b"\0" * 80 + struct.pack("<I", len(tri)) + body)
    for path in (ascii_path, binary_path):
        positions, triangles = fea_glb.read_stl(str(path))
        assert len(positions) == 4 and len(triangles) == 2


def test_projection_carries_every_frame() -> None:
    source = np.array([[0, 0, 0], [10, 0, 0]], dtype=float)
    values = np.array([[5.0, 50.0], [6.0, 60.0]])
    target = np.array([[1, 0, 0], [9, 1, 0]], dtype=float)
    np.testing.assert_allclose(fea_glb.project_nearest(source, values, target), [[5, 50], [6, 60]])


def test_stl_projection_uses_only_exported_surface_nodes(tmp_path: Path) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    source_mesh = fea_glb.exterior_mesh(node_ids, coords, elements)
    fe = tmp_path / "fe.glb"
    fea_glb.write_glb(
        str(fe),
        source_mesh,
        [fea_glb.Field("S_MISES", np.arange(12.0))],
        stage="optimized",
        source={},
    )
    stl = tmp_path / "s.stl"
    stl.write_text(
        "solid s\nfacet normal 0 0 1\n outer loop\n  vertex 0 0 0\n  vertex 2 0 0\n"
        "  vertex 2 1 1\n endloop\nendfacet\nendsolid s\n"
    )
    out = tmp_path / "o.glb"
    assert (
        fea_glb._main(
            ["stl", str(stl), "-o", str(out), "--stage", "optimized", "--project-from", str(fe)]
        )
        == 0
    )
    _, fields, _ = fea_glb.read_glb(str(out))
    np.testing.assert_allclose(sorted(fields[0].values[0]), [0.0, 8.0, 11.0])


# ----------------------------------------------- the load case (SETUP) and cuts

# The two bricks as a deck with a load case: the face x=0 held, the face x=2 loaded.
LOAD_CASE = (
    TWO_BRICKS_INP
    + """*Nset, nset=Fixed
1, 4, 5, 8
*Nset, nset=Pulled
9, 10,
11, 12
*Nset, nset=Ends
Fixed, Pulled
*Elset, elset=Right
2
*Surface, name=Top, type=ELEMENT
Right, S2
*Material, name=Alloy
*Elastic
110000., 0.34
*Density
4.43e-9
*Solid Section, elset=All, material=Alloy
*Step, nlgeom=NO
*Static
*Boundary
Fixed, 1, 3
"""
)


def _deck(tmp_path: Path, loads: str):
    path = tmp_path / "case.inp"
    path.write_text(LOAD_CASE + loads + "*End Step\n")
    return fea_glb.parse_deck(str(path))


def test_node_sets_are_read_with_generate_and_nested_names(tmp_path: Path) -> None:
    deck = _deck(tmp_path, "")
    assert fea_glb._members(deck.nsets, "ALL") == list(range(1, 13))
    assert fea_glb._members(deck.nsets, "PULLED") == [9, 10, 11, 12]
    assert sorted(fea_glb._members(deck.nsets, "ENDS")) == [1, 4, 5, 8, 9, 10, 11, 12]
    assert deck.elsets["RIGHT"] == [2] and deck.surfaces["TOP"] == ("ELEMENT", [("RIGHT", "S2")])


def test_setup_marks_held_and_loaded_nodes_for_each_load_keyword(tmp_path: Path) -> None:
    held = [1, 4, 5, 8]
    cases = {
        "*Cload\nPulled, 1, 250.\n": [9, 10, 11, 12],
        "*Cload\n9, 1, 250.\n": [9],
        # S2 of the second brick is its z=1 face, S4 its x=2 face, in the element's numbering
        "*Dsload\nTop, P, -80.\n": [6, 7, 11, 12],
        "*Dload\nRight, P2, -80.\n": [6, 7, 11, 12],
        "*Dload\n2, P4, -80.\n": [9, 10, 11, 12],
        # a pull by displacement: a non-zero prescribed value is the load
        "*Boundary\nPulled, 1, 1, 0.02\n": [9, 10, 11, 12],
    }
    for text, loaded in cases.items():
        deck = _deck(tmp_path, text)
        setup, summary = fea_glb.load_case(deck)
        by_node = dict(zip(deck.node_ids, setup, strict=True))
        assert sorted(n for n, v in by_node.items() if v == fea_glb.SETUP_LOADED) == loaded, text
        assert sorted(n for n, v in by_node.items() if v == fea_glb.SETUP_HELD) == held, text
        assert summary["held_nodes"] == 4 and summary["loaded_nodes"] == len(loaded)
        assert summary["names_not_found"] == []
    assert summary["loads"][0]["kind"] == "prescribed displacement"
    assert summary["loads"][0]["value"] == pytest.approx(0.02)
    assert summary["materials"] == [
        {"name": "Alloy", "properties": {"Elastic": [[110000.0, 0.34]], "Density": [[4.43e-9]]}}
    ]
    assert summary["steps"] == [{"parameters": ["NLGEOM"], "procedure": "Static"}]
    assert summary["supports"][0]["first_dof"] == 1 and summary["supports"][0]["last_dof"] == 3


def test_body_loads_and_unknown_names_are_reported_not_guessed(tmp_path: Path) -> None:
    deck = _deck(tmp_path, "*Dload\nAll, GRAV, 9810., 0., 0., -1.\n*Cload\nNowhere, 2, 1.\n")
    setup, summary = fea_glb.load_case(deck)
    assert (setup == fea_glb.SETUP_LOADED).sum() == 0
    assert [load["kind"] for load in summary["loads"]] == ["body load", "concentrated force"]
    assert summary["names_not_found"] == ["NOWHERE"]


def test_a_deck_without_a_load_case_gets_no_setup_field(tmp_path: Path) -> None:
    path = tmp_path / "bricks.inp"
    path.write_text(TWO_BRICKS_INP)
    setup, summary = fea_glb.load_case(fea_glb.parse_deck(str(path)))
    assert setup is None and summary["supports"] == [] and summary["loads"] == []
    out = tmp_path / "m.glb"
    assert fea_glb._main(["inp", str(path), "-o", str(out)]) == 0
    _, fields, meta = fea_glb.read_glb(str(out))
    assert fields == [] and meta["stage"] == "baseline"


def test_the_inp_command_writes_setup_and_cell_centres(tmp_path: Path, capsys) -> None:
    path = tmp_path / "case.inp"
    path.write_text(LOAD_CASE + "*Cload\nPulled, 1, 250.\n*End Step\n")
    out = tmp_path / "cells.glb"
    assert fea_glb._main(["inp", str(path), "-o", str(out), "--cells"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["setup"]["loads"][0]["magnitude"] == 250.0
    _, fields, meta = fea_glb.read_glb(str(out))
    by_name = {f.name: f for f in fields}
    assert sorted(by_name) == ["SETUP", "X", "Y", "Z"]
    assert by_name["SETUP"].location == "node" and "1 held" in by_name["SETUP"].label
    np.testing.assert_allclose(by_name["SETUP"].values[0], [1, 0, 0, 1, 1, 0, 0, 1, 2, 2, 2, 2])
    assert by_name["X"].location == "cell" and by_name["X"].unit == "mm"
    np.testing.assert_allclose(by_name["X"].values[0], [0.5, 1.5])
    np.testing.assert_allclose(by_name["Y"].values[0], [0.5, 0.5])
    np.testing.assert_allclose(by_name["Z"].values[0], [0.5, 0.5])
    assert meta["setup"]["held_nodes"] == 4

    surface = tmp_path / "surface.glb"
    assert fea_glb._main(["inp", str(path), "-o", str(surface)]) == 0
    capsys.readouterr()
    assert [f.name for f in fea_glb.read_glb(str(surface))[1]] == ["SETUP"]


def test_a_flat_tetrahedral_deck_from_a_mesher_and_a_calculix_deck_read_alike(tmp_path) -> None:
    mesher = tmp_path / "mesh.inp"
    mesher.write_text(
        "*HEADING\nmesh\n*NODE\n1, 0, 0, 0\n2, 1, 0, 0\n3, 0, 1, 0\n4, 0, 0, 1\n5, 1, 1, 1\n"
        "*ELEMENT, TYPE=C3D4, ELSET=MATERIAL\n1, 1, 2, 3, 4\n2, 2, 3, 4, 5\n"
    )
    node_ids, coords, elements = fea_glb.read_inp(str(mesher))
    assert len(node_ids) == 5 and [family for family, _ in elements] == ["tet", "tet"]
    calculix = tmp_path / "ccx.inp"
    calculix.write_text(
        mesher.read_text()
        + "*NSET,NSET=NFIX\n1,\n*NSET,NSET=NLOAD\n5\n*MATERIAL,NAME=EL\n*ELASTIC\n210000,.3\n"
        "*SOLID SECTION,ELSET=MATERIAL,MATERIAL=EL\n*STEP\n*STATIC\n*BOUNDARY\nNFIX,1,3\n"
        "*CLOAD\nNLOAD,3,10.\n*EL PRINT,ELSET=MATERIAL\nS\n*NODE FILE\nU\n*END STEP\n"
    )
    again = fea_glb.read_inp(str(calculix))
    np.testing.assert_array_equal(again[0], node_ids)
    assert again[2] == elements, "output requests after the mesh are not read as nodes"
    setup, _ = fea_glb.load_case(fea_glb.parse_deck(str(calculix)))
    np.testing.assert_allclose(setup, [1, 0, 0, 0, 2])
    mesh = fea_glb.cell_mesh(node_ids, coords, elements)
    centres = fea_glb.centre_fields(node_ids, coords, elements)
    np.testing.assert_allclose(centres[0].values[0], [0.25, 0.5])
    assert mesh.cells == 2


def test_render_view_draws_the_thresholded_frame(tmp_path: Path) -> None:
    render_view = _load("render_view")
    node_ids, coords, elements = _bricks(tmp_path)
    mesh = fea_glb.cell_mesh(node_ids, coords, elements)
    glb = tmp_path / "cells.glb"
    fea_glb.write_glb(
        str(glb),
        mesh,
        [fea_glb.Field("DENSITY", [[1.0, 1.0], [1.0, 0.1]])],
        stage="optimized",
        source={},
        frames=["Cycle 0", "Cycle 1"],
    )
    loaded, fields, _ = fea_glb.read_glb(str(glb))
    threshold = (fields[0], 0.3, 1.0)
    shown, cells = render_view.visible_triangles(loaded, fields, 1, threshold)
    assert len(shown) == 12 and set(cells.tolist()) == {0}
    out = tmp_path / "fig.png"
    result = render_view.render(
        str(glb),
        str(out),
        "DENSITY",
        1,
        ("DENSITY", 0.3, 1.0),
        camera={"position": [30, 20, 30], "target": [10, 5, 5]},
    )
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert result["triangles"] == 12 and result["frame"].startswith("Cycle 1")
