"""``odb_to_glb.py`` end to end, with the exporter loaded from the visuals plugin.

The script runs against a small fake of the ``odbAccess`` / ``abaqusConstants``
API surface it uses, so the frame loop, density lookup, and nodal averaging run
without an Abaqus license. The mesh-view exporter (``fea_glb.py``) lives in the
``visuals`` plugin's ``fe-mesh-view`` skill and is passed with ``--exporter``.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pytest

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "skills" / "abaqus-visualization" / "scripts"
EXPORTER = PLUGIN.parent / "visuals" / "skills" / "fe-mesh-view" / "scripts" / "fea_glb.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fea_glb = _load("fea_glb", EXPORTER)
odb_to_glb = _load("odb_to_glb", SCRIPTS / "odb_to_glb.py")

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
"""


def _bricks(tmp_path: Path):
    path = tmp_path / "bricks.inp"
    path.write_text(TWO_BRICKS_INP)
    return fea_glb.read_inp(str(path))


def test_the_old_exporter_copies_are_gone_and_abaqus_requires_visuals() -> None:
    import json

    assert sorted(p.name for p in SCRIPTS.iterdir() if p.suffix == ".py") == ["odb_to_glb.py"]
    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    assert "visuals" in manifest["extensions"]["ai.iowarp.clio"]["requires"]
    text = (SCRIPTS / "odb_to_glb.py").read_text(encoding="utf-8")
    assert "sys.path.insert" not in text and "import fea_glb" not in text


def test_the_exporter_path_is_required_and_checked(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        odb_to_glb.main(["x.odb", "-o", str(tmp_path / "o.glb"), "--stage", "baseline"])
    with pytest.raises(SystemExit, match="fe-mesh-view"):
        odb_to_glb.load_exporter(str(tmp_path / "missing.py"))


class _Value:
    def __init__(self, data, node=None, element=None):
        self.data, self.nodeLabel, self.elementLabel = data, node, element


class _Block:
    def __init__(self, node_labels, data):
        self.nodeLabels, self.data = node_labels, data


class _FieldOutput:
    def __init__(self, values=(), blocks=()):
        self.values, self.bulkDataBlocks = list(values), list(blocks)

    def getSubset(self, **_):
        return self

    def getScalarField(self, **_):
        return self


class _Frame:
    def __init__(self, frame_id, outputs):
        self.frameId, self.fieldOutputs = frame_id, outputs


def _fake_abaqus(monkeypatch, frames, instance):
    odb = types.SimpleNamespace(
        rootAssembly=types.SimpleNamespace(instances={"PART-1": instance}),
        steps={"Step-1": types.SimpleNamespace(frames=frames)},
        close=lambda: None,
    )
    odb.steps = _Steps(odb.steps)
    monkeypatch.setitem(
        sys.modules, "odbAccess", types.SimpleNamespace(openOdb=lambda *a, **k: odb)
    )
    monkeypatch.setitem(
        sys.modules, "abaqusConstants", types.SimpleNamespace(ELEMENT_NODAL="EN", MISES="MISES")
    )


class _Steps(dict):
    def keys(self):  # Abaqus returns an indexable key list
        return list(super().keys())


class _Outputs(dict):
    def keys(self):
        return list(super().keys())


def test_odb_export_reads_density_for_every_cycle(tmp_path: Path, monkeypatch) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    instance = types.SimpleNamespace(
        name="PART-1",
        nodes=[
            types.SimpleNamespace(label=int(n), coordinates=tuple(c))
            for n, c in zip(node_ids, coords, strict=False)
        ],
        elements=[
            types.SimpleNamespace(label=i + 1, type="C3D8R", connectivity=conn)
            for i, (_, conn) in enumerate(elements)
        ],
    )
    labels = list(range(1, 13))
    frames = []
    for cycle, second in enumerate((1.0, 0.5, 0.2)):
        frames.append(
            _Frame(
                cycle,
                _Outputs(
                    {
                        "S": _FieldOutput(blocks=[_Block(labels, np.full(12, 10.0 * (cycle + 1)))]),
                        "MAT_PROP_NORMALIZED": _FieldOutput(
                            values=[_Value(1.0, element=1), _Value(second, element=2)]
                        ),
                    }
                ),
            )
        )
    _fake_abaqus(monkeypatch, frames, instance)
    out = tmp_path / "design.glb"
    assert (
        odb_to_glb.main(
            [
                "x.odb",
                "-o",
                str(out),
                "--stage",
                "optimized",
                "--cells",
                "--frames",
                "all",
                "--frame-label",
                "Cycle",
                "--exporter",
                str(EXPORTER),
            ]
        )
        == 0
    )
    mesh, fields, meta = fea_glb.read_glb(str(out))
    assert mesh.topology == "cells"
    assert [f["label"] for f in meta["frames"]] == ["Cycle 0", "Cycle 1", "Cycle 2"]
    by_name = {f.name: f for f in fields}
    np.testing.assert_allclose(by_name["DENSITY"].values, [[1, 1], [1, 0.5], [1, 0.2]])
    np.testing.assert_allclose(by_name["S_MISES"].values[:, 0], [10, 20, 30])
    # A cells export carries each element's centre, so a cut is a threshold on X, Y or Z.
    np.testing.assert_allclose(by_name["X"].values, [[0.5, 1.5]])
    assert by_name["X"].location == "cell"


def test_odb_iso_export_keeps_dense_elements(tmp_path: Path, monkeypatch) -> None:
    node_ids, coords, elements = _bricks(tmp_path)
    instance = types.SimpleNamespace(
        name="PART-1",
        nodes=[
            types.SimpleNamespace(label=int(n), coordinates=tuple(c))
            for n, c in zip(node_ids, coords, strict=False)
        ],
        elements=[
            types.SimpleNamespace(label=i + 1, type="C3D8R", connectivity=conn)
            for i, (_, conn) in enumerate(elements)
        ],
    )
    frame = _Frame(
        4,
        _Outputs(
            {
                "MAT_PROP_NORMALIZED": _FieldOutput(
                    values=[_Value(0.9, element=1), _Value(0.1, element=2)]
                ),
            }
        ),
    )
    _fake_abaqus(monkeypatch, [frame], instance)
    out = tmp_path / "fe.glb"
    code = odb_to_glb.main(
        ["x.odb", "-o", str(out), "--stage", "optimized", "--iso", "0.3"]
        + ["--exporter", str(EXPORTER)]
    )
    assert code == 0
    mesh, fields, meta = fea_glb.read_glb(str(out))
    assert mesh.topology == "surface" and len(mesh.triangles) == 12
    assert meta["source"]["kept_elements"] == 1
    assert fields == [], "density stays out of surface exports"
