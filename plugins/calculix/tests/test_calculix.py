"""calculix: the estimate, the pull deck, the .dat reader and (when ccx is present) a solve."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "skills" / "calculix-small-check" / "scripts"
EXPORTER = PLUGIN.parent / "visuals" / "skills" / "fe-mesh-view" / "scripts" / "fea_glb.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(SCRIPTS))
ccx_env = _load("ccx_env", SCRIPTS / "ccx_env.py")
estimate = _load("ccx_estimate", SCRIPTS / "ccx_estimate.py")
pull_deck = _load("pull_deck", SCRIPTS / "pull_deck.py")
ccx_to_glb = _load("ccx_to_glb", SCRIPTS / "ccx_to_glb.py")
run_ccx = _load("run_ccx", SCRIPTS / "run_ccx.py")
install_ccx = _load("install_ccx", SCRIPTS / "install_ccx.py")

# A unit cube of six tetrahedra, every element with a positive volume.
CUBE = """*HEADING
cube
*NODE
1, 0, 0, 0
2, 1, 0, 0
3, 1, 1, 0
4, 0, 1, 0
5, 0, 0, 1
6, 1, 0, 1
7, 1, 1, 1
8, 0, 1, 1
*ELEMENT, TYPE=C3D4, ELSET=MATERIAL
1, 1, 2, 3, 7
2, 1, 3, 4, 7
3, 1, 4, 8, 7
4, 1, 8, 5, 7
5, 1, 5, 6, 7
6, 1, 6, 2, 7
"""


def _cube(tmp_path: Path) -> Path:
    mesh = tmp_path / "cube.inp"
    mesh.write_text(CUBE)
    return mesh


def test_the_plugin_says_small_scale_wherever_it_is_read() -> None:
    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    first = manifest["description"].split(". ")[0]
    assert first.startswith("CalculiX for small local checks only")
    assert {"small-scale", "local-check"} <= set(manifest["keywords"])
    skill = (PLUGIN / "skills" / "calculix-small-check" / "SKILL.md").read_text(encoding="utf-8")
    assert "title: Run a Small Local Check With CalculiX" in skill
    assert "description: Use when a small finite-element model needs a quick solve" in skill
    fragment = (PLUGIN / "ai.iowarp.clio" / "prompt" / "capabilities.md").read_text("utf-8")
    assert fragment.rstrip().endswith(
        "CalculiX is a small-scale solver this agent can run locally, on one machine only. "
        "Larger studies go to `abaqus` through `slurm`."
    )


def test_the_environment_lives_in_the_user_cache_not_the_plugin(monkeypatch) -> None:
    monkeypatch.delenv("CLIO_CALCULIX_HOME", raising=False)
    assert not Path(ccx_env.env_dir()).is_relative_to(PLUGIN)
    assert "clio-calculix" in ccx_env.cache_dir()
    monkeypatch.setenv("CLIO_CALCULIX_HOME", "/somewhere/else")
    assert ccx_env.env_ccx().startswith("/somewhere/else")
    assert ccx_env.find_ccx("/no/such/ccx") == (None, "given path not found")


def test_the_estimate_follows_the_reference_runs() -> None:
    assert estimate.power_law(estimate.TIME_REFERENCE, 73_312) == pytest.approx(20.0)
    assert estimate.power_law(estimate.TIME_REFERENCE, 371_666) == pytest.approx(323.0)
    assert 20 < estimate.power_law(estimate.TIME_REFERENCE, 150_000) < 323


def test_a_small_linear_deck_is_a_small_check(tmp_path: Path) -> None:
    deck = tmp_path / "deck.inp"
    pull_deck.write_deck(str(_cube(tmp_path)), str(deck), young=1000.0, poisson=0.3)
    report = estimate.estimate(str(deck))
    assert report["nodes"] == 8 and report["elements"] == 6
    assert report["element_types"] == {"C3D4": 6}
    assert report["steps"] == [{"procedure": "Static", "nlgeom": False, "increments": None}]
    assert report["linear_static"] is True and report["large"] is False
    assert report["machine"]["cores"] >= 1
    assert "fine to run here" in report["recommendation"]


def test_a_large_deck_gets_a_recommendation_and_is_never_refused(tmp_path: Path, capsys) -> None:
    deck = tmp_path / "big.inp"
    with open(deck, "w") as handle:
        handle.write("*NODE\n")
        handle.writelines("%d, 0, 0, 0\n" % i for i in range(1, 600_001))
        handle.write("*ELEMENT, TYPE=C3D4\n1, 1, 2, 3, 4\n*STEP\n*STATIC\n*END STEP\n")
    assert estimate.main([str(deck)]) == 0, "an estimate never fails a deck for its size"
    report = json.loads(capsys.readouterr().out)
    assert report["nodes"] == 600_000 and report["large"] is True
    assert report["expected"]["seconds_one_core"] > 600
    assert "`abaqus` through `slurm`" in report["recommendation"]
    assert "can still run it here" in report["recommendation"]
    assert any("expected time" in why for why in report["why"])
    relaxed = estimate.estimate(str(deck), large_seconds=1e9, memory_fraction=1e9)
    assert relaxed["large"] is False, "both marks are parameters"


def test_a_nonlinear_step_is_outside_the_references(tmp_path: Path) -> None:
    deck = tmp_path / "nl.inp"
    deck.write_text(
        CUBE + "*MATERIAL, NAME=M\n*ELASTIC\n1000, 0.3\n*PLASTIC\n10, 0\n"
        "*STEP, NLGEOM, INC=100\n*STATIC\n*END STEP\n"
    )
    report = estimate.estimate(str(deck))
    assert report["linear_static"] is False and report["large"] is True
    assert "lower bound" in report["why"][-1] and "Plastic" in report["why"][-1]


def test_the_pull_deck_holds_one_face_and_moves_the_other(tmp_path: Path) -> None:
    fea_glb = _load("fea_glb", EXPORTER)
    deck = tmp_path / "deck.inp"
    report = pull_deck.write_deck(
        str(_cube(tmp_path)), str(deck), young=1000.0, poisson=0.3, axis="z", strain=0.02
    )
    assert report["held"]["nodes"] == 4 and report["pulled"]["nodes"] == 4
    assert report["pulled"]["displacement"] == pytest.approx(0.02)
    parsed = fea_glb.parse_deck(str(deck))
    setup, summary = fea_glb.load_case(parsed)
    np.testing.assert_allclose(setup, [1, 1, 1, 1, 2, 2, 2, 2])
    assert summary["loads"][0]["kind"] == "prescribed displacement"
    assert summary["materials"][0]["properties"]["Elastic"] == [[1000.0, 0.3]]
    assert summary["names_not_found"] == []


DAT = """
                        S T E P       1

 displacements (vx,vy,vz) for set NALL and time  0.1000000E+01

         1  0.000000E+00  0.000000E+00  0.000000E+00
         5  0.000000E+00  0.000000E+00  3.000000E-02
         7  0.000000E+00  4.000000E-02  3.000000E-02

 total force (fx,fy,fz) for set NFIX and time  0.1000000E+01

       -1.000000E+00  0.000000E+00 -2.000000E+01

 stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz) for set EALL and time  0.1000000E+01

         1   1  0.000000E+00  0.000000E+00  1.000000E+01  0.000000E+00  0.000000E+00  0.000000E+00
         2   1  0.000000E+00  0.000000E+00  2.000000E+01  0.000000E+00  0.000000E+00  0.000000E+00
         3   1  0.000000E+00  0.000000E+00  0.000000E+00  5.000000E+00  0.000000E+00  0.000000E+00
         4   1  1.000000E+01  1.000000E+01  1.000000E+01  0.000000E+00  0.000000E+00  0.000000E+00
         5   1  0.000000E+00  0.000000E+00  3.000000E+01  0.000000E+00  0.000000E+00  0.000000E+00
         5   2  0.000000E+00  0.000000E+00  5.000000E+01  0.000000E+00  0.000000E+00  0.000000E+00
"""


def test_the_dat_reader_gives_von_mises_per_element_through_the_exporter(tmp_path: Path) -> None:
    fea_glb = _load("fea_glb", EXPORTER)
    deck = tmp_path / "deck.inp"
    pull_deck.write_deck(str(_cube(tmp_path)), str(deck), young=1000.0, poisson=0.3, axis="z")
    (tmp_path / "deck.dat").write_text(DAT)
    out = tmp_path / "stress.glb"
    meta = ccx_to_glb.export(str(deck), str(tmp_path / "deck.dat"), str(out), str(EXPORTER))
    mesh, fields, back = fea_glb.read_glb(str(out))
    by_name = {f.name: f for f in fields}
    assert mesh.topology == "cells"
    assert sorted(by_name) == ["SETUP", "S_MISES", "U_MAG", "X", "Y", "Z"]
    assert by_name["S_MISES"].location == "cell"
    # uniaxial 10 and 20; pure shear 5 -> 5*sqrt(3); hydrostatic -> 0; two points average to 40;
    # element 6 was not printed.
    np.testing.assert_allclose(
        by_name["S_MISES"].values[0], [10, 20, 5 * np.sqrt(3), 0, 40, 0], atol=1e-5
    )
    np.testing.assert_allclose(by_name["U_MAG"].values[0], [0, 0, 0, 0, 0.03, 0, 0.05, 0], atol=1e-7)
    results = back["results"]
    assert results["elements_without_stress"] == 1 and results["s_mises_element_max"] == 40
    assert results["total_reaction_force"] == {"NFIX": [-1.0, 0.0, -20.0]}
    assert meta["setup"]["held_nodes"] == 4

    surface = tmp_path / "surface.glb"
    ccx_to_glb.export(str(deck), str(tmp_path / "deck.dat"), str(surface), str(EXPORTER), True)
    surface_mesh, surface_fields, _ = fea_glb.read_glb(str(surface))
    stress = {f.name: f for f in surface_fields}["S_MISES"]
    assert surface_mesh.topology == "surface" and stress.location == "node"
    assert stress.values[0][0] == pytest.approx((10 + 20 + 5 * np.sqrt(3) + 0 + 40) / 5)


def test_a_missing_solver_is_reported(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CLIO_CALCULIX_HOME", str(tmp_path / "empty"))
    monkeypatch.setenv("PATH", str(tmp_path))
    report = run_ccx.run(str(_cube(tmp_path)))
    assert report["ran"] is False and "install_ccx.py" in report["detail"]
    assert install_ccx.main(["--check"]) == 0


def test_a_real_solve_of_the_cube(tmp_path: Path) -> None:
    ccx, _ = ccx_env.find_ccx(os.environ.get("CLIO_TEST_CCX"))
    if ccx is None:
        pytest.skip("no ccx on this machine (install_ccx.py installs one)")
    fea_glb = _load("fea_glb", EXPORTER)
    deck = tmp_path / "deck.inp"
    pull_deck.write_deck(str(_cube(tmp_path)), str(deck), young=1000.0, poisson=0.0, axis="z")
    report = run_ccx.run(str(deck), ccx=ccx)
    assert report["completed"] is True and report["errors"] == [], report["log_tail"]
    out = tmp_path / "stress.glb"
    meta = ccx_to_glb.export(str(deck), report["files"]["dat"], str(out), str(EXPORTER))
    # 1% strain at E = 1000 with no Poisson contraction: a uniform 10 everywhere.
    stress = {f.name: f for f in fea_glb.read_glb(str(out))[1]}["S_MISES"]
    np.testing.assert_allclose(stress.values[0], 10.0, rtol=1e-4)
    assert meta["results"]["total_reaction_force"]["NFIX"][2] == pytest.approx(-10.0, rel=1e-4)
