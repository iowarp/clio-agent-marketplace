"""The dimensions of a CadQuery script: its named numbers, read and changed without running it.

A dimension is a number given a name once at the top level of the script. A comment behind it may
say its unit, its limits and what it is, in that order::

    WALL = 2.0  # mm, 1 to 10, thickness of the wall
    HOLES = 4  # 1 to 12
    LEAN = 30  # deg

Only what is written is read: a number with no unit has none here either.
"""

from __future__ import annotations

import ast
import io
import math
import re
import tokenize
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?"
_UNIT = re.compile(r"\s*(mm|cm|µm|um|m|in|inch|inches|deg|degrees|°|rad)(?=\s*(?:[,;:()]|$)|\s+\S)")
#: These are words of a sentence too: "in" is a unit only with punctuation or nothing behind it.
_WORDS = re.compile(r"\s*(?:m|in)\s+\S")
_SHOWN = {"um": "µm", "inch": "in", "inches": "in", "deg": "°", "degrees": "°"}
_RANGE = re.compile(rf"({_NUMBER})\s*(?:to|\.\.\.?|–)\s*({_NUMBER})", re.IGNORECASE)
_LEAST = re.compile(rf"(?:>=|≥|\bmin(?:imum)?\b|\bat least\b)\s*({_NUMBER})", re.IGNORECASE)
_MOST = re.compile(rf"(?:<=|≤|\bmax(?:imum)?\b|\bat most\b)\s*({_NUMBER})", re.IGNORECASE)


class DimensionError(ValueError):
    """A value that a script's dimension cannot have, or a script that cannot be read."""


@dataclass(frozen=True)
class Dimension:
    """One named number of a script."""

    name: str
    value: float
    #: As it is written, such as ``2.0``.
    text: str
    unit: str
    low: float | None
    high: float | None
    #: What the comment says of it.
    label: str
    line: int
    #: Where its number is in the script, in bytes.
    start: int
    end: int

    def shown(self, value: float | None = None) -> str:
        """The value with its unit, for a sentence."""
        number = written(self.value if value is None else value, "0")
        return f"{number}{'' if self.unit in ('', '°') else ' '}{self.unit}"


def written(value: float, before: str) -> str:
    """``value`` as Python text, a whole number staying one where ``before`` was one."""
    if not math.isfinite(value):
        raise DimensionError(f"{value} is no dimension")
    if float(value).is_integer() and abs(value) < 1e15:
        return str(int(value)) if re.fullmatch(r"[-+]?\d+", before) else f"{int(value)}.0"
    return repr(float(value))


def _number(node: ast.expr | None) -> float | None:
    sign = 1
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
        sign, node = -1 if isinstance(node.op, ast.USub) else 1, node.operand
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return sign * float(node.value)
    return None


def _comments(source: str) -> dict[int, str]:
    lines = tokenize.generate_tokens(io.StringIO(source).readline)
    return {
        token.start[0]: token.string.lstrip("#").strip()
        for token in lines
        if token.type == tokenize.COMMENT
    }


def _said(comment: str, value: float) -> tuple[str, float | None, float | None, str]:
    """The unit, the limits and the words of a comment."""
    unit, low, high = "", None, None
    if (found := _UNIT.match(comment)) and not _WORDS.match(comment):
        unit, comment = _SHOWN.get(found[1], found[1]), comment[found.end() :]
    if found := _RANGE.search(comment):
        low, high = float(found[1]), float(found[2])
        comment = comment[: found.start()] + comment[found.end() :]
    else:
        if found := _LEAST.search(comment):
            low, comment = float(found[1]), comment[: found.start()] + comment[found.end() :]
        if found := _MOST.search(comment):
            high, comment = float(found[1]), comment[: found.start()] + comment[found.end() :]
    if (low is not None and value < low) or (high is not None and value > high):
        low = high = None  # the script itself does not keep to them: they are about something else
    words = re.sub(r"\s*([,;])(?:\s*[,;])+", r"\1", comment).strip(" \t,;:()")
    return unit, low, high, words


def dimensions(source: str) -> list[Dimension]:
    """The dimensions of a script, in the order they are in it.

    Raises:
        DimensionError: It is no Python, with the line.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise DimensionError(f"line {exc.lineno}: {exc.msg}") from exc
    given = Counter(
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    )
    starts, at = [], 0
    for row in source.encode().splitlines(keepends=True):
        starts.append(at)
        at += len(row)
    comments, found = _comments(source), []
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign):
            target = node.target
        else:
            continue
        number = _number(node.value)
        if number is None or not isinstance(target, ast.Name) or node.value is None:
            continue
        name, last = target.id, node.value.end_lineno
        if name.startswith("_") or given[name] != 1 or last is None:
            continue
        start = starts[node.value.lineno - 1] + node.value.col_offset
        end = starts[last - 1] + (node.value.end_col_offset or 0)
        unit, low, high, label = _said(comments.get(last, ""), number)
        text = source.encode()[start:end].decode()
        found.append(Dimension(name, number, text, unit, low, high, label, node.lineno, start, end))
    return found


def with_values(source: str, values: Mapping[str, float]) -> str:
    """The script with other numbers for some of its dimensions, and nothing else changed.

    Raises:
        DimensionError: A name is no dimension of the script, or a value is outside its limits.
    """
    known = {row.name: row for row in dimensions(source)}
    text = source.encode()
    for row in sorted(known.values(), key=lambda row: row.start, reverse=True):
        if row.name not in values or float(values[row.name]) == row.value:
            continue
        value = float(values[row.name])
        if (row.low is not None and value < row.low) or (row.high is not None and value > row.high):
            limits = " and ".join(
                f"{word} {row.shown(limit)}"
                for word, limit in (("at least", row.low), ("at most", row.high))
                if limit is not None
            )
            raise DimensionError(f"{row.name} is {limits}, not {row.shown(value)}")
        text = text[: row.start] + written(value, row.text).encode() + text[row.end :]
    if unknown := sorted(set(values) - set(known)):
        has = ", ".join(known) or "none"
        raise DimensionError(
            f"{', '.join(unknown)}: no dimension of the script. A dimension is a number named "
            f"once at the top level. The script has: {has}"
        )
    return text.decode()
