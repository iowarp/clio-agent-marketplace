"""ct-volumes: the label volume, reading, pore statistics and recipes on generated blocks."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("nrrd")
pytest.importorskip("scipy")
pytest.importorskip("skimage")

PLUGIN = Path(__file__).resolve().parents[1]
SKILLS = PLUGIN / "skills"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


label_volume = _load("label_volume", SKILLS / "read-ct-volume" / "scripts" / "label_volume.py")
ct_volume = _load("ct_volume", SKILLS / "read-ct-volume" / "scripts" / "ct_volume.py")
pore_statistics = _load(
    "pore_statistics", SKILLS / "pore-statistics" / "scripts" / "pore_statistics.py"
)
run_recipe = _load("run_recipe", SKILLS / "run-many-scans" / "scripts" / "run_recipe.py")
make_block = _load("make_block", PLUGIN / "tests" / "make_block.py")

SPACING = 0.02


@pytest.fixture(scope="module")
def block(tmp_path_factory):
    folder = tmp_path_factory.mktemp("block")
    truth = make_block.write_block(folder, 64, 1, SPACING)
    return folder, truth


# ------------------------------------------------------------ label volume


def test_the_label_volume_is_the_agreed_file(tmp_path: Path) -> None:
    import nrrd

    labels = np.zeros((5, 6, 7), dtype=np.int64)
    labels[1, 2, 3] = 1
    labels[4, 5, 6] = 2
    path = tmp_path / "labels.nrrd"
    label_volume.write_label_volume(
        path, labels, (0.1, 0.2, 0.3), (1.0, 2.0, 3.0), {0: "ignored", 1: "void", 2: "material"}
    )
    data, header = nrrd.read(str(path))  # pynrrd's default index order
    assert data.dtype == np.uint8 and data.shape == (5, 6, 7)
    assert data[1, 2, 3] == 1 and data[4, 5, 6] == 2, "indexed x, y, z"
    assert header["space dimension"] == 3
    np.testing.assert_allclose(header["space directions"], np.diag([0.1, 0.2, 0.3]))
    np.testing.assert_allclose(header["space origin"], [1.0, 2.0, 3.0])
    assert list(header["space units"]) == ["mm", "mm", "mm"]
    assert json.loads(header["segments"]) == {"1": "void", "2": "material"}
    text = path.read_bytes().split(b"\n\n", 1)[0].decode()
    assert 'segments:={"1": "void", "2": "material"}' in text
    assert "space dimension: 3" in text

    back = label_volume.read_label_volume(path)
    assert back.segments == {1: "void", 2: "material"}
    assert back.spacing == pytest.approx((0.1, 0.2, 0.3)) and back.origin == (1.0, 2.0, 3.0)
    assert back.value_of("Void") == 1 and back.value_of("crack") is None
    assert label_volume.describe(path)["is_label_volume"] is True


def test_more_than_255_labels_are_uint16_and_a_plain_nrrd_is_not_a_label_volume(tmp_path) -> None:
    labels = np.zeros((4, 4, 4), dtype=np.int32)
    labels[0, 0, 0] = 300
    label_volume.write_label_volume(tmp_path / "many.nrrd", labels, (1, 1, 1), segments={300: "a"})
    assert label_volume.read_label_volume(tmp_path / "many.nrrd").data.dtype == np.uint16
    label_volume.write_volume(tmp_path / "grey.nrrd", labels.astype(np.uint16), (1, 1, 1))
    with pytest.raises(ValueError, match="segments"):
        label_volume.read_label_volume(tmp_path / "grey.nrrd")


def test_the_generator_is_deterministic_and_its_threshold_gives_the_mask(block) -> None:
    folder, truth = block
    grey, labels, again = make_block.make_block(64, 1, SPACING)
    assert again["pores"] == truth["pores"]
    np.testing.assert_array_equal(label_volume.read_volume(folder / "grey.nrrd").data, grey)
    assert grey.dtype == np.uint16
    np.testing.assert_array_equal(grey < truth["threshold"], labels != 2)
    assert truth["outside_voxels"] > 0 and truth["pore_count"] >= 8
    assert not labels[0].any() and not labels[:, :, -1].any(), "an air margin surrounds the part"


# ------------------------------------------------------------------ reading


def _write_stack(folder: Path, volume_xyz, suffix: str) -> None:
    import tifffile
    from PIL import Image

    folder.mkdir()
    for z in range(volume_xyz.shape[2]):
        plane = volume_xyz[:, :, z].T  # rows are y, columns are x
        path = folder / f"slice_{z}{suffix}"  # 2 sorts before 10 only by number
        if suffix == ".tif":
            tifffile.imwrite(path, plane, resolution=(500.0, 500.0), resolutionunit="CENTIMETER")
        else:
            Image.fromarray(plane).save(path)


def test_info_reads_headers_only_for_each_source(tmp_path: Path, block) -> None:
    pytest.importorskip("tifffile")
    h5py = pytest.importorskip("h5py")
    folder, _ = block
    grey = label_volume.read_volume(folder / "grey.nrrd").data[:12, :10, :11]
    _write_stack(tmp_path / "stack", grey, ".tif")
    facts = ct_volume.info(str(tmp_path / "stack"))
    assert facts["size_voxels"] == [12, 10, 11] and facts["bits"] == 16
    assert facts["in_memory"]["bytes"] == 12 * 10 * 11 * 2
    assert facts["pixel_size_mm"] == pytest.approx([0.02, 0.02])
    assert facts["slice_spacing_mm"] is None and facts["voxel_size_known"] is False
    assert (facts["first_slice"], facts["last_slice"]) == ("slice_0.tif", "slice_10.tif")

    nrrd_facts = ct_volume.info(str(folder / "grey.nrrd"))
    assert nrrd_facts["size_voxels"] == [64, 64, 64] and nrrd_facts["voxel_size_known"]
    assert nrrd_facts["spacing_mm"] == pytest.approx([SPACING] * 3)

    with h5py.File(tmp_path / "scan.h5", "w") as handle:
        handle.create_dataset("entry/data", data=np.transpose(grey, (2, 1, 0)), chunks=True)
    h5_facts = ct_volume.info(str(tmp_path / "scan.h5"))
    assert h5_facts["volumes"][0]["shape"] == [11, 10, 12]
    source = ct_volume.open_source(str(tmp_path / "scan.h5"))
    assert source.shape == (12, 10, 11)
    np.testing.assert_array_equal(source.plane(3), grey[:, :, 3])


def test_crop_and_downsample_are_recorded_in_the_header(tmp_path: Path, block, capsys) -> None:
    folder, _ = block
    out = tmp_path / "small.nrrd"
    assert (
        ct_volume.main(
            ["convert", str(folder / "grey.nrrd"), "-o", str(out)]
            + ["--crop", "8:56,8:56,:", "--downsample", "2"]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["size_voxels"] == [24, 24, 32] and report["downsample"] == 2
    small = label_volume.read_volume(out)
    assert small.spacing == pytest.approx((0.04, 0.04, 0.04))
    assert small.origin == pytest.approx((8.5 * SPACING, 8.5 * SPACING, 0.5 * SPACING))
    assert small.header["downsample"] == "2" and small.header["downsample_method"] == "mean"
    assert json.loads(small.header["crop"]) == [[8, 56], [8, 56], [0, 64]]
    grey = label_volume.read_volume(folder / "grey.nrrd").data
    expected = grey[8:10, 8:10, 0:2].astype(float).mean()
    assert small.data[0, 0, 0] == pytest.approx(expected, abs=0.51)
    assert ct_volume.info(str(out))["downsample"] == "2"


def test_a_label_stack_becomes_the_label_volume(tmp_path: Path, block, capsys) -> None:
    pytest.importorskip("PIL")
    folder, truth = block
    labels = label_volume.read_label_volume(folder / "truth.nrrd").data
    shown = np.where(labels == 1, 255, 0).astype(np.uint8)  # a segmented stack: pores white
    _write_stack(tmp_path / "segmented", shown, ".png")
    out = tmp_path / "labels.nrrd"
    code = ct_volume.main(
        ["labels", str(tmp_path / "segmented"), "-o", str(out), "--names", "255=void"]
        + ["--spacing", "0.02", "0.02", "0.02"]
    )
    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["values"] == {"0": int((shown == 0).sum()), "255": truth["void_voxels"]}
    assert report["unnamed_values"] == []
    volume = label_volume.read_label_volume(out)
    assert volume.segments == {255: "void"}
    np.testing.assert_array_equal(volume.data == 255, labels == 1)

    assert ct_volume.main(["labels", str(tmp_path / "segmented"), "-o", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["unnamed_values"] == [255]


# --------------------------------------------------------------- statistics


def test_statistics_match_the_known_pores(tmp_path: Path, block) -> None:
    folder, truth = block
    summary = pore_statistics.run(str(folder / "truth.nrrd"), str(tmp_path / "out"))
    assert summary["void_fraction"] == pytest.approx(truth["void_fraction"])
    assert summary["pore_count"] == truth["pore_count"]
    assert summary["outside_void_voxels"] == 0
    assert summary["material_volume_mm3"] == pytest.approx(truth["material_volume_mm3"])
    rows = list(_rows(tmp_path / "out" / "pores.csv"))
    assert len(rows) == truth["pore_count"]
    for row in rows:
        centre = np.array([row["x_mm"], row["y_mm"], row["z_mm"]])
        nearest = min(truth["pores"], key=lambda p: np.linalg.norm(centre - p["centre_mm"]))
        assert np.linalg.norm(centre - nearest["centre_mm"]) < SPACING
        assert row["equivalent_diameter_mm"] == pytest.approx(nearest["diameter_mm"], rel=0.12)
        assert 0.85 < row["sphericity"] < 1.1
        assert row["distance_to_surface_mm"] >= 2 * SPACING
        assert row["nearest_neighbour_mm"] > 0
    assert summary["clustering"]["index"] > 0
    pq = pytest.importorskip("pyarrow.parquet")
    table = pq.read_table(tmp_path / "out" / "pores.parquet")
    assert table.num_rows == len(rows) and table.column_names == list(pore_statistics.COLUMNS)
    for path in summary["outputs"]["charts"].values():
        spec = json.loads(Path(path).read_text())
        assert spec["data"] == {"name": "source"}
        for channel in spec["encoding"].values():
            fields = channel if isinstance(channel, list) else [channel]
            assert all(f.get("field", "pore") in pore_statistics.COLUMNS for f in fields)


def _rows(path: Path):
    import csv

    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            yield {k: float(v) for k, v in row.items()}


def test_the_air_around_the_part_is_not_porosity(tmp_path: Path, block) -> None:
    """A threshold marks pores and outside air alike; only closed pores count."""

    folder, truth = block
    grey = label_volume.read_volume(folder / "grey.nrrd")
    dark = grey.data < truth["threshold"]
    assert int(dark.sum()) == truth["dark_voxels_at_threshold"] > truth["void_voxels"]
    path = tmp_path / "threshold.nrrd"
    label_volume.write_label_volume(path, dark.astype(np.uint8), grey.spacing, segments={1: "void"})
    summary = pore_statistics.run(
        str(path), str(tmp_path / "out"), grey_path=str(folder / "grey.nrrd"), threshold=24000
    )
    assert summary["material_is"] == "every voxel that is not 'void'"
    assert summary["closed_pore_voxels"] == truth["void_voxels"]
    assert summary["outside_void_voxels"] == truth["outside_voxels"]
    assert summary["void_fraction"] == pytest.approx(truth["void_fraction"])
    sensitivity = summary["threshold_sensitivity"]
    assert [row["threshold"] for row in sensitivity["at"]] == pytest.approx(
        [24000 - sensitivity["step"], 24000, 24000 + sensitivity["step"]]
    )
    assert sensitivity["step_from"].startswith("5%")
    assert all(row["pore_count"] == truth["pore_count"] for row in sensitivity["at"])


def test_a_pore_open_to_the_air_is_reported_outside_until_the_surface_is_closed() -> None:
    void = np.zeros((24, 24, 24), dtype=bool)
    void[:3], void[-3:], void[:, :3], void[:, -3:], void[:, :, :3], void[:, :, -3:] = (True,) * 6
    void[10:14, 10:14, 10:14] = True  # closed
    void[3:8, 11:13, 11:13] = True  # a notch open to the air on one face
    _, summary = pore_statistics.measure_pores(void, (1, 1, 1))
    assert summary["pore_count"] == 1 and summary["closed_pore_voxels"] == 64
    _, closed = pore_statistics.measure_pores(void, (1, 1, 1), close_surface=2)
    # Closing bridges the notch's mouth; the layer of voxels at the mouth itself stays outside.
    assert closed["pore_count"] == 2 and closed["closed_pore_voxels"] == 64 + 16


def test_the_depth_of_a_pore_is_found_near_it_and_is_exact() -> None:
    void = np.zeros((80, 80, 80), dtype=bool)
    void[:4], void[-4:], void[:, :4], void[:, -4:], void[:, :, :4], void[:, :, -4:] = (True,) * 6
    void[8:11, 40:43, 40:43] = True  # four voxels of metal between it and the air
    void[38:42, 38:42, 38:42] = True  # deeper than the first neighbourhood searched
    rows, summary = pore_statistics.measure_pores(void, (0.5, 0.5, 0.5))
    depths = sorted(row["distance_to_surface_mm"] for row in rows)
    assert depths == [2.5, 17.5] and summary["distance_to_surface_note"] is None
    assert [row["voxels"] for row in rows] == [27, 64]
    assert rows[1]["x_mm"] == pytest.approx(39.5 * 0.5)


def test_a_part_that_fills_the_scan_has_no_surface_to_measure_to() -> None:
    void = np.zeros((20, 20, 20), dtype=bool)
    void[8:10, 8:10, 8:10] = True
    rows, summary = pore_statistics.measure_pores(void, (1, 1, 1))
    assert rows[0]["distance_to_surface_mm"] is None and rows[0]["voxels"] == 8
    assert "not in it" in summary["distance_to_surface_note"]
    assert summary["distance_to_surface_mm"] is None


def test_a_missing_void_segment_names_the_segments_that_exist(tmp_path: Path) -> None:
    labels = np.ones((4, 4, 4), dtype=np.uint8)
    label_volume.write_label_volume(tmp_path / "l.nrrd", labels, (1, 1, 1), segments={1: "pores"})
    with pytest.raises(ValueError, match="pores"):
        pore_statistics.run(str(tmp_path / "l.nrrd"), str(tmp_path / "out"))
    summary = pore_statistics.run(
        str(tmp_path / "l.nrrd"), str(tmp_path / "out"), void_name="pores"
    )
    assert summary["pore_count"] == 0 and summary["void_fraction"] is None


# ------------------------------------------------------------------ recipes


def test_a_recipe_accepted_on_one_block_runs_on_others(tmp_path: Path, block, capsys) -> None:
    folder, truth = block
    recipe = tmp_path / "recipe.json"
    code = run_recipe.main(
        ["new", "--threshold", str(truth["threshold"]), "--accepted-on", str(folder / "grey.nrrd")]
        + ["-o", str(recipe)]
    )
    assert code == 0
    capsys.readouterr()
    truths, scans = {}, []
    for seed in (2, 3, 4, 5):
        scan_dir = tmp_path / f"scan{seed}"
        truths[seed] = make_block.write_block(scan_dir, 48, seed, SPACING)
        (scan_dir / "grey.nrrd").rename(tmp_path / f"scan{seed}.nrrd")
        scans.append(str(tmp_path / f"scan{seed}.nrrd"))
    odd = tmp_path / "scan9"
    truths[9] = make_block.write_block(odd, 48, 9, SPACING, pores=40)
    (odd / "grey.nrrd").rename(tmp_path / "scan9.nrrd")
    scans.append(str(tmp_path / "scan9.nrrd"))
    result = run_recipe.apply(str(recipe), scans, str(tmp_path / "runs"))
    assert result["finished"] == 5 and result["not_finished"] == []
    for row, seed in zip(result["scans"], (2, 3, 4, 5, 9)):
        assert row["void_fraction"] == pytest.approx(truths[seed]["void_fraction"])
        assert row["pore_count"] == truths[seed]["pore_count"]
        labels = label_volume.read_label_volume(row["labels"])
        mask = label_volume.read_label_volume(tmp_path / f"scan{seed}" / "truth.nrrd").data
        np.testing.assert_array_equal(labels.data == 1, mask != 2)
        assert json.loads(Path(row["summary"]).read_text())["threshold_sensitivity"]
    apart = {entry["scan"]: entry["why"] for entry in result["stand_apart"]}
    assert "pore_count" in [why["quantity"] for why in apart[scans[-1]]]
    assert len(apart) < len(scans)
    assert (tmp_path / "runs" / "scans.csv").read_text().count("\n") == 6


def test_a_slicer_script_recipe_waits_for_the_engine_then_measures(tmp_path: Path, block) -> None:
    folder, truth = block
    recipe = run_recipe.new_recipe(truth["threshold"], "accepted.nrrd")
    recipe["steps"][1] = {"step": "slicer_script", "code": "result = 'segmented'\n"}
    path = tmp_path / "recipe.json"
    path.write_text(json.dumps(recipe))
    scan = str(folder / "grey.nrrd")
    first = run_recipe.apply(str(path), [scan], str(tmp_path / "runs"))
    row = first["scans"][0]
    assert row["status"] == "waiting for the Slicer engine" and first["not_finished"] == [scan]
    assert Path(row["script"]).read_text() == "result = 'segmented'\n"

    # A runner stands in for the engine: it writes the label volume the script would export.
    runner = tmp_path / "runner.py"
    runner.write_text(
        "import shutil, sys\nshutil.copy(%r, sys.argv[3])\n" % str(folder / "truth.nrrd")
    )
    command = "%s %s {scan} {script} {labels}" % (sys.executable, runner)
    second = run_recipe.apply(str(path), [scan], str(tmp_path / "runs"), command)
    assert second["scans"][0]["status"] == "done"
    assert second["scans"][0]["void_fraction"] == pytest.approx(truth["void_fraction"])

    recipe["steps"].append({"step": "threshold", "threshold": 1})
    path.write_text(json.dumps(recipe))
    with pytest.raises(ValueError, match="one threshold or slicer_script"):
        run_recipe.load_recipe(str(path))
