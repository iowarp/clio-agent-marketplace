"""Runs CadQuery scripts, one after another, in a process of its own (:mod:`building` starts it).

It reads one job as a line of JSON and answers with one. CadQuery takes seconds to load and stays
loaded, so a build after a changed dimension takes the time of the script. A script that crashes
OpenCASCADE, or never ends, takes this process with it and nothing else.

A script runs in a copy of its folder: what it writes there is what it made, and the person's
folder is as it was until somebody puts the files in it.
"""

from __future__ import annotations

import contextlib
import faulthandler
import io
import json
import linecache
import os
import shutil
import sys
import time
import traceback
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

#: The files a script makes parts as.
MODELS = frozenset({".step", ".stp", ".stl", ".3mf", ".amf", ".brep", ".glb", ".gltf", ".dxf"})
STEP = frozenset({".step", ".stp"})
_SKIPPED = frozenset({"__pycache__", "node_modules", "venv"})
_MOST_FILES = 2000
#: A file is copied up to this size, a model up to the second, and all of them up to the third.
#: What is larger is linked to: a script reads it, and has no reason to write over it.
_COPY_BYTES, _MODEL_BYTES, _ALL_BYTES = 8 * 1024 * 1024, 64 * 1024 * 1024, 512 * 1024 * 1024
_PRINTED = 4000
#: The mesh may leave the part by this share of its size; no finer and no coarser than these, in mm.
_SHARE, _FINEST, _COARSEST = 1 / 2000, 0.01, 1.0


class NoPart(Exception):  # noqa: N818 - says what the script did not do
    """The script ran, and there is nothing to write."""


def bring(folder: Path, into: Path, but: str) -> dict[str, tuple[int, int]]:
    """Make ``into`` a copy of the script's ``folder`` without the script ``but``; answers what each
    file that may be written over is, to tell later which were."""
    held: dict[str, tuple[int, int]] = {}
    count = copied = 0
    for at, folders, names in os.walk(folder):
        here = Path(at).relative_to(folder)
        folders[:] = [name for name in folders if name[0] != "." and name not in _SKIPPED]
        (into / here).mkdir(exist_ok=True)
        for name in names:
            source, target = Path(at) / name, into / here / name
            if name[0] == "." or (here / name) == Path(but):
                continue
            if (count := count + 1) > _MOST_FILES:
                return held
            with contextlib.suppress(OSError):  # one it cannot read is not there for the script
                size = source.stat().st_size
                most = _MODEL_BYTES if source.suffix.lower() in MODELS else _COPY_BYTES
                if size > most or copied + size > _ALL_BYTES:
                    target.symlink_to(source)  # on Windows only with the right to make links
                    continue
                copied += size
                shutil.copy2(source, target)
                held[str(here / name)] = _state(target)
    return held


def _state(path: Path) -> tuple[int, int]:
    found = path.stat()
    return found.st_mtime_ns, found.st_size


def made_in(into: Path, held: Mapping[str, tuple[int, int]], script: str) -> list[str]:
    """The files the script wrote, by their path from its folder."""
    rows = []
    for path in sorted(into.rglob("*")):
        name = path.relative_to(into)
        if path.is_symlink() or not path.is_file() or "__pycache__" in name.parts:
            continue
        if str(name) != script and held.get(str(name)) != _state(path):
            rows.append(name.as_posix())
    return rows


# What a script gives as its part


def _named(objects: Iterable[tuple[str, Any]], cq: ModuleType, stem: str) -> Any:
    """The shown objects as one assembly of named parts, or ``None`` when nothing is solid."""
    # The whole is one of the names, and a single part has the script's.
    root = f"{stem} model"
    whole, taken = cq.Assembly(name=root), {root}

    def add(name: str, shape: Any, color: Any = None) -> None:
        wanted, number = name, 2
        while wanted in taken:
            wanted, number = f"{name} {number}", number + 1
        taken.add(wanted)
        whole.add(shape, name=wanted, color=color)

    for name, value in objects:
        shapes = [value] if isinstance(value, cq.Shape) else getattr(value, "vals", list)()
        for shape in shapes:
            if isinstance(shape, cq.Shape):
                solids = shape.Solids() or [shape]
                for number, solid in enumerate(solids, start=1):
                    add(f"{name} {number}" if len(solids) > 1 else name, solid)
    return whole if len(taken) > 1 else None


def _model(found: dict[str, Any], shown: list, exported: list, cq: ModuleType, stem: str) -> Any:
    """What the script calls its part: what it shows, ``result``, or what it exported last."""
    given = shown or [("", found[name]) for name in ("result",) if name in found] or exported[-1:]
    if len(given) == 1 and isinstance(given[0][1], cq.Assembly):
        return given[0][1]
    flat = []
    for name, value in given:
        if isinstance(value, cq.Assembly):
            flat += [(part.rpartition("/")[2], shape.moved(at)) for shape, part, at, _ in value]
        else:
            flat.append((name or stem, value))
    return _named(flat, cq, stem)


def parts_of(step: Path, cq: ModuleType) -> list[dict[str, Any]]:
    """The parts of a STEP file as the viewer shows them, with their size and volume."""
    try:
        rows = [
            (name.rpartition("/")[2], shape.moved(at))
            for shape, name, at, _ in cq.Assembly.importStep(str(step))
        ]
    except ValueError:  # it holds shapes and no assembly
        shapes = cq.importers.importStep(str(step)).vals()
        rows = [("", solid) for shape in shapes for solid in (shape.Solids() or [shape])]
    parts = []
    for number, (name, shape) in enumerate(rows, start=1):
        box = shape.BoundingBox()
        unnamed = not name or name.startswith("Open CASCADE") or name[0].isdigit()
        parts.append(
            {
                "name": f"Part {number}" if unnamed else name,
                "size": [round(length, 4) for length in (box.xlen, box.ylen, box.zlen)],
                "volume": round(shape.Volume(), 4),
                "closed_solid": shape.ShapeType() == "Solid" and shape.isValid(),
            }
        )
    if len(parts) == 1 and parts[0]["name"] == "Part 1":
        parts[0]["name"] = step.stem
    return parts


def _write_stl(step: Path, target: Path, parts: list[dict[str, Any]], cq: ModuleType) -> None:
    longest = max((max(part["size"]) for part in parts), default=0.0)
    tolerance = min(max(longest * _SHARE, _FINEST), _COARSEST)
    shape = cq.importers.importStep(str(step))
    cq.exporters.export(shape, str(target), tolerance=tolerance, angularTolerance=0.2)


# One job


def _run(script: Path, source: str, cq: ModuleType) -> tuple[dict[str, Any], list, list]:
    """Run the script as Python runs a file; what it left, showed and exported."""
    shown: list[tuple[str, Any]] = []
    exported: list[tuple[str, Any]] = []
    export = cq.exporters.export

    def show_object(part: Any, name: str = "", *_more: Any, **_options: Any) -> None:
        shown.append((str(name or ""), part))

    def watched(part: Any, *given: Any, **options: Any) -> Any:
        exported.append(("", part))
        return export(part, *given, **options)

    names = {
        "__name__": "__main__",
        "__file__": str(script),
        "__builtins__": __builtins__,
        "show_object": show_object,
        "debug": lambda *_given, **_options: None,
    }
    cq.exporters.export = watched
    try:
        exec(compile(source, str(script), "exec"), names)  # noqa: S102 - it is what this is for
    except SystemExit as ended:
        if ended.code not in (None, 0):
            raise RuntimeError(f"the script ended itself: {ended.code}") from ended
    finally:
        cq.exporters.export = export
    return names, shown, exported


def _files(job: Mapping[str, Any], into: Path, cq: ModuleType, ran: tuple, held: dict) -> dict:
    """Have a STEP, an STL and the list of the parts, whatever of them the script wrote itself."""
    script, (names, shown, exported) = str(job["script"]), ran
    stem = Path(script).stem
    made = made_in(into, held, script)
    steps = [name for name in made if Path(name).suffix.lower() in STEP]
    own = next((name for name in steps if Path(name).stem == stem), steps[-1] if steps else "")
    if not own:
        model = _model(names, shown, exported, cq, stem)
        if model is None:
            raise NoPart(
                f'{script} makes no part. Name the part result, call show_object(part, name="..."),'
                " or export it."
            )
        own = f"{stem}.step"
        model.export(str(into / own))
    step = into / own
    parts = parts_of(step, cq)
    if not parts:
        raise NoPart(f"{own} has no part in it.")
    mesh = step.with_suffix(".stl")
    if mesh.relative_to(into).as_posix() not in made:
        _write_stl(step, mesh, parts, cq)
    listed = step.with_name(f"{step.stem}.parts.json")
    wanted = str(job.get("output") or "")
    about = {
        "script": script,
        "script_sha256": job["script_sha256"],
        "values": job["values"],
        "output": wanted,
        "unit": "mm",
        "parts": parts,
    }
    listed.write_text(json.dumps(about, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if wanted and wanted != step.stem:
        for path in [path for path in step.parent.glob(f"{step.stem}.*") if not path.is_symlink()]:
            if path.name != script and path.relative_to(into).as_posix() in made_in(into, held, ""):
                path.replace(path.with_name(wanted + path.name.removeprefix(step.stem)))
        step = step.with_name(wanted + step.suffix)
    return {
        "model": step.relative_to(into).as_posix(),
        "files": [
            {"name": name, "size": (into / name).stat().st_size}
            for name in made_in(into, held, script)
        ],
        "parts": parts,
    }


def _failure(exc: BaseException, script: Path, into: Path) -> dict[str, Any]:
    """What went wrong, and the line of the script it came from."""
    file, line = script, 0
    if isinstance(exc, SyntaxError) and exc.filename:
        file, line = Path(exc.filename), exc.lineno or 0
    for frame in traceback.extract_tb(exc.__traceback__):
        if Path(frame.filename).is_relative_to(into):
            file, line = Path(frame.filename), frame.lineno or 0
    said = f"{type(exc).__name__}: {str(exc).strip() or 'it gave no reason'}"
    if isinstance(exc, SyntaxError):
        said = f"SyntaxError: {exc.msg}"
    if type(exc).__module__.partition(".")[0] == "OCP":  # its own words say nothing of the part
        said = f"this step cannot be done with these dimensions ({said})"
    code = linecache.getline(str(file), line).strip() if line else ""
    name = file.relative_to(into).as_posix() if file.is_relative_to(into) else script.name
    where = f"{name}, line {line} ({code})" if code else name
    return {
        "message": f"{where}: {said.replace(f'{into}{os.sep}', '')}",
        "file": name,
        "line": line,
        "code": code,
    }


def build(job: Mapping[str, Any], cq: ModuleType) -> dict[str, Any]:
    """Run one script and make its files in ``job["into"]``."""
    began, into = time.monotonic(), Path(job["into"]).resolve()
    script, source = into / str(job["script"]), str(job["source"])
    held = bring(Path(job["folder"]), into, str(job["script"]))
    script.write_bytes(source.encode())
    printed, path, known = io.StringIO(), list(sys.path), set(sys.modules)
    sys.path.insert(0, str(into))
    os.chdir(into)
    linecache.clearcache()
    if limit := float(job.get("limit") or 0):
        faulthandler.dump_traceback_later(limit, exit=True)
    try:
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            answer = _files(job, into, cq, _run(script, source, cq), held)
    except NoPart as exc:
        answer = {"failed": {"message": str(exc), "file": script.name, "line": 0, "code": ""}}
    except BaseException as exc:  # noqa: BLE001 - whatever a script raises is its answer
        answer = {"failed": _failure(exc, script, into)}
    finally:
        faulthandler.cancel_dump_traceback_later()
        os.chdir(into.parent)
        sys.path[:] = path
        for name in set(sys.modules) - known:  # the script's own files are read again next time
            file = getattr(sys.modules[name], "__file__", None)
            if file and Path(file).is_relative_to(into):
                del sys.modules[name]
    said = printed.getvalue()
    return {
        **answer,
        "printed": said[-_PRINTED:].strip(),
        "seconds": round(time.monotonic() - began, 2),
    }


def main() -> None:
    """Serve jobs until the input ends."""
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # OpenCASCADE prints by itself, which is no answer
    faulthandler.enable()

    def answer(value: Mapping[str, Any]) -> None:
        out.write(json.dumps(value) + "\n")
        out.flush()

    import cadquery as cq  # noqa: PLC0415 - seconds, and a failure is an answer

    answer({"ready": cq.__version__})
    for line in sys.stdin:
        answer(build(json.loads(line), cq))


if __name__ == "__main__":
    main()
