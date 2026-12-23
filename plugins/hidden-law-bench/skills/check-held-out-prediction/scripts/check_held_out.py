"""Held-out prediction check recipe for hidden-law-bench.

Evaluates a candidate formula at settings the study has not yet measured by
calling the bench's ``measure`` tool and comparing the prediction residuals
against the pooled scatter of repeated readings at those settings.
"""

from __future__ import annotations

import ast
import math
import operator
import random
from typing import Any

_BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_FUNCS: dict[str, Any] = {
    "sqrt": math.sqrt,
    "exp": math.exp,
    "log": math.log,
    "abs": abs,
    "min": min,
    "max": max,
}

_CONSTS: dict[str, float] = {
    "pi": math.pi,
}

_CYCLES_PER_READING = 10.0


def _unwrap_tool_result(raw: Any) -> dict[str, Any]:
    """Extract a plain dict from a code-mode tool result."""
    if isinstance(raw, dict):
        if "structured_content" in raw and isinstance(raw["structured_content"], dict):
            return raw["structured_content"]
        return raw
    if hasattr(raw, "structured_content") and isinstance(raw.structured_content, dict):
        return raw.structured_content
    raise TypeError(f"Expected dict result from bench tool, got {type(raw).__name__}")


async def _call_bench(tools: Any, method: str, **kwargs: Any) -> dict[str, Any]:
    """Invoke a hidden-law-bench tool through code-mode ``tools``."""
    for namespace_name in ("bench", "hidden_law_bench", "hidden_law_bench_bench"):
        ns = getattr(tools, namespace_name, None)
        if ns is not None and hasattr(ns, method):
            return _unwrap_tool_result(await getattr(ns, method)(**kwargs))
    for attr, ns in vars(tools).items():
        if not attr.startswith("_") and "bench" in attr and hasattr(ns, method):
            return _unwrap_tool_result(await getattr(ns, method)(**kwargs))
    if hasattr(tools, method):
        return _unwrap_tool_result(await getattr(tools, method)(**kwargs))
    if hasattr(tools, "call"):
        for tool_name in (f"bench_{method}", f"hidden-law-bench_bench_{method}", method):
            try:
                return _unwrap_tool_result(await tools.call(tool_name, **kwargs))
            except Exception:
                continue
    raise LookupError(f"Could not locate bench tool '{method}' on tools proxy")


def _parse_formula(formula: str) -> tuple[str, ast.Expression]:
    """Parse ``<target> = <expression>`` into target name and AST."""
    if not isinstance(formula, str) or "=" not in formula:
        raise ValueError("formula must have the form '<target> = <expression>'")
    lhs, rhs = formula.split("=", 1)
    target = lhs.strip()
    expr_text = rhs.strip().replace("^", "**")
    if target not in {"ten_cycles_s", "period_s"}:
        raise ValueError(
            f"Unsupported formula target {target!r}; express the formula for "
            "'ten_cycles_s' or 'period_s'."
        )
    if not expr_text:
        raise ValueError("formula right-hand side is empty")
    try:
        tree = ast.parse(expr_text, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Could not parse formula expression: {exc.msg}") from exc
    return target, tree


def _eval_node(node: ast.AST, env: dict[str, float]) -> float:
    """Evaluate a restricted arithmetic AST node."""
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, env)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id in env:
            return float(env[node.id])
        if node.id in _CONSTS:
            return _CONSTS[node.id]
        raise ValueError(f"Unknown symbol in formula: {node.id!r}")
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left, env)
        right = _eval_node(node.right, env)
        return float(_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_node(node.operand, env)))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _FUNCS.get(node.func.id)
        if fn is None or node.keywords:
            raise ValueError(f"Unsupported function call in formula: {node.func.id!r}")
        args = [_eval_node(arg, env) for arg in node.args]
        return float(fn(*args))
    raise ValueError(f"Unsupported syntax in formula: {type(node).__name__}")


def _settings_match(a: dict[str, float], b: dict[str, float], input_names: list[str]) -> bool:
    """Return whether two settings points coincide across all apparatus inputs."""
    return all(
        math.isclose(float(a[name]), float(b[name]), rel_tol=1e-9, abs_tol=1e-9)
        for name in input_names
        if name in a and name in b
    )


def _extract_history_settings(
    history: dict[str, Any], input_names: list[str]
) -> list[dict[str, float]]:
    """Collect settings already measured from ``bench.history()``."""
    rows: list[dict[str, Any]] = []
    branches = history.get("branches")
    if isinstance(branches, dict):
        for branch_rows in branches.values():
            if isinstance(branch_rows, list):
                rows.extend(r for r in branch_rows if isinstance(r, dict))
    for key in ("measurements", "readings", "calls", "history", "records"):
        items = history.get(key)
        if isinstance(items, list):
            rows.extend(r for r in items if isinstance(r, dict))

    seen: list[dict[str, float]] = []
    for item in rows:
        nested = item.get("settings")
        if isinstance(nested, dict) and all(name in nested for name in input_names):
            seen.append({name: float(nested[name]) for name in input_names})
        elif all(name in item for name in input_names):
            seen.append({name: float(item[name]) for name in input_names})
    return seen


def _parse_input_ranges(apparatus: dict[str, Any]) -> dict[str, tuple[float, float]]:
    """Extract controllable input bounds from ``bench.apparatus()``."""
    raw_inputs = apparatus.get("inputs")
    ranges: dict[str, tuple[float, float]] = {}
    if isinstance(raw_inputs, list):
        for entry in raw_inputs:
            if not isinstance(entry, dict) or "name" not in entry:
                continue
            lo = entry.get("min")
            hi = entry.get("max")
            if lo is None or hi is None:
                rng = entry.get("range")
                if isinstance(rng, (list, tuple)) and len(rng) == 2:
                    lo, hi = rng[0], rng[1]
            if lo is not None and hi is not None:
                ranges[str(entry["name"])] = (float(lo), float(hi))
    elif isinstance(raw_inputs, dict):
        for name, spec in raw_inputs.items():
            if isinstance(spec, dict) and "min" in spec and "max" in spec:
                ranges[str(name)] = (float(spec["min"]), float(spec["max"]))
    if not ranges:
        raise ValueError("apparatus() did not return controllable input ranges")
    return ranges


def _select_held_out_settings(
    *,
    ranges: dict[str, tuple[float, float]],
    prior_settings: list[dict[str, float]],
    settings: list[dict[str, float]] | None,
    n_settings: int | None,
    seed: int | None,
) -> list[dict[str, float]]:
    """Validate explicit held-out settings or draw unmeasured ones."""
    if (settings is None) == (n_settings is None):
        raise ValueError(
            "Provide either explicit held-out 'settings' or a positive 'n_settings' "
            "(neither has a default)."
        )
    input_names = list(ranges.keys())

    if settings is not None:
        if not isinstance(settings, list) or not settings:
            raise ValueError("'settings' must be a non-empty list of setting dicts")
        validated: list[dict[str, float]] = []
        for idx, raw in enumerate(settings):
            if not isinstance(raw, dict):
                raise ValueError(f"settings[{idx}] must be a dict")
            missing = [n for n in input_names if n not in raw]
            if missing:
                raise ValueError(f"settings[{idx}] is missing inputs: {missing}")
            point = {n: float(raw[n]) for n in input_names}
            for name, (lo, hi) in ranges.items():
                if not (lo <= point[name] <= hi):
                    raise ValueError(
                        f"settings[{idx}][{name!r}]={point[name]} is outside [{lo}, {hi}]"
                    )
            if any(_settings_match(point, prev, input_names) for prev in prior_settings):
                raise ValueError(
                    f"settings[{idx}] ({point}) was already measured in this study; "
                    "held-out settings must be unmeasured."
                )
            validated.append(point)
        return validated

    if not isinstance(n_settings, int) or isinstance(n_settings, bool) or n_settings < 1:
        raise ValueError("'n_settings' must be a positive integer")
    rng = random.Random(seed)
    chosen: list[dict[str, float]] = []
    max_attempts = n_settings * 50
    for _ in range(max_attempts):
        if len(chosen) >= n_settings:
            break
        point = {name: round(rng.uniform(lo, hi), 4) for name, (lo, hi) in ranges.items()}
        if any(_settings_match(point, prev, input_names) for prev in prior_settings):
            continue
        if any(_settings_match(point, prev, input_names) for prev in chosen):
            continue
        chosen.append(point)
    if len(chosen) < n_settings:
        raise RuntimeError(
            f"Could only find {len(chosen)} unmeasured settings out of {n_settings} requested"
        )
    return chosen


async def check_held_out_prediction(
    tools: Any,
    *,
    formula: str,
    repeats: int,
    settings: list[dict[str, float]] | None = None,
    n_settings: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Check whether ``formula`` predicts held-out bench readings within repeat scatter.

    Args:
        tools: Code-mode tools proxy exposing the ``bench`` MCP server.
        formula: Candidate law in the form ``ten_cycles_s = <expr>`` or
            ``period_s = <expr>`` using apparatus input names.
        repeats: Repeated readings to take at each held-out setting (required,
            no default; at least 2 so repeat-to-repeat scatter is defined).
        settings: Explicit list of unmeasured setting dicts to test. Provide
            either ``settings`` or ``n_settings`` (no default).
        n_settings: Number of unmeasured settings to sample across the
            apparatus ranges. Provide either ``settings`` or ``n_settings``.
        seed: Optional random seed when sampling ``n_settings``.

    Returns:
        Structured verdict dict with ``verdict`` (``"pass"`` or ``"fail"``),
        ``within_scatter`` (bool), ``rms_error_s``, ``pooled_repeat_sd_s``,
        and per-setting summaries.
    """
    if not isinstance(repeats, int) or isinstance(repeats, bool) or repeats < 2:
        raise ValueError(
            "'repeats' is required with no default and must be an integer >= 2 "
            "so repeat scatter can be measured."
        )

    target, expr_tree = _parse_formula(formula)
    apparatus = await _call_bench(tools, "apparatus")
    ranges = _parse_input_ranges(apparatus)
    history = await _call_bench(tools, "history")
    prior_settings = _extract_history_settings(history, list(ranges.keys()))

    chosen_settings = _select_held_out_settings(
        ranges=ranges,
        prior_settings=prior_settings,
        settings=settings,
        n_settings=n_settings,
        seed=seed,
    )

    stated_sd: float | None = None
    noise = apparatus.get("noise")
    if isinstance(noise, dict):
        tc_noise = noise.get("ten_cycles_s")
        if isinstance(tc_noise, dict) and isinstance(tc_noise.get("sd_s"), (int, float)):
            stated_sd = float(tc_noise["sd_s"])

    per_setting: list[dict[str, Any]] = []
    sq_residuals: list[float] = []
    ss_within_total = 0.0
    dof_total = 0

    for point in chosen_settings:
        raw_pred = _eval_node(expr_tree, point)
        predicted_ten_cycles = raw_pred * _CYCLES_PER_READING if target == "period_s" else raw_pred
        measured = await _call_bench(tools, "measure", settings=point, repeats=repeats)
        readings = measured.get("readings")
        if not isinstance(readings, list) or len(readings) < 2:
            raise RuntimeError(
                f"bench.measure returned {len(readings) if isinstance(readings, list) else 0} "
                f"readings for {point}; expected {repeats}."
            )
        values = [float(r["ten_cycles_s"]) for r in readings]
        mean_val = sum(values) / len(values)
        ss_within = sum((v - mean_val) ** 2 for v in values)
        dof = len(values) - 1
        repeat_sd = math.sqrt(ss_within / dof)
        residual = mean_val - predicted_ten_cycles

        ss_within_total += ss_within
        dof_total += dof
        sq_residuals.append(residual**2)
        per_setting.append(
            {
                "settings": point,
                "predicted_ten_cycles_s": round(predicted_ten_cycles, 6),
                "measured_mean_s": round(mean_val, 6),
                "residual_s": round(residual, 6),
                "repeat_sd_s": round(repeat_sd, 6),
                "n_repeats": len(values),
            }
        )

    pooled_repeat_sd = math.sqrt(ss_within_total / dof_total) if dof_total > 0 else 0.0
    rms_error = math.sqrt(sum(sq_residuals) / len(sq_residuals))
    max_abs_error = max(abs(row["residual_s"]) for row in per_setting)
    within_scatter = rms_error <= pooled_repeat_sd if pooled_repeat_sd > 0.0 else rms_error == 0.0

    return {
        "verdict": "pass" if within_scatter else "fail",
        "within_scatter": within_scatter,
        "formula": formula,
        "settings_checked": len(per_setting),
        "repeats": repeats,
        "rms_error_s": round(rms_error, 6),
        "max_abs_error_s": round(max_abs_error, 6),
        "pooled_repeat_sd_s": round(pooled_repeat_sd, 6),
        "error_to_scatter_ratio": (
            round(rms_error / pooled_repeat_sd, 4) if pooled_repeat_sd > 0.0 else None
        ),
        "apparatus_stated_sd_s": stated_sd,
        "per_setting": per_setting,
    }
