"""What the viewer's page reads of a file: parts, slices, links and virtual datasets."""

import json
import os
import sys
from pathlib import Path

import h5py
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai.iowarp.clio" / "source"))

import reading  # noqa: E402


class Workspace:
    """Stands for CLIO: files of ``folder`` are given, others when the person allowed them."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.allowed, self.asked = folder, set(), []

    def linked(self, holder: Path, name: str, ask: bool) -> Path:
        found = (holder.parent / name).resolve()
        if not found.is_relative_to(self.folder) and found not in self.allowed:
            if ask:
                self.asked.append(found.name)
            raise PermissionError(f"{found.name} is outside the workspace")
        if not found.is_file():
            raise FileNotFoundError(f"{name} is not there")
        return found


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    folder = tmp_path / "project"
    folder.mkdir()
    with h5py.File(tmp_path / "far.h5", "w") as far:
        far["dark"] = np.arange(6.0)
    with h5py.File(folder / "near.h5", "w") as near:
        near["light"] = np.arange(4, dtype=">i2")
        near["on"] = h5py.ExternalLink("../far.h5", "/dark")
    layout = h5py.VirtualLayout((2, 6), "f8")
    layout[0] = layout[1] = h5py.VirtualSource("../far.h5", "dark", shape=(6,))
    with h5py.File(folder / "run.h5", "w") as run:
        run["stack"] = np.arange(5 * 70 * 90, dtype="f2").reshape(5, 70, 90)
        run["words"] = ["one", "two"]
        run["one"] = np.float16(1.5)
        run["none"] = h5py.Empty("f4")
        run["zero"] = np.empty((0, 3))
        run.create_dataset("huge", (1 << 20, 1 << 20), "f8", chunks=(1024, 1024))
        run["near"] = h5py.ExternalLink("near.h5", "/")
        run["far"] = h5py.ExternalLink("../far.h5", "/dark")
        run["lost"] = h5py.SoftLink("/nowhere")
        run["round"] = h5py.SoftLink("/round")
        run.create_virtual_dataset("joined", layout)
    return Workspace(folder)


def read(workspace: Workspace, path: str, selection: str | None = None, form: str = "bin") -> bytes:
    """The whole slice, as the page puts it together."""
    whole, size = b"", 1
    while len(whole) < size:
        part, size = reading.values(
            workspace.folder / "run.h5", workspace.linked, path, selection, form, len(whole)
        )
        whole += part
    assert len(whole) == size
    return whole


@pytest.mark.parametrize("part", [reading.PART, 8192, 1000])
@pytest.mark.parametrize("selection", [None, "3,:,:", ":,4,:", "1:4,2:60:7,5", "2,3,4:9"])
def test_a_slice_comes_in_parts(workspace, monkeypatch, part, selection) -> None:
    monkeypatch.setattr(reading, "PART", part)
    with h5py.File(workspace.folder / "run.h5") as run:
        index = reading.parse_slice(selection) if selection else ()
        wanted = run["stack"][index]
    # JavaScript has no 16-bit number with a fraction: the page gets 32.
    got = np.frombuffer(read(workspace, "/stack", selection), "<f4")
    assert np.array_equal(got, wanted.astype("f4").ravel())
    saved = workspace.folder / "saved.npy"
    saved.write_bytes(read(workspace, "/stack", selection, "npy"))
    assert np.array_equal(np.load(saved), wanted)
    assert np.load(saved).dtype == wanted.dtype


def test_what_is_no_array_of_numbers(workspace) -> None:
    assert json.loads(read(workspace, "/words", form="json")) == ["one", "two"]
    assert np.frombuffer(read(workspace, "/one"), "<f4") == [1.5]
    assert json.loads(read(workspace, "/none", form="json")) is None
    assert read(workspace, "/zero") == b""
    assert read(workspace, "/stack", "1,:,:", "tiff")[:2] == b"II"


def test_a_slice_over_the_limit_is_not_read(workspace) -> None:
    with pytest.raises(reading.CannotRead, match="Pick a smaller slice"):
        read(workspace, "/huge")
    assert len(read(workspace, "/huge", "7,:")) == 8 << 20


def test_links_ask_when_they_are_opened(workspace) -> None:
    file = workspace.folder / "run.h5"
    root, gone = json.loads(reading.facts(file, workspace.linked, ["/", "/gone"]))
    listed = root["value"]["children"]
    assert gone == {"error": "/gone is not in the file"}
    kinds = {row["name"]: row["kind"] for row in listed}
    assert (kinds["near"], kinds["far"], kinds["lost"]) == ("group", "external_link", "soft_link")
    assert kinds["round"] == "soft_link"
    assert not reading.follow(file, workspace.linked, "/lost")
    # What ``@run.h5::/`` lists, and what the agent reads of the one that is picked.
    rows = {row["id"]: row for row in reading.places(file, workspace.linked, "/")}
    assert rows["/near"]["inside"] and rows["/far"]["detail"] == "link to another file"
    assert [row["id"] for row in reading.places(file, workspace.linked, "/near/LI")] == [
        "/near/light"
    ]
    assert '"shape": [5, 70, 90]' in reading.place(file, workspace.linked, "/stack")
    with pytest.raises(reading.CannotRead, match="cannot be followed"):
        reading.place(file, workspace.linked, "/far")
    assert not workspace.asked
    # Through a file of the workspace into one beyond it, and the files of a virtual dataset.
    for path in ("/far", "/near/on", "/joined"):
        with pytest.raises(reading.CannotRead, match="outside the workspace"):
            read(workspace, path)
    assert workspace.asked == ["far.h5"] * 3

    workspace.allowed.add(workspace.folder.parent / "far.h5")
    assert reading.follow(file, workspace.linked, "/far")
    assert np.array_equal(np.frombuffer(read(workspace, "/near/on")), np.arange(6.0))
    assert np.array_equal(np.frombuffer(read(workspace, "/joined", "1,:")), np.arange(6.0))
    assert np.array_equal(np.frombuffer(read(workspace, "/near/light"), "<i2"), np.arange(4))
    assert "/near/light" not in json.loads(reading.names(file, workspace.linked, "/"))


def test_a_file_that_is_no_hdf5_says_so(workspace) -> None:
    other = workspace.folder / "notes.h5"
    other.write_text("not HDF5" + os.linesep)
    with pytest.raises(reading.CannotRead, match="notes.h5 is not a readable HDF5 file"):
        reading.facts(other, workspace.linked, ["/"])
