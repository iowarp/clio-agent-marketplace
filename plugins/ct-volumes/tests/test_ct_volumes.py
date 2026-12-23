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
pore_candidates = _load(
    "pore_candidates", SKILLS / "segment-ct-volume" / "scripts" / "pore_candidates.py"
)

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


def test_info_reports_the_scanners_record_beside_the_slices(tmp_path: Path) -> None:
    """A slice export's voxel size is in a text file next to it, often without a unit."""

    tifffile = pytest.importorskip("tifffile")
    stack = tmp_path / "scan"
    stack.mkdir()
    for index in range(3):
        tifffile.imwrite(stack / f"{index + 1:04d}.tiff", np.zeros((6, 5), np.uint16))
    (stack / "Header.txt").write_text(
        "[Det Assembly Info]\n\tOptical Magnification = 4.021800\n[Image Info]\n"
        "\tImage Width = 5\n\tPixel Size = 5.034986\n\tVoltage = 140.000000\n",
        encoding="utf-8",
    )
    (stack / "notes.txt").write_text("Voxel size (um): 12.5\n", encoding="utf-8")

    facts = ct_volume.info(str(stack))

    assert facts["size_voxels"] == [5, 6, 3]
    assert facts["voxel_size_known"] is False  # the number is reported, never assumed
    by_file = {entry["file"]: entry for entry in facts["sidecar"]}
    header = by_file["Header.txt"]
    assert header["values"]["Pixel Size"] == "5.034986"
    assert header["values"]["Optical Magnification"] == "4.021800"
    assert header["size_values"] == {"Pixel Size": "5.034986"}
    assert header["units_stated"] is False
    assert by_file["notes.txt"]["units_stated"] is True


def test_info_has_no_sidecar_entry_when_nothing_is_beside_the_slices(
    tmp_path: Path,
) -> None:
    tifffile = pytest.importorskip("tifffile")
    stack = tmp_path / "bare"
    stack.mkdir()
    tifffile.imwrite(stack / "0001.tiff", np.zeros((4, 4), np.uint8))
    assert "sidecar" not in ct_volume.info(str(stack))


def test_pore_candidates_finds_the_known_pores_without_being_given_a_threshold(
    tmp_path: Path, block, capsys
) -> None:
    pytest.importorskip("PIL")
    folder, truth = block
    out = tmp_path / "candidates"
    assert (
        pore_candidates.main(
            [
                str(folder / "grey.nrrd"),
                "--out",
                str(out),
                "--ladder",
                "5,8",
                "--write-labels",
                "5",
            ]
        )
        == 0
    )
    capsys.readouterr()
    found = json.loads((out / "candidates.json").read_text(encoding="utf-8"))
    # The noise is measured from the scan, and the cut-offs are multiples of it.
    assert 0 < found["noise_sigma_of_drop"] < 0.1
    five, eight = found["cutoffs"]
    assert five["cutoff_in_noise"] == 5 and five["drop_percent"] < eight["drop_percent"]
    objects = sum(row["dark_objects"] for row in five["by_size"]) + five["objects_under_8_voxels"]
    voxels = sum(row["void_voxels"] for row in five["by_size"])
    assert objects == truth["pore_count"]
    assert abs(voxels - truth["void_voxels"]) <= 0.01 * truth["void_voxels"]
    # A deep pore is not swollen by a low cut-off: both cut-offs draw the same pores.
    assert sum(row["void_voxels"] for row in eight["by_size"]) == pytest.approx(voxels, rel=0.01)
    # Noise makes no bright object eight widths deep, so every candidate there is real.
    assert all(row["bright_objects"] == 0 for row in eight["by_size"])
    assert all(row["estimated_real"] == row["dark_objects"] for row in eight["by_size"])
    # A picture sheet at pore scale, and the pack's label volume with both segments.
    assert (out / five["sheet"]).stat().st_size > 1000
    labels = label_volume.read_label_volume(five["labels"])
    assert labels.segments == {1: "void", 2: "material"}
    assert int((labels.data == 1).sum()) == five["labels_void_voxels"]
    reference = label_volume.read_label_volume(folder / "truth.nrrd")
    agree = (labels.data == 1) & (reference.data == reference.value_of("void"))
    assert agree.sum() >= 0.99 * truth["void_voxels"]


def test_pore_candidates_keeps_the_smallest_class_and_says_how_much_of_it_is_noise(
    tmp_path: Path, capsys
) -> None:
    """Faint pores of a few voxels in a noisy volume: reported with an estimate, not dropped."""
    pytest.importorskip("PIL")
    rng = np.random.default_rng(3)
    size = 72
    grey = np.full((size, size, size), 20000.0)
    centres = [(x, y, z) for x in (18, 36, 54) for y in (18, 36, 54) for z in (18, 36, 54)]
    for x, y, z in centres:  # 27 pores of 2 x 2 x 3 = 12 voxels, 30 % darker
        grey[x : x + 2, y : y + 2, z : z + 3] *= 0.7
    grey += rng.normal(0, 1200, grey.shape)  # noise of 6 % of the level
    grey[:4] = grey[-4:] = 0
    grey[:, :4] = grey[:, -4:] = 0
    grey[:, :, :4] = grey[:, :, -4:] = 0
    source = tmp_path / "faint.nrrd"
    label_volume.write_volume(source, grey.clip(0, 65535).astype(np.uint16), (0.005,) * 3)
    out = tmp_path / "out"
    assert pore_candidates.main([str(source), "--out", str(out), "--ladder", "3,5"]) == 0
    capsys.readouterr()
    found = json.loads((out / "candidates.json").read_text(encoding="utf-8"))
    loose, strict = found["cutoffs"]
    assert strict["by_size"][0]["size_class_voxels"] == "8 to 26"

    def total(cutoff: dict, key: str) -> int:
        return sum(row[key] for row in cutoff["by_size"])

    # Five noise widths: every one of the 27 pores, most in the smallest class, none of it noise.
    assert total(strict, "dark_objects") == 27 and strict["objects_under_8_voxels"] == 0
    assert strict["by_size"][0]["dark_objects"] >= 20
    assert total(strict, "bright_objects") == 0
    assert total(strict, "estimated_real") == 27
    # Three noise widths marks more, and the bright count says most of the extra is noise.
    assert total(loose, "dark_objects") > 27
    assert total(loose, "bright_objects") >= 10
    assert total(loose, "estimated_real") < total(loose, "dark_objects")


def test_export_pore_blocks_finds_planted_pores_and_writes_blocks_the_mesher_reads(
    tmp_path: Path,
) -> None:
    """The script CLIO captured: a slice stack in, one labelled block per interior pore out."""

    import subprocess

    image = pytest.importorskip("PIL.Image")
    rng = np.random.default_rng(5)
    size = 96
    z, y, x = np.mgrid[:size, :size, :size]
    body = (y - size / 2) ** 2 + (x - size / 2) ** 2 < (size / 2 - 6) ** 2
    grey = np.where(body, 21000.0, 0.0) + np.where(body, rng.normal(0, 400, body.shape), 0)
    centres = [(30, 40, 40), (48, 55, 50), (66, 44, 58)]
    for cz, cy, cx in centres:
        grey[(z - cz) ** 2 + (y - cy) ** 2 + (x - cx) ** 2 <= 9] = 6000.0  # 123 voxels
    stack = tmp_path / "scan"
    stack.mkdir()
    for index in range(size):
        image.fromarray(np.clip(grey[index], 0, 65535).astype(np.uint16)).save(
            stack / f"{index + 1:04d}.tiff"
        )
    out = tmp_path / "out"
    script = SKILLS / "pores-to-meshes" / "scripts" / "export_pore_blocks.py"
    done = subprocess.run(
        [sys.executable, str(script), "--src", str(stack), "--pixel_size", "5.0",
         "--part_thr", "12000", "--nworkers", "2", "--out", str(out)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout + done.stderr

    report = json.loads((out / "pore_blocks.json").read_text(encoding="utf-8"))
    assert report["n_kept"] == 3
    found = sorted(tuple(round(c) for c in pore["centre_zyx"]) for pore in report["pores"])
    assert found == sorted(centres)
    assert all(60 <= pore["voxels"] <= 200 for pore in report["pores"])  # 123 planted, filtered
    assert set(report["sensitivity"]) == {"0.60", "0.80"}
    blocks = sorted(out.glob("pore*.nrrd"))
    assert len(blocks) == 3
    header = blocks[0].read_bytes().split(b"\n\n", 1)[0].decode()
    assert 'segments:={"1": "material", "2": "void"}' in header
    assert "space directions: (0.005,0,0)" in header
    assert (out / "kept_pores_gallery.png").is_file()
    assert (out / "preprocess_check.png").is_file()

