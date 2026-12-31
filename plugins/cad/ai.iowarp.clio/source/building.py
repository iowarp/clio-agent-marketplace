"""Starts the process that runs CadQuery scripts, and asks it to (:mod:`part_build`)."""

from __future__ import annotations

import asyncio
import collections
import contextlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_SERVE = Path(__file__).with_name("part_build.py")
#: A crash or a limit writes the lines that ran, the innermost first.
_RAN = re.compile(r'File "([^"]+)", line (\d+)')
_ANSWER_BYTES = 16 * 1024 * 1024


class BuildFailed(Exception):  # noqa: N818 - read by a person, as "BuildFailed: bracket.py, ..."
    """A script made no part. The message names its line.

    Attributes:
        about: ``file``, ``line`` and ``code`` of it, and what it ``printed``.
    """

    def __init__(self, message: str, **about: Any) -> None:
        super().__init__(message)
        self.about = about


class Builder:
    """One process with CadQuery loaded. It builds one part at a time."""

    def __init__(self) -> None:
        self._turn = asyncio.Lock()
        self._process: asyncio.subprocess.Process | None = None
        self._said: collections.deque[str] = collections.deque(maxlen=200)
        self._draining: asyncio.Task[None] | None = None

    async def build(self, job: dict[str, Any], scratch: Path) -> dict[str, Any]:
        """The answer of :func:`part_build.build`. Cancelling this ends the script.

        ``scratch`` is the plugin's scratch folder, for what CadQuery's packages keep.

        Raises:
            BuildFailed: The script raised, made no part, crashed CadQuery or passed ``limit``.
        """
        async with self._turn:
            process = await self._running(scratch)
            assert process.stdin is not None and process.stdout is not None
            self._said.clear()
            process.stdin.write(json.dumps(job).encode() + b"\n")
            try:
                await process.stdin.drain()
                line = await process.stdout.readline()
            except BaseException:
                self._end()
                raise
            if not line:
                await self._ended(process)
                raise self._crashed(job)
        answer = json.loads(line)
        if failed := answer.get("failed"):
            about = {key: value for key, value in failed.items() if key != "message"}
            raise BuildFailed(failed["message"], printed=answer["printed"], **about)
        return answer

    async def warm(self, scratch: Path) -> None:
        """Have CadQuery loaded for the first build."""
        async with self._turn:
            await self._running(scratch)

    async def _running(self, scratch: Path) -> asyncio.subprocess.Process:
        if self._process is not None and self._process.returncode is None:
            return self._process
        self._said.clear()
        # ezdxf and matplotlib look for a cache as they load. The one of the person's computer is
        # closed to a view's process, and Python before 3.14 raises where it may not look.
        cache = scratch / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        process = self._process = await asyncio.create_subprocess_exec(
            sys.executable,
            *("-I", "-B", str(_SERVE)),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**os.environ, "XDG_CACHE_HOME": str(cache), "MPLCONFIGDIR": str(cache)},
            limit=_ANSWER_BYTES,
        )
        self._draining = asyncio.create_task(self._drain(process))
        assert process.stdout is not None
        try:
            ready = await process.stdout.readline()
        except BaseException:
            self._end()
            raise
        if not ready:
            await self._ended(process)
            last = next((line for line in reversed(self._said) if line.strip()), "it said nothing")
            raise BuildFailed(f"CadQuery does not start on this computer: {last}")
        return process

    async def _drain(self, process: asyncio.subprocess.Process) -> None:
        assert process.stderr is not None
        while line := await process.stderr.readline():
            self._said.append(line.decode(errors="replace").rstrip())

    async def _ended(self, process: asyncio.subprocess.Process) -> None:
        self._end()
        await process.wait()
        if self._draining is not None:
            await self._draining

    def _end(self) -> None:
        if self._process is not None and self._process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                self._process.kill()
        self._process = None

    def _crashed(self, job: dict[str, Any]) -> BuildFailed:
        script = Path(job["into"]).resolve() / job["script"]
        found = (_RAN.search(line) for line in self._said)
        line = next((int(row[2]) for row in found if row and Path(row[1]) == script), 0)
        code = job["source"].splitlines()[line - 1].strip() if line else ""
        where = f"{job['script']}, line {line} ({code})" if line else str(job["script"])
        if any(text.startswith("Timeout") for text in self._said):
            why = (
                f"it was still running after {job['limit']:g} seconds, which is as long as a view "
                "waits. The cad_build tool has no such limit: ask the agent to build it."
            )
        else:
            why = "CadQuery crashed there. A smaller fillet or shell, or a simpler step, may do it."
        return BuildFailed(f"{where}: {why}", file=job["script"], line=line, code=code, printed="")


BUILDER = Builder()
