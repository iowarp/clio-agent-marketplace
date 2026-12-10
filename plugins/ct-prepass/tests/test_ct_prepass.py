"""ct-prepass: histogram, threshold, components, the label volume and the slice-view store."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
nrrd = pytest.importorskip("nrrd")
pytest.importorskip("scipy")
xr = pytest.importorskip("xarray")
pytest.importorskip("zarr")

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "skills" / "ct-first-look" / "scripts" / "ct_prepass.py"
SPACING = (0.02, 0.03, 0.05)


def _load():
    spec = importlib.util.spec_from_file_location("ct_prepass", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["ct_prepass"] = module
    spec.loader.exec_module(module)
    return module


prepass = _load()


def _block(tmp_path: Path, shape=(24, 20, 16)) -> tuple[Path, np.ndarray]:
    """Bright material with two dark pores and a dark slab of air on one side."""

    rng = np.random.default_rng(3)
    void = np.zeros(shape, dtype=bool)
    void[:3] = True  # air, touching the edge
    void[8:11, 8:11, 4:7] = True  # 27 voxels
    void[16:18, 4:6, 10:12] = True  # 8 voxels
    grey = np.where(void, 8000, 40000) + rng.normal(0, 500, shape)
    path = tmp_path / "grey.nrrd"
    nrrd.write(
        str(path),
        grey.astype(np.uint16),
        {
            "space dimension": 3,
            "space directions": np.diag(SPACING),
            "space origin": np.asarray([1.0, 2.0, 3.0]),
            "space units": ["mm", "mm", "mm"],
        },
    )
    return path, void


def _run(tmp_path: Path, *extra: str) -> dict:
    path, _ = _block(tmp_path)
    out = tmp_path / "out"
    assert prepass.main([str(path), "--out", str(out), *extra]) == 0
    return json.loads((out / "summary.json").read_text())


def test_the_plugin_says_small_scale_first() -> None:
    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["description"] == (
        "A quick first look at a CT volume in Python, for small volumes or a rough answer. "
        "Work a person must see and correct goes to 3D Slicer."
    )
    assert manifest["extensions"]["ai.iowarp.clio"]["requires"] == ["ct-volumes", "shell"]
    skill = (PLUGIN / "skills" / "ct-first-look" / "SKILL.md").read_text(encoding="utf-8")
    described = next(line for line in skill.splitlines() if line.startswith("description:"))
    assert "small-scale" in described.split(". ")[0]
    fragment = (PLUGIN / "ai.iowarp.clio" / "prompt" / "capabilities.md").read_text("utf-8")
    assert "small-scale" in fragment.split("---")[-1].split(". ")[0]


def test_otsu_separates_two_populations(tmp_path: Path) -> None:
    summary = _run(tmp_path)
    threshold = summary["threshold"]
    assert threshold["origin"].startswith("Otsu")
    assert 10000 < threshold["used"] < 38000
    assert summary["void"]["voxels"] == 3 * 20 * 16 + 27 + 8
    assert summary["void"]["components"] == 3
    assert summary["void"]["components_touching_the_edge"] == 1


def test_a_stated_threshold_is_used_and_said(tmp_path: Path) -> None:
    summary = _run(tmp_path, "--threshold", "24000", "--min-voxels", "10")
    assert summary["threshold"]["used"] == 24000 and summary["threshold"]["origin"] == "given"
    assert summary["void"]["components"] == 2, "the 8-voxel pore is under --min-voxels"
    bright = _run(tmp_path, "--threshold", "24000", "--void-is", "bright")
    assert bright["void"]["voxels"] == 24 * 20 * 16 - (3 * 20 * 16 + 27 + 8)


def test_the_label_volume_is_the_shared_one(tmp_path: Path) -> None:
    summary = _run(tmp_path)
    _, void = _block(tmp_path)
    labels, header = nrrd.read(summary["files"]["labels"])
    assert labels.dtype == np.uint8 and labels.shape == void.shape
    np.testing.assert_array_equal(labels.astype(bool), void)
    assert json.loads(header["segments"]) == {"1": "void"}
    assert header["space dimension"] == 3
    np.testing.assert_allclose(header["space directions"], np.diag(SPACING))
    np.testing.assert_allclose(header["space origin"], [1.0, 2.0, 3.0])
    assert list(header["space units"]) == ["mm", "mm", "mm"]
    # and ct-volumes' own reader takes it
    reader = PLUGIN.parent / "ct-volumes" / "skills" / "read-ct-volume" / "scripts"
    spec = importlib.util.spec_from_file_location("label_volume", reader / "label_volume.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["label_volume"] = module
    spec.loader.exec_module(module)
    volume = module.read_label_volume(summary["files"]["labels"])
    assert volume.segments == {1: "void"} and volume.value_of("void") == 1


def test_the_tables(tmp_path: Path) -> None:
    summary = _run(tmp_path)
    with open(summary["files"]["histogram"]) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 256 and sum(int(r["voxels"]) for r in rows) == 24 * 20 * 16
    with open(summary["files"]["components"]) as handle:
        parts = list(csv.DictReader(handle))
    assert [int(p["voxels"]) for p in parts] == [960, 27, 8]
    pore = parts[1]
    assert float(pore["volume_mm3"]) == pytest.approx(27 * 0.02 * 0.03 * 0.05)
    assert float(pore["centre_x_mm"]) == pytest.approx(1.0 + 9 * 0.02)
    assert float(pore["centre_z_mm"]) == pytest.approx(3.0 + 5 * 0.05)


def _open(path: str):
    from zarr.storage import ZipStore

    return xr.open_zarr(ZipStore(path, mode="r"), consolidated=False)


def test_the_store_opens_the_way_the_slice_view_opens_it(tmp_path: Path) -> None:
    summary = _run(tmp_path)
    view = summary["view"]
    assert view["path"].endswith(".zarr.zip") and view["downsample_factor"] == 1
    dataset = _open(view["path"])
    assert set(dataset.data_vars) == {"intensity", "labels"}
    assert dataset["intensity"].dims == ("z", "y", "x") == dataset["labels"].dims
    assert dict(dataset.sizes) == {"z": 16, "y": 20, "x": 24}
    np.testing.assert_allclose(dataset["z"].values, 3.0 + 0.05 * np.arange(16))
    np.testing.assert_allclose(dataset["x"].values, 1.0 + 0.02 * np.arange(24))
    assert dataset["labels"].dtype.kind in "iu"
    _, void = _block(tmp_path)
    np.testing.assert_array_equal(dataset["labels"].values.astype(bool), void.transpose(2, 1, 0))
    # one slice by the nearest coordinate, as a slider on z asks for it
    plane = dataset["intensity"].sel(z=view["slider"]["start"], method="nearest")
    assert plane.shape == (20, 24)
    slider = view["slider"]
    assert slider["field"] == "z" and slider["step"] == pytest.approx(0.05)
    assert slider["min"] == pytest.approx(3.0) and slider["max"] == pytest.approx(3.75)
    import zipfile

    names = zipfile.ZipFile(view["path"]).namelist()
    assert len(names) == len(set(names)), "no entry is stored twice"


def test_a_slice_over_the_limit_is_downsampled_and_the_factor_said(tmp_path: Path) -> None:
    summary = _run(tmp_path, "--max-plane-cells", "150")
    view = summary["view"]
    assert view["downsample_factor"] == 2
    assert view["shape_zyx"] == [8, 10, 12] and 10 * 12 <= 150
    assert view["why_downsampled"] == ["one slice is over 150 cells"]
    assert "2 x 2 x 2" in view["note"]
    dataset = _open(view["path"])
    np.testing.assert_allclose(dataset["z"].values[:2], [3.025, 3.125])
    assert view["slider"]["step"] == pytest.approx(0.1)
    # any-void: the 8-voxel pore survives as one view voxel
    assert int(dataset["labels"].sel(z=3.525, y=2.135, x=1.33, method="nearest")) == 1
    # the label volume and the counts stay at full resolution
    assert nrrd.read(summary["files"]["labels"])[0].shape == (24, 20, 16)


def test_a_file_over_the_limit_raises_the_factor(tmp_path: Path) -> None:
    summary = _run(tmp_path, "--max-store-mib", "0.004")
    view = summary["view"]
    assert view["downsample_factor"] > 1
    assert any("file was over" in why for why in view["why_downsampled"])


def test_an_unreadable_volume_is_an_error_not_a_trace(tmp_path: Path, capsys) -> None:
    assert prepass.main([str(tmp_path / "missing.nrrd"), "--out", str(tmp_path / "o")]) == 2
    assert "error" in json.loads(capsys.readouterr().out)


def test_the_worked_surface_matches_the_store() -> None:
    skill = (PLUGIN / "skills" / "ct-first-look" / "SKILL.md").read_text(encoding="utf-8")
    blocks = [b.split("```")[0] for b in skill.split("```json")[1:]]
    components = {c["id"]: c for c in json.loads(blocks[0])}
    viewport, slider = components["slice"], components["z"]
    assert viewport["component"] == "clio.raster-viewport.v1"
    assert viewport["variable"] == "intensity" and viewport["overlay"]["variable"] == "labels"
    assert 0 <= viewport["overlay"]["opacity"] <= 1
    assert viewport["selectionField"] == "z"
    assert slider["component"] == "clio.slider.v1"
    assert slider["value"]["path"] == viewport["selection"]["path"] == "/slice/z"
    model = json.loads(blocks[1])
    assert isinstance(model["slice"]["z"], float)
