# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "pyarrow>=14.0"]
# ///
"""Test whether a numeric column equals the output of a random number generator.

Given a column of deposited values, search the generators, seeds, transforms,
orderings and stream offsets named in the arguments for a combination under which
the generator's output equals the column to the digits deposited. Nothing is
searched that the arguments do not name, and the result repeats everything that
was tried, so "no match" says exactly what was ruled out::

    uv run --no-project SCRIPT --values DATA.csv --column NAME \
        --generators numpy.legacy.normal,numpy.generator.normal \
        --seeds 0..100,1234 --transforms affine --out RESULT.json

``--list`` prints the generators, transforms and orderings that ship. A generator
is one adapter in ``GENERATORS``: a function from a seed and a count to that
many draws, and a template for the expression that makes them. Another
generator is added as one more entry.

A match is exact, not statistical. For a candidate stream ``x`` and a transform
with free scale and shift, the script decides whether any scale and shift exist
for which every value of the column equals the transformed draw once rounded to
the column's deposited digits. The matched expression is then evaluated and
compared with the column again before it is reported.

The result (JSON, on stdout and in ``--out``) has ``matched`` and its negation
``no_match``, ``tried``, and for a match ``expression``, ``generator``, ``seed``,
``transform``, ``ordering``, ``offset``, ``scale``, ``shift`` and ``digits``. Exit
status: 0 the search ran (or no match with ``--fail-on-match``), 1 a generator
matched when ``--fail-on-match`` is set, 2 the arguments or the column could not
be used.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import numpy as np

_GOLDEN = (math.sqrt(5.0) - 1.0) / 2.0


@dataclass(frozen=True)
class Generator:
    """One generator adapter: how to draw, and the expression that draws the same."""

    name: str
    draw: Callable[[int, int], np.ndarray]
    expression: str  # format fields: seed, count
    note: str


def _python_stream(method: str) -> Callable[[int, int], np.ndarray]:
    def draw(seed: int, count: int) -> np.ndarray:
        rng = random.Random(seed)
        if method == "gauss":
            return np.array([rng.gauss(0.0, 1.0) for _ in range(count)])
        if method == "normalvariate":
            return np.array([rng.normalvariate(0.0, 1.0) for _ in range(count)])
        return np.array([rng.random() for _ in range(count)])

    return draw


GENERATORS: dict[str, Generator] = {
    g.name: g
    for g in (
        Generator(
            "numpy.legacy.normal",
            lambda seed, count: np.random.RandomState(seed).standard_normal(count),
            "numpy.random.RandomState({seed}).standard_normal({count})",
            "numpy.random.seed(s) then randn or normal (Mersenne Twister, legacy)",
        ),
        Generator(
            "numpy.legacy.uniform",
            lambda seed, count: np.random.RandomState(seed).random_sample(count),
            "numpy.random.RandomState({seed}).random_sample({count})",
            "numpy.random.seed(s) then rand, random or uniform",
        ),
        Generator(
            "numpy.legacy.exponential",
            lambda seed, count: np.random.RandomState(seed).standard_exponential(count),
            "numpy.random.RandomState({seed}).standard_exponential({count})",
            "numpy.random.seed(s) then exponential",
        ),
        Generator(
            "numpy.generator.normal",
            lambda seed, count: np.random.default_rng(seed).standard_normal(count),
            "numpy.random.default_rng({seed}).standard_normal({count})",
            "numpy.random.default_rng(s) then standard_normal or normal (PCG64)",
        ),
        Generator(
            "numpy.generator.uniform",
            lambda seed, count: np.random.default_rng(seed).random(count),
            "numpy.random.default_rng({seed}).random({count})",
            "numpy.random.default_rng(s) then random or uniform",
        ),
        Generator(
            "numpy.generator.exponential",
            lambda seed, count: np.random.default_rng(seed).standard_exponential(count),
            "numpy.random.default_rng({seed}).standard_exponential({count})",
            "numpy.random.default_rng(s) then standard_exponential or exponential",
        ),
        Generator(
            "python.random.gauss",
            _python_stream("gauss"),
            "(lambda r: [r.gauss(0.0, 1.0) for _ in range({count})])(random.Random({seed}))",
            "random.seed(s) then gauss",
        ),
        Generator(
            "python.random.normalvariate",
            _python_stream("normalvariate"),
            "(lambda r: [r.normalvariate(0.0, 1.0) for _ in range({count})])"
            "(random.Random({seed}))",
            "random.seed(s) then normalvariate",
        ),
        Generator(
            "python.random.uniform",
            _python_stream("random"),
            "(lambda r: [r.random() for _ in range({count})])(random.Random({seed}))",
            "random.seed(s) then random or uniform",
        ),
    )
}

# A transform maps a stream x to the column with a free scale and shift.
# "affine": column = shift + scale * x (covers the identity, a scaled and a shifted sample).
# "exp-affine": column = exp(shift + scale * x) (a log-normal from a normal stream, and so on).
TRANSFORMS: dict[str, str] = {
    "affine": "{shift} + {scale} * {x}",
    "exp-affine": "numpy.exp({shift} + {scale} * {x})",
}

# "as-drawn": the column keeps the order of the draws. "sorted": the column is the draws sorted.
ORDERINGS = ("as-drawn", "sorted")


class UsageError(Exception):
    """The arguments or the column cannot be used; nothing was searched."""


def parse_seeds(spec: str) -> list[int]:
    """Seeds from ``A..B`` ranges (both ends included) and single values, comma separated."""

    seeds: list[int] = []
    for part in (p.strip() for p in spec.split(",")):
        if not part:
            continue
        try:
            if ".." in part:
                first, last = (int(v) for v in part.split("..", 1))
                if last < first:
                    raise UsageError(f"seed range {part!r} runs backwards")
                seeds.extend(range(first, last + 1))
            else:
                seeds.append(int(part))
        except ValueError as exc:
            raise UsageError(f"seed {part!r} is not an integer or an A..B range") from exc
    if not seeds:
        raise UsageError("no seeds given")
    if any(s < 0 for s in seeds):
        raise UsageError("seeds must not be negative")
    return list(dict.fromkeys(seeds))


def _decimals(text: str) -> int:
    """Digits after the decimal point in a value as deposited."""

    try:
        exponent = Decimal(text.strip()).as_tuple().exponent
    except InvalidOperation as exc:
        raise UsageError(f"{text!r} is not a number") from exc
    if not isinstance(exponent, int):
        raise UsageError(f"{text!r} is not a finite number")
    return max(0, -exponent)


def _format_cell(value: object) -> str:
    """Format a deserialized table value as deposited text."""

    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return repr(float(value))


def read_column(path: Path, column: str | None) -> tuple[list[str], str]:
    """The column's values as deposited text, and a name for it.

    A ``.csv``, ``.tsv`` or ``.parquet`` file needs ``column`` (a header name, or
    a zero-based index). A ``.json`` file holds a list of numbers or of strings.
    Any other file is read as one value per line.
    """

    suffix = path.suffix.lower()
    if suffix in {".csv", ".tsv"}:
        if column is None:
            raise UsageError("--column is needed for a table")
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle, delimiter="\t" if suffix == ".tsv" else ","))
        if not rows:
            raise UsageError(f"{path} is empty")
        if column in rows[0]:
            index, body = rows[0].index(column), rows[1:]
        elif column.isdigit():
            index, body = int(column), rows
        else:
            raise UsageError(f"{path} has no column {column!r}; its header is {rows[0]}")
        values = [row[index].strip() for row in body if len(row) > index and row[index].strip()]
        return values, column
    if suffix == ".parquet":
        if column is None:
            raise UsageError("--column is needed for a parquet table")
        try:
            import pyarrow.parquet as pq
        except ImportError as exc:
            raise UsageError("pyarrow is required to read .parquet files") from exc
        table = pq.read_table(path)
        names = list(table.column_names)
        if column in names:
            selected = column
        elif column.isdigit() and int(column) < len(names):
            selected = names[int(column)]
        else:
            raise UsageError(f"{path} has no column {column!r}; its columns are {names}")
        raw_values = table.column(selected).to_pylist()
        values = [
            formatted
            for item in raw_values
            if item is not None and (formatted := _format_cell(item))
        ]
        return values, selected
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            if column is None or column not in data:
                raise UsageError(f"--column must name one of {sorted(data)}")
            data = data[column]
        return [v if isinstance(v, str) else repr(float(v)) for v in data], column or path.stem
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return lines, column or path.stem


def _bounds(
    values: np.ndarray, half_unit: float, transform: str
) -> tuple[np.ndarray, np.ndarray] | None:
    """Per-value lower and upper bounds on ``shift + scale * x`` for a match.

    A draw equals a deposited value when it rounds to it, so it lies within half
    a unit of the last deposited digit, widened by the floating point spacing of
    the value where that is larger.
    """

    slack = np.maximum(half_unit, 4.0 * np.spacing(np.abs(values)))
    low, high = values - slack, values + slack
    if transform == "affine":
        return low, high
    if np.any(low <= 0.0):
        return None  # the exponential of a real number is positive
    return np.log(low), np.log(high)


def cannot_fit(x: np.ndarray, low: np.ndarray, high: np.ndarray) -> bool:
    """True when no scale and shift can fit, decided from each value paired with the first.

    Subtracting the first value's bounds removes the shift, so every other value
    bounds the scale alone. When those bounds have no scale in common no line
    exists. The test only ever rejects: a stream it lets through is decided by
    ``feasible_line``.
    """

    step = x[1:] - x[0]
    usable = step != 0.0
    if not np.any(usable):
        return True
    step = step[usable]
    first = (low[1:][usable] - high[0]) / step
    second = (high[1:][usable] - low[0]) / step
    return bool(np.max(np.minimum(first, second)) > np.min(np.maximum(first, second)))


def _spread(scale: float, x: np.ndarray, low: np.ndarray, high: np.ndarray) -> float:
    """How far the bounds are from admitting a shift at this scale (<= 0 means one exists)."""

    return float(np.max(low - scale * x) - np.min(high - scale * x))


def feasible_line(x: np.ndarray, low: np.ndarray, high: np.ndarray) -> tuple[float, float] | None:
    """A scale and shift with ``low <= shift + scale * x <= high`` everywhere, or None.

    ``_spread`` is convex in the scale (a maximum of lines minus a minimum of
    lines), so its minimum over the scale is found by bracketing and golden
    section; a line exists exactly when that minimum is not positive.
    """

    if float(np.ptp(x)) == 0.0:
        return None
    middle = (low + high) / 2.0
    centred = x - x.mean()
    start = float(np.dot(centred, middle - middle.mean()) / np.dot(centred, centred))
    step = max(abs(start) * 1e-6, float(np.max(high - low)) / float(np.ptp(x)), 1e-300)
    left, right = start - step, start + step
    for _ in range(200):
        g_left, g_mid, g_right = (_spread(s, x, low, high) for s in (left, start, right))
        if g_left >= g_mid <= g_right:
            break
        if g_left < g_mid:
            left, start, right = left - 2 * (start - left), left, start
        else:
            left, start, right = start, right, right + 2 * (right - start)
    for _ in range(200):
        inner_left = right - _GOLDEN * (right - left)
        inner_right = left + _GOLDEN * (right - left)
        if _spread(inner_left, x, low, high) <= _spread(inner_right, x, low, high):
            right = inner_right
        else:
            left = inner_left
        if right - left <= 1e-15 * max(1.0, abs(left), abs(right)):
            break
    scale = (left + right) / 2.0
    best = min((s for s in (left, scale, right, start)), key=lambda s: _spread(s, x, low, high))
    if _spread(best, x, low, high) > 0.0:
        return None
    shift = (float(np.max(low - best * x)) + float(np.min(high - best * x))) / 2.0
    return best, shift


def _holds(scale: float, shift: float, x: np.ndarray, low: np.ndarray, high: np.ndarray) -> bool:
    line = shift + scale * x
    return bool(np.all(line >= low) and np.all(line <= high))


def _round_significant(value: float, digits: int) -> float:
    return float(f"{value:.{digits - 1}e}") if value else 0.0


def simplest_line(
    scale: float, shift: float, x: np.ndarray, low: np.ndarray, high: np.ndarray
) -> tuple[float, float]:
    """The scale and shift with the fewest digits that still match every value."""

    scales = [1.0, -1.0] + [_round_significant(scale, d) for d in range(1, 18)]
    shifts = [0.0] + [_round_significant(shift, d) for d in range(1, 18)]
    ranked = sorted(
        ((i + j, s, t) for i, s in enumerate(scales) for j, t in enumerate(shifts)),
        key=lambda row: row[0],
    )
    for _, candidate_scale, candidate_shift in ranked:
        if _holds(candidate_scale, candidate_shift, x, low, high):
            return candidate_scale, candidate_shift
    return scale, shift


def _number(value: float) -> str:
    return repr(int(value)) + ".0" if float(value).is_integer() else repr(float(value))


def _expression(
    generator: Generator,
    seed: int,
    count: int,
    offset: int,
    transform: str,
    ordering: str,
    scale: float,
    shift: float,
    digits: int,
) -> str:
    stream = f"numpy.asarray({generator.expression.format(seed=seed, count=count + offset)})"
    if offset:
        stream += f"[{offset}:]"
    body = TRANSFORMS[transform].format(shift=_number(shift), scale=_number(scale), x=stream)
    if ordering == "sorted":
        body = f"numpy.sort({body})"
    return f"numpy.round({body}, {digits})"


def _evaluate(expression: str) -> np.ndarray:
    """Evaluate an expression this script built, with numpy and random and nothing else."""

    scope = {"__builtins__": {"range": range}, "numpy": np, "random": random}
    return np.asarray(eval(expression, scope))  # noqa: S307 - built here, not read from input


def search(
    values_text: Sequence[str],
    *,
    generators: Sequence[str],
    seeds: Sequence[int],
    transforms: Sequence[str],
    orderings: Sequence[str] = ("as-drawn",),
    offsets: Sequence[int] = (0,),
    digits: int | None = None,
    column: str = "column",
) -> dict[str, Any]:
    """Search the named combinations for one that reproduces the column.

    Args:
        values_text: The column as deposited, one string per value.
        generators: Names in ``GENERATORS`` to try.
        seeds: Seeds to try with each generator.
        transforms: Names in ``TRANSFORMS`` to try.
        orderings: ``as-drawn``, ``sorted`` or both.
        offsets: How many draws precede the column in the stream (0 for none).
        digits: Deposited digits after the decimal point; read from the text when None.
        column: The column's name, repeated in the result.

    Returns:
        The result described in the module docstring.
    """

    for name, known, label in (
        (generators, GENERATORS, "generator"),
        (transforms, TRANSFORMS, "transform"),
        (orderings, ORDERINGS, "ordering"),
    ):
        unknown = [n for n in name if n not in known]
        if unknown or not name:
            raise UsageError(f"unknown or missing {label}: {unknown or 'none given'}")
    if any(o < 0 for o in offsets) or not offsets:
        raise UsageError("offsets must be zero or more")
    if len(values_text) < 3:
        raise UsageError("a column needs at least three values to be tested")
    found_digits = max(_decimals(v) for v in values_text) if digits is None else digits
    values = np.array([float(v) for v in values_text])
    if not np.all(np.isfinite(values)):
        raise UsageError("the column holds a value that is not finite")
    half_unit = 0.5 * 10.0**-found_digits
    count = len(values)
    tried = {
        "generators": list(generators),
        "seeds": len(seeds),
        "seed_values": _compact(seeds),
        "transforms": list(transforms),
        "orderings": list(orderings),
        "offsets": list(offsets),
        "combinations": len(generators)
        * len(seeds)
        * len(transforms)
        * len(orderings)
        * len(offsets),
    }
    result: dict[str, Any] = {
        "column": column,
        "values": count,
        "digits": found_digits,
        "tried": tried,
        "matched": False,
        "no_match": True,
    }
    targets: dict[tuple[str, str], tuple[np.ndarray, np.ndarray] | None] = {}
    for transform in transforms:
        for ordering in orderings:
            ordered = np.sort(values) if ordering == "sorted" else values
            targets[transform, ordering] = _bounds(ordered, half_unit, transform)
    longest = count + max(offsets)
    for generator_name in generators:
        generator = GENERATORS[generator_name]
        for seed in seeds:
            stream = generator.draw(seed, longest)
            for offset in offsets:
                drawn = stream[offset : offset + count]
                for ordering in orderings:
                    for transform in transforms:
                        bounds = targets[transform, ordering]
                        if bounds is None:
                            continue
                        match = _match(drawn, bounds, ordering)
                        if match is None:
                            continue
                        scale, shift = match
                        expression = _expression(
                            generator,
                            seed,
                            count,
                            offset,
                            transform,
                            ordering,
                            scale,
                            shift,
                            found_digits,
                        )
                        target = np.sort(values) if ordering == "sorted" else values
                        produced = _evaluate(expression)
                        if produced.shape != target.shape or not np.all(
                            np.abs(produced - target) <= 4.0 * np.spacing(np.abs(target))
                        ):
                            continue
                        result.update(
                            matched=True,
                            no_match=False,
                            generator=generator_name,
                            generator_note=generator.note,
                            seed=seed,
                            transform=transform,
                            ordering=ordering,
                            offset=offset,
                            scale=scale,
                            shift=shift,
                            expression=expression,
                        )
                        return result
    return result


def _match(
    drawn: np.ndarray, bounds: tuple[np.ndarray, np.ndarray], ordering: str
) -> tuple[float, float] | None:
    """The simplest scale and shift under which ``drawn`` fits the bounds, or None."""

    low, high = bounds
    candidates = [drawn] if ordering == "as-drawn" else [np.sort(drawn), np.sort(drawn)[::-1]]
    for x in candidates:
        if cannot_fit(x, low, high):
            continue
        line = feasible_line(x, low, high)
        if line is not None:
            return simplest_line(*line, x, low, high)
    return None


def _compact(seeds: Sequence[int]) -> str:
    """Seeds written back as ranges, as they were given."""

    parts: list[str] = []
    start = previous = seeds[0]
    for seed in list(seeds[1:]) + [None]:  # type: ignore[list-item]
        if seed is not None and seed == previous + 1:
            previous = seed
            continue
        parts.append(str(start) if start == previous else f"{start}..{previous}")
        if seed is not None:
            start = previous = seed
    return ",".join(parts)


def _listing() -> dict[str, Any]:
    return {
        "generators": {name: g.note for name, g in GENERATORS.items()},
        "transforms": {
            "affine": "column = shift + scale * draws",
            "exp-affine": "column = exp(shift + scale * draws)",
        },
        "orderings": list(ORDERINGS),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--list", action="store_true", help="print what ships and exit")
    parser.add_argument("--values", type=Path, help="the file that holds the column")
    parser.add_argument("--column", help="header name, or zero-based index without a header")
    parser.add_argument("--generators", help="comma separated names from --list")
    parser.add_argument("--seeds", help="comma separated seeds and A..B ranges")
    parser.add_argument("--transforms", help="comma separated: affine, exp-affine")
    parser.add_argument("--orderings", default="as-drawn", help="as-drawn, sorted or both")
    parser.add_argument("--offsets", default="0", help="draws before the column, e.g. 0,100")
    parser.add_argument("--digits", type=int, help="deposited decimals, when the file hides them")
    parser.add_argument("--out", type=Path, help="also write the result here")
    parser.add_argument(
        "--fail-on-match",
        action="store_true",
        help="exit 1 when a generator matches and 0 when no match is found",
    )
    args = parser.parse_args(argv)
    if args.list:
        print(json.dumps(_listing(), indent=2))
        return 0
    try:
        missing = [
            flag
            for flag in ("values", "generators", "seeds", "transforms")
            if getattr(args, flag) is None
        ]
        if missing:
            raise UsageError("missing --" + ", --".join(missing))
        values_text, name = read_column(args.values, args.column)
        result = search(
            values_text,
            generators=[g.strip() for g in args.generators.split(",") if g.strip()],
            seeds=parse_seeds(args.seeds),
            transforms=[t.strip() for t in args.transforms.split(",") if t.strip()],
            orderings=[o.strip() for o in args.orderings.split(",") if o.strip()],
            offsets=[int(o) for o in args.offsets.split(",") if o.strip()],
            digits=args.digits,
            column=name,
        )
    except (UsageError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    result["source"] = str(args.values)
    text = json.dumps(result, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    if args.fail_on_match:
        return 1 if result["matched"] else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
