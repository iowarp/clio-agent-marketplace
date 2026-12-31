"""HDF5: clio-kit's server for the agent, a viewer for the person, and ``@run.h5::/entry/data``.

The page ``views/arrays.html`` is h5web, built from ``viewer/`` of this plugin. It asks for one
group, one object's attributes or one part of a slice at a time, so a file of any size opens
without being loaded; ``reading.py`` answers from the file.
"""

import asyncio
from pathlib import Path
from typing import Any

from clio import McpServer, Mention, Plugin, PluginHost, ViewBytes, Viewer, view_data
from clio.host import OpenFile

#: HDF5 files, and the formats built on it.
FILES = ["*.h5", "*.hdf5", "*.he5", "*.nxs", "*.nc", "*.nc4"]


async def _read(file: OpenFile, what: str, *given: Any) -> Any:
    """Run ``what`` of :mod:`reading` on the open file, beside the event loop.

    CLIO decides which other files the open one may lead to: those of the workspace and of its
    own folder, and any other the person says yes to.
    """
    loop = asyncio.get_running_loop()
    path = await file.path()

    def linked(holder: Path, name: str, ask: bool) -> Path:
        found = file.linked(name, beside=None if holder == path else holder, ask=ask)
        return asyncio.run_coroutine_threadsafe(found, loop).result()

    def run() -> Any:
        from . import reading  # h5py takes a moment to load

        return getattr(reading, what)(path, linked, *given)

    return await asyncio.to_thread(run)


@view_data("objects")
async def objects(request: dict, host: PluginHost) -> ViewBytes:
    """What the objects at `paths` are, in that order: groups with their children, and datasets
    with their types."""
    return ViewBytes(await _read(host.file, "facts", request["paths"]), "application/json")


@view_data("attributes")
async def attributes(request: dict, host: PluginHost) -> ViewBytes:
    """The attributes of the objects at `paths`, by name, in that order."""
    return ViewBytes(await _read(host.file, "attributes", request["paths"]), "application/json")


@view_data("names")
async def names(request: dict, host: PluginHost) -> ViewBytes:
    """The path of everything below the group at `path`, for the search."""
    return ViewBytes(await _read(host.file, "names", request["path"]), "application/json")


@view_data("values")
async def values(request: dict, host: PluginHost) -> ViewBytes:
    """The values of a dataset, or of the slice `selection` of it, from byte `start` on."""
    start = int(request.get("start") or 0)
    given = (request["path"], request.get("selection"), request["form"], start)
    part, size = await _read(host.file, "values", *given)
    return ViewBytes(part, "application/octet-stream", start=start, size=size)


@view_data("link")
async def follow_link(request: dict, host: PluginHost) -> dict[str, bool]:
    """Follow the link at `path`, asking the person for a file elsewhere. True: it leads to an
    object that can be shown now."""
    return {"followed": await _read(host.file, "follow", request["path"])}


@view_data("places")
async def places(request: dict, host: PluginHost) -> list[dict[str, Any]]:
    """What is in the group of the typed path, for `@run.h5::/entry/da`. It asks nothing."""
    return await _read(host.file, "places", request["text"])


@view_data("place")
async def place(request: dict, host: PluginHost) -> dict[str, str]:
    """What the object at a path is, for the agent: no values."""
    return {"text": await _read(host.file, "place", request["id"])}


class Hdf5(Plugin):
    """Open and inspect HDF5 files through clio-kit's hdf5 MCP server, with the HDF5 team's
    `hdf5` skill: how to use the tools with bounded reads, and reference guides on layout,
    chunking, filters, cloud and parallel access, drivers and clio-core ingest. A viewer opens
    the files for the person: the tree, tables, plots, images, slices and attributes. `@` names an
    object inside a file, as in `@run.h5::/entry/data`."""

    title = "HDF5"
    version = "1.3.0"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["hdf5", "scientific-data"]
    mcp = [McpServer.stdio("hdf5", "clio-kit", ["mcp-server", "hdf5"], optional=True)]
    mentions = [
        Mention(
            "object",
            title="HDF5 objects",
            titles={"es": "Objetos HDF5", "el": "Αντικείμενα HDF5", "ja": "HDF5 オブジェクト"},
            icon="table",
            files=FILES,
            find=places,
            describe=place,
        )
    ]
    viewers = [
        Viewer(
            "arrays",
            title="Data arrays",
            titles={"es": "Matrices de datos", "el": "Πίνακες δεδομένων", "ja": "データ配列"},
            icon="table",
            files=FILES,
            page="views/arrays.html",
            default=True,
        )
    ]
    data = [objects, attributes, names, values, follow_link, places, place]
    requirements = ["h5py>=3.14", "h5grove>=4,<5"]
