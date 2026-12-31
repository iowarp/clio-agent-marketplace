"""Reading one piece of an HDF5 file for the viewer.

h5grove's content classes give the shapes h5web expects; this module owns how a path inside a
file is resolved, because HDF5 would otherwise follow links by itself:

* an external link names another file, and HDF5 searches several places for it;
* a soft link can point back through an external link;
* a virtual dataset reads its values from files named in the dataset.

So every hop is walked here, one link at a time, and ``linked`` says where each other file is, or
that it may not be read. A list of a group never asks the person: a child it cannot follow is
shown as a link. Opening that link, or a virtual dataset, does ask.

What is read is bounded, not the file. A slice is at most :data:`MAX_SLICE`, and goes to the page
in parts of at most :data:`PART`.
"""

from __future__ import annotations

import contextlib
import io
import math
import posixpath
from collections.abc import Callable, Iterator
from enum import StrEnum
from pathlib import Path
from typing import Any

import h5py
import numpy as np
from h5grove.content import (
    DatasetContent,
    DatatypeContent,
    ExternalLinkContent,
    GroupContent,
    ResolvedEntityContent,
    SoftLinkContent,
)
from h5grove.encoders import encode
from h5grove.utils import convert, hdf_path_join, parse_slice

#: The most one slice may be. A page holds it in memory, and draws it.
MAX_SLICE = 256 * 1024 * 1024
#: The most values that become text: each takes many times its size.
MAX_TEXT = 16 * 1024 * 1024
#: One answer to the page.
PART = 16 * 1024 * 1024
MAX_LINK_HOPS = 32

#: ``linked(holder, name, ask)``: the path of the file ``name`` that ``holder`` names. It raises
#: when that is not there, or may not be read.
type Linked = Callable[[Path, str, bool], Path]


class Form(StrEnum):
    """What the values of a slice become."""

    #: Their bytes, in a type JavaScript has.
    bin = "bin"
    #: Text, for what has no such type: words and records.
    json = "json"
    #: A file for NumPy.
    npy = "npy"
    #: A picture of a 2-D slice.
    tiff = "tiff"


class CannotRead(Exception):  # noqa: N818 - its message is what the person reads
    """Why something of the file cannot be shown, in words for the person."""


def _parts(path: str) -> list[str]:
    return [part for part in posixpath.normpath(path).split("/") if part not in ("", ".")]


class _File:
    """The open file and those it links to, which close together."""

    def __init__(self, stack: contextlib.ExitStack, path: Path, linked: Linked) -> None:
        self._stack, self._linked = stack, linked
        try:
            self._top = stack.enter_context(h5py.File(path, "r"))
        except OSError as exc:
            raise CannotRead(f"{path.name} is not a readable HDF5 file") from exc

    def entity(self, path: str, *, ask: bool = False) -> Any:
        """The object at ``path``. A link at its end that cannot be followed is given itself."""
        return self._resolve(self._top, _parts(path), path, ask, 0)

    def _resolve(self, file: h5py.File, parts: list[str], path: str, ask: bool, hops: int) -> Any:
        # ``inner`` is always reached by hard links in ``file``, so asking for the next link with
        # ``getlink=True`` never makes HDF5 follow anything by itself.
        inner = "/"
        while parts:
            candidate = posixpath.join(inner, parts.pop(0))
            link = file.get(candidate, getlink=True)
            if link is None:
                raise LookupError(f"{path} is not in the file")
            if isinstance(link, h5py.HardLink):
                inner = candidate
                continue
            if hops >= MAX_LINK_HOPS:
                raise CannotRead(f"{path} goes through too many links")
            try:
                if isinstance(link, h5py.SoftLink):
                    holder, target = file, _parts(posixpath.join(inner, link.path))
                else:
                    holder, target = self._other(file, link.filename, ask), _parts(link.path)
                return self._resolve(holder, target + parts, path, ask, hops + 1)
            except CannotRead:
                if parts or ask:
                    raise
                return link
            except LookupError:
                if parts:
                    raise
                return link
        return file[inner]

    def _other(self, holder: h5py.File, name: str, ask: bool) -> h5py.File:
        path = self.beside(holder, name, ask)
        try:
            return self._stack.enter_context(h5py.File(path, "r"))
        except OSError as exc:
            raise CannotRead(f"{path.name} is not a readable HDF5 file") from exc

    def beside(self, holder: h5py.File, name: str, ask: bool) -> Path:
        """Where the file ``name`` that ``holder`` names is."""
        try:
            return self._linked(Path(holder.filename), name, ask)
        except Exception as exc:  # CLIO's refusal, whose message is for the person
            raise CannotRead(str(exc)) from exc

    def content(self, path: str, *, ask: bool = False) -> Any:
        """h5grove's content for ``path``; a group lists its children through this walk."""
        entity = self.entity(path, ask=ask)
        kinds: list[tuple[type, Callable[..., Any]]] = [
            (h5py.ExternalLink, ExternalLinkContent),
            (h5py.SoftLink, SoftLinkContent),
            (h5py.Dataset, DatasetContent),
            (h5py.Datatype, DatatypeContent),
        ]
        for kind, made in kinds:
            if isinstance(entity, kind):
                return made(path, entity)
        return _Group(path, entity, self)

    def dataset(self, path: str) -> h5py.Dataset:
        """The dataset at ``path``, whose files the person may be asked for."""
        found = self.entity(path, ask=True)
        if not isinstance(found, h5py.Dataset):
            raise CannotRead(f"{path} is not a dataset")
        if found.is_virtual:
            for source in found.virtual_sources():
                if source.file_name != ".":
                    self.beside(found.file, source.file_name, True)
        return found


class _Group(GroupContent):
    """A group whose children resolve through the same walk."""

    def __init__(self, path: str, group: h5py.Group, file: _File) -> None:
        super().__init__(path, group, group.file)
        self._walk = file

    def _get_child_metadata_content(self, depth: int = 0) -> list[Any]:
        return [
            self._walk.content(posixpath.join(self._path, child)).metadata(depth)
            for child in self._h5py_entity
        ]


@contextlib.contextmanager
def _opened(path: Path, linked: Linked) -> Iterator[_File]:
    with contextlib.ExitStack() as stack:
        yield _File(stack, path, linked)


def _text(content: Any) -> bytes:
    return bytes(encode(content, "json").content)


def _resolved(file: _File, path: str) -> ResolvedEntityContent[Any]:
    content = file.content(path, ask=True)
    if not isinstance(content, ResolvedEntityContent):
        raise CannotRead(f"{path} is a link that leads to nothing")
    return content


# -- what the page asks for -----------------------------------------------------------------


def facts(path: Path, linked: Linked, paths: list[str]) -> bytes:
    """What each object is, as h5web reads it."""
    return _each(path, linked, paths, lambda file, inner: file.content(inner).metadata())


def attributes(path: Path, linked: Linked, paths: list[str]) -> bytes:
    """Each object's attributes, by name."""
    return _each(path, linked, paths, lambda file, inner: _resolved(file, inner).attributes())


def _each(
    path: Path, linked: Linked, paths: list[str], read: Callable[[_File, str], Any]
) -> bytes:
    """What ``read`` gives of each object: ``{"value": ...}``, or ``{"error": why}``.

    h5web asks for every group of a list at once, and the page sends those requests together: one
    opening of the file answers them all.
    """
    rows: list[bytes] = []
    with _opened(path, linked) as file:
        for inner in paths:
            try:
                rows.append(b'{"value":' + _text(read(file, inner)) + b"}")
            except (CannotRead, LookupError) as exc:
                rows.append(_text({"error": exc.args[0]}))
    return b"[" + b",".join(rows) + b"]"


def names(path: Path, linked: Linked, inner: str) -> bytes:
    """The paths below a group. It lists links and follows none, so nothing leaves the file."""
    with _opened(path, linked) as file:
        group = file.entity(inner)
        if not isinstance(group, h5py.Group):
            raise CannotRead(f"{inner} is not a group")
        found = [inner]
        group.id.links.visit(lambda name: found.append(hdf_path_join(inner, name.decode())))
        return _text(found)


def follow(path: Path, linked: Linked, inner: str) -> bool:
    """Whether the link at ``inner`` leads to an object, asking for a file elsewhere."""
    with _opened(path, linked) as file:
        return not isinstance(file.entity(inner, ask=True), h5py.SoftLink | h5py.ExternalLink)


def values(
    path: Path, linked: Linked, inner: str, selection: str | None, form: str, start: int
) -> tuple[bytes, int]:
    """One part of a slice in a :class:`Form`, from byte ``start`` on, and the size of the whole."""
    form = Form(form)
    with _opened(path, linked) as file:
        dataset = file.dataset(inner)
        picked = _Slice(dataset, selection)
        most = MAX_TEXT if form is Form.json else MAX_SLICE
        if picked.bytes > most:
            raise CannotRead(
                f"This is {_size(picked.bytes)} and the viewer shows {_size(most)} at once. "
                "Pick a smaller slice."
            )
        if form in (Form.bin, Form.npy) and picked.plain:
            return picked.part(form, start)
        read = picked.read()
        if form is Form.json:
            whole = _text(np.ravel(read) if isinstance(read, np.ndarray) else read)
        elif form is Form.bin:
            whole = _for_page(read).tobytes()
        else:
            whole = bytes(encode(read, form).content)
        return whole[start : start + PART], len(whole)


def _size(count: int) -> str:
    return f"{count / 2**20:,.0f} MB" if count >= 2**20 else f"{count:,} bytes"


class _Slice:
    """A selection of a dataset, read a part at a time in the order its values are written."""

    def __init__(self, dataset: h5py.Dataset, selection: str | None) -> None:
        self._dataset = dataset
        shape = dataset.shape or ()
        try:
            asked = parse_slice(selection) if selection else ()
        except (TypeError, ValueError) as exc:
            raise CannotRead(f"{selection!r} is no slice") from exc
        if len(asked) > len(shape):
            raise CannotRead(f"{selection} has more dimensions than the dataset")
        members = [*asked, *[slice(None)] * (len(shape) - len(asked))]
        #: By dimension: the positions read, or the one position.
        self._at: list[range | int] = [
            range(*member.indices(size)) if isinstance(member, slice) else member
            for member, size in zip(members, shape, strict=True)
        ]
        self._shape = [len(at) for at in self._at if isinstance(at, range)]
        self.bytes = math.prod(self._shape) * dataset.dtype.itemsize

    @property
    def plain(self) -> bool:
        """Whether its values are numbers in an array, which can be cut anywhere."""
        return self._dataset.dtype.kind in "fiub" and bool(self._shape)

    def read(self, ranges: list[range] | None = None) -> Any:
        """The values of ``ranges``, one for each dimension that is no single position."""
        if self._dataset.shape is None:
            return self._dataset[()]
        given = iter(ranges if ranges is not None else [at for at in self._at if _many(at)])
        index = tuple(_index(next(given)) if _many(at) else at for at in self._at)
        return self._dataset[index]

    def part(self, form: Form, start: int) -> tuple[bytes, int]:
        """Bytes from ``start`` on: a part for the page to put together with the others."""
        made = _for_page if form is Form.bin else np.asarray
        dtype = made(np.empty(0, self._dataset.dtype)).dtype
        item, head = dtype.itemsize, _npy_head(self._shape, dtype) if form is Form.npy else b""
        size = len(head) + math.prod(self._shape) * item
        if start < len(head):
            return head[start:], size
        first, left = divmod(start - len(head), item)
        if left:
            raise CannotRead(f"{start} is not where a value starts")
        if size == start:
            return b"", size
        return made(self.read(self._from(first, max(1, PART // item)))).tobytes(), size

    def _from(self, first: int, most: int) -> list[range]:
        """The ranges of a run of at most ``most`` values, in writing order, from ``first`` on."""
        axis, block = 0, math.prod(self._shape[1:])
        while block > most:  # one step along ``axis`` is already too much
            axis += 1
            block = math.prod(self._shape[axis + 1 :])
        ranges = [at for at in self._at if isinstance(at, range)]
        inside = first
        for index in range(axis):
            position, inside = divmod(inside, math.prod(self._shape[index + 1 :]))
            ranges[index] = ranges[index][position : position + 1]
        step, _ = divmod(inside, block)
        ranges[axis] = ranges[axis][step : step + most // block]
        return ranges


def _for_page(read: Any) -> np.ndarray:
    """Values in a type JavaScript has an array of, where there is one."""
    found = np.asarray(read)
    return convert(found, "safe") if found.dtype.kind in "fiub" else found


def _many(at: range | int) -> bool:
    return isinstance(at, range)


def _index(at: range) -> slice:
    """The positions as h5py takes them, which reads forwards only."""
    if at.step < 0:
        raise CannotRead("A slice goes forwards")
    return slice(at.start, at.stop, at.step)


def _npy_head(shape: list[int], dtype: np.dtype) -> bytes:
    head = io.BytesIO()
    described = {
        "descr": np.lib.format.dtype_to_descr(dtype),
        "fortran_order": False,
        "shape": tuple(shape),
    }
    np.lib.format.write_array_header_1_0(head, described)
    return head.getvalue()
