"""CAD: parts modelled as CadQuery scripts, built by a tool and changed in a viewer.

``cad_build`` runs a script and writes the part it makes. The page ``views/model.html`` shows 3D
files; it is built from ``viewer/`` of this plugin, with React and the 3D viewport of CLIO's view
kit. It reads the open file itself. A STEP file is read by OpenCASCADE as WebAssembly, whose files
are in ``views/occt/``, unmodified.

For a part a script made, the page shows the script's named numbers as dimensions. Another number
runs the script again through the data function ``build``: it works on a view outside a conversation
too, and it can write nothing but the plugin's scratch folder, so nothing changes before the person
saves. What they save is the script with its new numbers and the files it made, together.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from clio import Capability, Plugin, PluginHost, ViewBytes, Viewer, tool, view_data
from clio.host import OpenFile

from .building import BUILDER, BuildFailed
from .dimensions import Dimension, DimensionError, dimensions, with_values

#: A page waits a minute for a data function; the script's own line is said a little earlier.
_VIEW_SECONDS = 50.0
_PARTS = ".parts.json"
_WARMING: set[asyncio.Task[None]] = set()


def _read(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BuildFailed(f"{path.name} is no text in UTF-8, which a Python script is") from exc


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


async def _run(
    script: Path,
    values: Mapping[str, float],
    into: Path,
    scratch: Path,
    *,
    output: str = "",
    limit: float = 0,
    kept: bool = False,
) -> dict[str, Any]:
    """Build ``script`` with ``values`` in the new folder ``into``.

    With ``kept`` the script is to have these values itself, so the list of the parts names it as
    it is in ``into`` and no value beside it.
    """
    written = _read(script)
    try:
        source = with_values(written, values)
    except DimensionError as exc:
        raise BuildFailed(f"{script.name}: {exc}") from exc
    into.mkdir(parents=True)
    job = {
        "script": script.name,
        "source": source,
        "script_sha256": _digest(source if kept else written),
        "folder": str(script.parent),
        "into": str(into),
        "values": {} if kept else dict(values),
        "output": output,
        "limit": limit,
    }
    return await BUILDER.build(job, scratch)


def _size(lengths: list[float]) -> str:
    return " x ".join(f"{length:g}" for length in (round(length, 2) for length in lengths))


@tool(title="Build 3D part", read_only=False)
async def cad_build(
    path: str,
    host: PluginHost,
    values: dict[str, float] | None = None,
    output: str = "",
) -> dict[str, Any]:
    """Run a CadQuery script of the workspace and write the part it makes beside it: a STEP, an
    STL and a list of its parts with their sizes, volumes and whether each is a closed solid.

    The part is what the script names `result`, gives to `show_object(part, name="...")`, or
    exports itself; an Assembly keeps the names of its parts. The script runs in a copy of its
    folder, and files are written only when it ran to its end. A failure names the line of the
    script. CadQuery, NumPy, SciPy and trimesh are there; the first use on a computer downloads
    them, which can take some minutes.

    The person can change the script's dimensions in the 3D view: numbers named once at the top
    level, with a comment that may say unit, limits and meaning, as in
    `WALL = 2.0  # mm, 1 to 10, thickness of the wall`.

    Args:
        path: The script's path in the workspace, such as `models/bracket.py`.
        values: Other numbers for some of those dimensions, for this build only, such as
            `{"WALL": 3}`. The script keeps its own: edit it to change the design.
        output: Another name for the files, without an ending, to keep a variant beside the part,
            such as `bracket-3mm`.
    """
    workspace = Path(host.session.workspace).resolve()
    script = (Path(host.session.folder) / path).resolve()
    if not script.is_file():
        raise BuildFailed(f"There is no script {path} in the workspace")
    if output and (Path(output).name != output or output.startswith(".")):
        raise BuildFailed(f"output is a name such as bracket-3mm, with no folder; got {output!r}")
    scratch = await host.paths.scratch()
    into = scratch / "tool" / uuid.uuid4().hex
    try:
        try:
            answer = await _run(script, values or {}, into, scratch, output=output)
        except BuildFailed as failed:
            printed = str(failed.about.get("printed") or "")[-500:]
            said = f". The script printed: {printed}" if printed else ""
            raise BuildFailed(f"{failed}. No file was changed{said}") from None
        # The model first, and the list of its parts last.
        names = sorted(
            (row["name"] for row in answer["files"]),
            key=lambda name: (name != answer["model"], name.endswith(_PARTS), name),
        )
        await asyncio.to_thread(_put, into, script.parent, names)
    finally:
        await asyncio.to_thread(shutil.rmtree, into, ignore_errors=True)

    def shown(target: Path) -> str:
        inside = target.is_relative_to(workspace)
        return target.relative_to(workspace).as_posix() if inside else str(target)

    given = {row.name: row for row in dimensions(_read(script))}
    changed = [f"{name} = {given[name].shown(value)}" for name, value in (values or {}).items()]
    made = {
        "files": ", ".join(shown(script.parent / name) for name in names),
        "with": ", ".join(changed),
        "printed": answer["printed"],
        "parts": [
            {
                "part": part["name"],
                "size_mm": _size(part["size"]),
                "volume_mm3": round(part["volume"], 2),
                "closed_solid": "yes" if part["closed_solid"] else "no",
            }
            for part in answer["parts"]
        ],
    }
    return {key: value for key, value in made.items() if value}


def _put(into: Path, folder: Path, names: list[str]) -> None:
    """Move what was made to its place, each file whole."""
    for name in names:
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        beside = target.with_name(f".{target.name}.{uuid.uuid4().hex[:8]}")
        shutil.copyfile(into / name, beside)
        os.replace(beside, target)


# What the page asks


class _Source:
    """The script an open part was made by, and the numbers it was made with."""

    def __init__(self, open_name: str, script: Path, listed: Mapping[str, Any]) -> None:
        self.open_name, self.script, self.listed = open_name, script, listed
        self.values = {
            str(key): float(value) for key, value in (listed.get("values") or {}).items()
        }
        self.output = str(listed.get("output") or "")

    @property
    def variant(self) -> bool:
        """It was built with other numbers than the script's own, or under another name: those stay
        with the part, and the script as it is."""
        return bool(self.values or self.output)


async def _source(file: OpenFile) -> _Source:
    """Find the script of the open part: the one its list of parts names, or that of its name."""
    name = (await file.info()).name
    stem = name.rpartition(".")[0]
    beside = {row.name for row in await file.companions()}
    listed: dict[str, Any] = {}
    if stem + _PARTS in beside:
        try:
            read = json.loads(await file.read(name=stem + _PARTS))
            listed = read if isinstance(read, dict) else {}
        except ValueError:
            listed = {}  # not a list of ours: the script of the part's name counts
    script = str(listed.get("script") or f"{stem}.py")
    if script not in beside:
        raise BuildFailed(f"The script {script} that made {name} is not beside it")
    return _Source(name, await file.path(script), listed)


def _failed(exc: BuildFailed) -> dict[str, Any]:
    return {"failed": {"message": str(exc), **exc.about}}


def _row(row: Dimension, value: float) -> dict[str, Any]:
    return {
        "name": row.name,
        "value": value,
        "whole": row.text.lstrip("+-").isdigit(),
        "unit": row.unit,
        "low": row.low,
        "high": row.high,
        "label": row.label,
    }


@view_data("dimensions")
async def part_dimensions(request: dict, host: PluginHost) -> dict[str, Any]:
    """The named numbers of the script that made the open part, read without running it."""
    try:
        source = await _source(host.file)
        written = _read(source.script)
        rows = dimensions(written)
    except BuildFailed as exc:
        return _failed(exc)
    except DimensionError as exc:
        return {"failed": {"message": f"{source.script.name}, {exc}"}}
    if rows:  # the first change then takes the time of the script
        warming = asyncio.create_task(BUILDER.warm(await host.paths.scratch()))
        _WARMING.add(warming)
        warming.add_done_callback(_warmed)
    known = source.listed.get("script_sha256")
    return {
        "script": source.script.name,
        "variant": source.variant,
        "stale": bool(known) and known != _digest(written),
        "dimensions": [_row(row, source.values.get(row.name, row.value)) for row in rows],
    }


def _warmed(task: asyncio.Task[None]) -> None:
    _WARMING.discard(task)
    if not task.cancelled():
        task.exception()  # the build that needs it says it


@view_data("build")
async def build(request: dict, host: PluginHost) -> dict[str, Any]:
    """Run the script with `values` for some of its dimensions. Nothing of the person's changes:
    `built` gives the files it made, and those to save are named with what each one is."""
    open_name = (await host.file.info()).name
    scratch = await host.paths.scratch()
    kept = scratch / "views" / hashlib.sha256(str(await host.file.path()).encode()).hexdigest()[:16]
    name = uuid.uuid4().hex
    try:
        source = await _source(host.file)
        values = {**source.values, **{str(k): float(v) for k, v in request["values"].items()}}
        answer = await _run(
            source.script,
            values,
            kept / name,
            scratch,
            output=source.output,
            limit=_VIEW_SECONDS,
            kept=not source.variant,
        )
        made = [row["name"] for row in answer["files"]]
        if open_name not in made:
            models = ", ".join(row for row in made if not row.endswith(_PARTS))
            raise BuildFailed(f"{source.script.name} makes {models}, not {open_name}")
    except BuildFailed as exc:
        await asyncio.to_thread(shutil.rmtree, kept / name, ignore_errors=True)
        return _failed(exc)
    await asyncio.to_thread(_keep_only, kept, name)
    beside = {row.name for row in await host.file.companions()}
    own = [] if source.variant else [source.script.name]
    others = [row for row in made if row in beside and row != open_name]
    saved = [*own, open_name, *sorted(others, key=lambda row: row.endswith(_PARTS))]
    return {
        "id": name,
        "files": [
            {"name": row, "size": (kept / name / row).stat().st_size, "open": row == open_name}
            for row in saved
        ],
        "seconds": answer["seconds"],
    }


def _keep_only(folder: Path, name: str) -> None:
    for other in folder.iterdir():
        if other.name != name:
            shutil.rmtree(other, ignore_errors=True)


@view_data("built")
async def built(request: dict, host: PluginHost) -> ViewBytes:
    """The file `name` of the build `id`."""
    key, name = str(request["id"]), str(request["name"])
    if not re.fullmatch(r"[0-9a-f]{32}", key) or Path(name).name != name:
        raise ValueError(f"{key}/{name} is no file of a build")
    folder = await host.paths.scratch() / "views"
    folder /= hashlib.sha256(str(await host.file.path()).encode()).hexdigest()[:16]
    return ViewBytes(await asyncio.to_thread((folder / key / name).read_bytes))


class Cad(Plugin):
    """Parametric CAD with CadQuery: model a part (a wing section, a duct, a body, a bracket) as
    a script, build it with a tool that has CadQuery, and get a STEP, an STL and a checked list of
    its parts, for example as geometry for a simulation. A viewer opens 3D files (STEP, STL, 3MF,
    OBJ, PLY, glTF) for the person: the parts, measuring, sections and an exploded view, and the
    dimensions of a part a script made, to change and save."""

    title = "Parametric CAD"
    version = "0.3.0"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["cad", "cadquery", "step", "stl", "geometry", "3d"]
    capabilities = [Capability.session, Capability.paths]
    requirements = ["cadquery>=2.8", "trimesh>=4.5"]
    tools = [cad_build]
    data = [part_dimensions, build, built]
    viewers = [
        Viewer(
            "model",
            title="3D model",
            titles={"es": "Modelo 3D", "el": "Τρισδιάστατο μοντέλο", "ja": "3Dモデル"},
            icon="box",
            files=["*.step", "*.stp", "*.stl", "*.3mf", "*.obj", "*.ply", "*.glb", "*.gltf"],
            companions=["*.py", "*.parts.json", "*.step", "*.stp", "*.stl", "*.3mf"],
            page="views/model.html",
            edits=True,
            default=True,
        )
    ]
