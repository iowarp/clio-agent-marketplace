"""Run-as-configured check recipe for clio-relay JARVIS package runs.

Reads a completed job with ``describe(job=...)``, inspects the settings the run
wrote and the outputs named by the package's contract, and returns a structured
verdict on whether the run completed with the parameters and outputs asked for.
"""

from __future__ import annotations

import fnmatch
import json
import math
import posixpath
from typing import Any

_COMPLETED_STATES = frozenset({"completed", "succeeded", "success", "done", "ok", "finished"})
_IN_PROGRESS_STATES = frozenset(
    {"pending", "queued", "running", "submitted", "starting", "in_progress", "active"}
)


def _unwrap_tool_result(raw: Any) -> Any:
    """Extract a plain payload from a code-mode tool result."""
    if isinstance(raw, dict):
        if "structured_content" in raw and raw["structured_content"] is not None:
            return raw["structured_content"]
        return raw
    if hasattr(raw, "structured_content") and raw.structured_content is not None:
        return raw.structured_content
    return raw


async def _call_relay(tools: Any, method: str, **kwargs: Any) -> Any:
    """Invoke a clio-relay read-only tool through code-mode ``tools``."""
    for namespace_name in ("relay", "clio_relay", "clio_relay_relay"):
        ns = getattr(tools, namespace_name, None)
        if ns is not None and hasattr(ns, method):
            return _unwrap_tool_result(await getattr(ns, method)(**kwargs))
    for attr, ns in vars(tools).items():
        if not attr.startswith("_") and "relay" in attr and hasattr(ns, method):
            return _unwrap_tool_result(await getattr(ns, method)(**kwargs))
    if hasattr(tools, method):
        return _unwrap_tool_result(await getattr(tools, method)(**kwargs))
    if hasattr(tools, "call"):
        for tool_name in (f"relay_{method}", f"clio-relay_relay_{method}", method):
            try:
                return _unwrap_tool_result(await tools.call(tool_name, **kwargs))
            except Exception:
                continue
    raise LookupError(f"Could not locate relay tool '{method}' on tools proxy")


def _extract_job_body(described: Any) -> dict[str, Any]:
    """Normalize ``describe(job=...)`` into a top-level dict."""
    if isinstance(described, dict):
        return described
    raise TypeError(f"Expected dict from describe(job=...), got {type(described).__name__}")


def _pick_first(mapping: dict[str, Any], *keys: str) -> Any:
    """Return the first non-None value for ``keys`` on ``mapping`` or ``mapping['result']``."""
    sources = [mapping]
    res = mapping.get("result")
    if isinstance(res, dict):
        sources.append(res)
    for src in sources:
        for key in keys:
            val = src.get(key)
            if val is not None:
                return val
    return None


def _extract_package_name(job_doc: dict[str, Any]) -> str | None:
    """Infer the JARVIS package name from a job description."""
    steps = job_doc.get("steps")
    if isinstance(steps, list) and steps:
        non_service = [
            s
            for s in steps
            if isinstance(s, dict) and not s.get("service") and isinstance(s.get("package"), str)
        ]
        chosen = non_service[0] if non_service else (steps[0] if isinstance(steps[0], dict) else {})
        pkg_name = chosen.get("package")
        if isinstance(pkg_name, str) and pkg_name.strip():
            return pkg_name.strip()
    job_card = job_doc.get("job")
    if isinstance(job_card, dict) and isinstance(job_card.get("components"), list):
        for comp in job_card["components"]:
            if (
                isinstance(comp, dict)
                and comp.get("role") != "service"
                and isinstance(comp.get("package"), str)
                and comp["package"].strip()
            ):
                return comp["package"].strip()
    for src in (job_doc, job_doc.get("result"), job_doc.get("spec")):
        if not isinstance(src, dict):
            continue
        pkg = src.get("package")
        if isinstance(pkg, str) and pkg.strip():
            return pkg.strip()
        if isinstance(pkg, dict) and isinstance(pkg.get("name"), str):
            return pkg["name"].strip()
        pkgs = src.get("packages")
        if isinstance(pkgs, list) and pkgs:
            first = pkgs[0]
            if isinstance(first, str) and first.strip():
                return first.strip()
            if isinstance(first, dict) and isinstance(first.get("name"), str):
                return first["name"].strip()
    return None


def _extract_spec_parameters(job_doc: dict[str, Any]) -> dict[str, Any]:
    """Extract submitted parameters from ``describe(job=...)`` if present."""
    for src in (job_doc, job_doc.get("result"), job_doc.get("spec")):
        if not isinstance(src, dict):
            continue
        pkg = src.get("package")
        if isinstance(pkg, dict) and isinstance(pkg.get("parameters"), dict):
            return dict(pkg["parameters"])
        if isinstance(src.get("parameters"), dict):
            return dict(src["parameters"])
        pkgs = src.get("packages")
        if isinstance(pkgs, list) and pkgs and isinstance(pkgs[0], dict):
            params = pkgs[0].get("parameters")
            if isinstance(params, dict):
                return dict(params)
    for key, subkey in (("steps", "parameters"), ("steps", "config")):
        rows = job_doc.get(key)
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict) and isinstance(row.get(subkey), dict):
                    return dict(row[subkey])
    return {}


def _normalize_outputs(raw_outputs: Any) -> list[dict[str, Any]]:
    """Normalize job output descriptors into a uniform list of dicts."""
    items: list[dict[str, Any]] = []
    if isinstance(raw_outputs, list):
        for entry in raw_outputs:
            if isinstance(entry, str):
                items.append({"name": posixpath.basename(entry), "path": entry})
            elif isinstance(entry, dict):
                items.append(dict(entry))
    elif isinstance(raw_outputs, dict):
        for key, val in raw_outputs.items():
            if isinstance(val, str):
                items.append({"name": str(key), "path": val})
            elif isinstance(val, dict):
                row = dict(val)
                row.setdefault("name", str(key))
                items.append(row)
    return items


def _find_contract_outputs(site_doc: Any, package_name: str) -> list[dict[str, str]]:
    """Extract declared outputs for ``package_name`` from ``describe(site=...)``."""
    if not isinstance(site_doc, dict):
        return []
    raw_pkgs = site_doc.get("packages")
    if raw_pkgs is None and isinstance(site_doc.get("result"), dict):
        raw_pkgs = site_doc["result"].get("packages")

    candidates: list[dict[str, Any]] = []
    if isinstance(raw_pkgs, list):
        candidates = [p for p in raw_pkgs if isinstance(p, dict)]
    elif isinstance(raw_pkgs, dict):
        for name, spec in raw_pkgs.items():
            if isinstance(spec, dict):
                row = dict(spec)
                row.setdefault("name", str(name))
                candidates.append(row)

    short_target = package_name.rsplit(".", 1)[-1]
    matched: dict[str, Any] | None = None
    for pkg in candidates:
        name = str(pkg.get("name") or "")
        if name == package_name or name.rsplit(".", 1)[-1] == short_target:
            matched = pkg
            if name == package_name:
                break
    if matched is None:
        return []

    raw_outs = matched.get("outputs")
    declared: list[dict[str, str]] = []
    if isinstance(raw_outs, list):
        for item in raw_outs:
            if isinstance(item, str):
                declared.append({"name": item, "path": item, "role": "", "path_kind": ""})
            elif isinstance(item, dict):
                name = str(item.get("name") or item.get("path") or item.get("role") or "")
                path = str(item.get("path") or item.get("glob") or item.get("name") or "")
                if name or path:
                    declared.append(
                        {
                            "name": name or path,
                            "path": path or name,
                            "role": str(item.get("role") or ""),
                            "path_kind": str(item.get("path_kind") or ""),
                        }
                    )
    elif isinstance(raw_outs, dict):
        for key, val in raw_outs.items():
            if isinstance(val, str):
                declared.append({"name": str(key), "path": val, "role": "", "path_kind": ""})
            elif isinstance(val, dict):
                path = str(val.get("path") or val.get("glob") or key)
                declared.append(
                    {
                        "name": str(key),
                        "path": path,
                        "role": str(val.get("role") or ""),
                        "path_kind": str(val.get("path_kind") or ""),
                    }
                )
    return declared


def _extract_file_text(read_result: Any) -> str | None:
    """Pull text content out of a ``files_read(op='read')`` response."""
    if isinstance(read_result, str):
        return read_result
    if isinstance(read_result, dict):
        for key in ("content", "text", "data"):
            val = read_result.get(key)
            if isinstance(val, str):
                return val
        res = read_result.get("result")
        if isinstance(res, dict):
            for key in ("content", "text", "data"):
                val = res.get(key)
                if isinstance(val, str):
                    return val
    return None


def _extract_list_entries(list_result: Any) -> list[dict[str, Any]]:
    """Pull directory entries out of a ``files_read(op='list')`` response."""
    sources = [list_result]
    if isinstance(list_result, dict) and isinstance(list_result.get("result"), dict):
        sources.append(list_result["result"])
    for src in sources:
        if not isinstance(src, dict):
            continue
        for key in ("entries", "files", "items"):
            val = src.get(key)
            if isinstance(val, list):
                rows: list[dict[str, Any]] = []
                for item in val:
                    if isinstance(item, str):
                        rows.append({"name": posixpath.basename(item.rstrip("/")), "path": item})
                    elif isinstance(item, dict):
                        row = dict(item)
                        rpath = row.get("path")
                        if not row.get("name") and isinstance(rpath, str) and rpath:
                            row["name"] = posixpath.basename(rpath.rstrip("/"))
                        rows.append(row)
                return rows
    return []


def _extract_written_parameters(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract parameter map from a parsed JSON run-result or settings file."""
    for key in ("parameters", "params", "settings", "config", "inputs"):
        val = payload.get(key)
        if isinstance(val, dict):
            return dict(val)
    return dict(payload)


def _values_equal(expected: Any, actual: Any) -> bool:
    """Compare parameter values across JSON numeric and string representations."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected is actual
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return math.isclose(float(expected), float(actual), rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.strip() == actual.strip()
    return expected == actual


def _lookup_param(params: dict[str, Any], key: str) -> tuple[bool, Any]:
    """Look up ``key`` in ``params`` with exact match first, then case-insensitive."""
    if key in params:
        return True, params[key]
    lowered = key.lower()
    for k, v in params.items():
        if str(k).lower() == lowered:
            return True, v
    return False, None


async def _load_run_settings(
    tools: Any,
    *,
    site: str | None,
    job_outputs: list[dict[str, Any]],
    run_dirs: list[str],
) -> tuple[dict[str, Any], str, str | None]:
    """Read settings written by the run (``clio-run-result.json`` or settings JSON)."""
    if not site:
        return {}, "none", None

    candidate_paths: list[tuple[str, str]] = []
    for out in job_outputs:
        path = str(out.get("path") or "")
        name = str(out.get("name") or posixpath.basename(path))
        role = str(out.get("role") or "")
        if not path:
            continue
        if name == "clio-run-result.json" or role == "run-result":
            candidate_paths.insert(0, (path, "run_result"))
        elif name.endswith("settings.json") or name.endswith("config.json"):
            candidate_paths.append((path, "settings_file"))

    if not candidate_paths:
        for folder in run_dirs:
            try:
                listing = await _call_relay(tools, "files_read", site=site, op="list", path=folder)
            except Exception:
                continue
            for entry in _extract_list_entries(listing):
                ename = str(entry.get("name") or "")
                epath = str(entry.get("path") or posixpath.join(folder, ename))
                if ename == "clio-run-result.json":
                    candidate_paths.insert(0, (epath, "run_result"))
                elif ename.endswith("settings.json") or ename.endswith("config.json"):
                    candidate_paths.append((epath, "settings_file"))

    for path, source_kind in candidate_paths:
        try:
            raw = await _call_relay(tools, "files_read", site=site, op="read", path=path)
        except Exception:
            continue
        text = _extract_file_text(raw)
        if not text:
            continue
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return _extract_written_parameters(parsed), source_kind, path

    return {}, "none", None


def _is_optional_unrequested_output(
    requirement: dict[str, str],
    expected_parameters: dict[str, Any],
    effective_params: dict[str, Any],
) -> bool:
    """Return True when ``requirement`` is a conditional restart/checkpoint output not enabled."""
    req_role = (requirement.get("role") or "").lower()
    req_name = (requirement.get("name") or "").lower()
    req_path = requirement.get("path") or ""
    req_base = posixpath.basename(req_path.rstrip("/")).lower() if req_path else ""
    is_checkpoint = req_role in ("restart", "checkpoint") or (
        req_name == "checkpoint" and (not req_base or req_base in ("ckpt.bp", "checkpoint", "ckpt"))
    )
    if not is_checkpoint:
        return False
    if "checkpoint" in expected_parameters or "checkpoint_freq" in expected_parameters:
        req_ckpt = expected_parameters.get("checkpoint")
        req_freq = expected_parameters.get("checkpoint_freq")
        if req_ckpt is not None:
            return not bool(req_ckpt)
        return not bool(req_freq)
    if "checkpoint" in effective_params:
        return not bool(effective_params["checkpoint"])
    if "checkpoint_freq" in effective_params:
        return not bool(effective_params["checkpoint_freq"])
    return True


def _match_output(
    requirement: dict[str, str],
    job_outputs: list[dict[str, Any]],
    dir_entries: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Match a contract-named output against job outputs or directory entries."""
    req_name = requirement.get("name", "")
    req_path = requirement.get("path", "")
    req_role = requirement.get("role", "")
    req_base = posixpath.basename(req_path.rstrip("/")) if req_path else req_name
    is_glob = requirement.get("path_kind") == "glob" or "*" in req_base or "?" in req_base

    for pool in (job_outputs, dir_entries):
        for item in pool:
            iname = str(item.get("name") or "")
            ipath = str(item.get("path") or "")
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            irole = str(item.get("role") or meta.get("role") or "")
            ibase = posixpath.basename(ipath.rstrip("/")) if ipath else iname
            if (
                (req_role and irole and req_role == irole)
                or (req_name and iname and req_name == iname)
                or (req_path and ipath and (ipath == req_path or ipath.endswith("/" + req_path)))
                or (req_base and ibase and req_base == ibase)
                or (is_glob and req_base and ibase and fnmatch.fnmatchcase(ibase, req_base))
            ):
                return item
    return None


async def _stat_nonempty(tools: Any, site: str, path: str) -> tuple[bool, bool, int | None]:
    """Return ``(exists, nonempty, size_bytes)`` for ``path`` on ``site``."""
    try:
        st = await _call_relay(tools, "files_read", site=site, op="stat", path=path)
    except Exception:
        return False, False, None
    doc = st.get("result") if isinstance(st, dict) and isinstance(st.get("result"), dict) else st
    if not isinstance(doc, dict):
        return False, False, None
    exists = bool(doc.get("exists", True)) and doc.get("kind") not in ("broken_link", "unreadable")
    if not exists:
        return False, False, None
    is_dir = bool(
        doc.get("is_dir")
        or doc.get("type") in ("dir", "directory")
        or doc.get("kind") in ("dir", "directory")
    )
    size = doc.get("size")
    if is_dir:
        try:
            listing = await _call_relay(tools, "files_read", site=site, op="list", path=path)
            entries = _extract_list_entries(listing)
            return True, len(entries) > 0, None
        except Exception:
            return True, True, None
    if isinstance(size, (int, float)):
        return True, size > 0, int(size)
    return True, True, None


async def check_run_as_configured(
    tools: Any,
    *,
    job: str,
    expected_parameters: dict[str, Any],
    expected_outputs: list[str] | None = None,
    site: str | None = None,
    package: str | None = None,
) -> dict[str, Any]:
    """Check that a JARVIS package run completed with the requested parameters and outputs.

    Args:
        tools: Code-mode tools proxy exposing the ``relay`` MCP server.
        job: Operation id returned by ``relay.run`` (passed to ``describe(job=...)``).
        expected_parameters: Non-empty mapping of parameter names to the values
            the run was asked to use.
        expected_outputs: Optional list of additional output names or paths to
            verify alongside the outputs declared by the package's contract.
        site: Optional site id (inferred from ``describe(job=...)`` when omitted).
        package: Optional JARVIS package name (inferred from ``describe(job=...)``
            when omitted).

    Returns:
        Structured verdict dict with ``verdict`` (``"pass"``, ``"fail"``, or
        ``"inconclusive"``), completion state, parameter checks, and output checks.
    """
    if not isinstance(job, str) or not job.strip():
        raise ValueError("'job' must be a non-empty operation id string")
    if not isinstance(expected_parameters, dict) or not expected_parameters:
        raise ValueError("'expected_parameters' must be a non-empty dict of requested parameters")

    job_doc = _extract_job_body(await _call_relay(tools, "describe", job=job))
    raw_state = str(_pick_first(job_doc, "state", "status") or "").strip().lower()
    resolved_site = site or _pick_first(job_doc, "site", "site_id")
    resolved_site = str(resolved_site) if resolved_site is not None else None
    resolved_package = package or _extract_package_name(job_doc)

    if raw_state in _IN_PROGRESS_STATES:
        return {
            "verdict": "inconclusive",
            "completed": False,
            "job": job,
            "job_state": raw_state,
            "site": resolved_site,
            "package": resolved_package,
            "reasons": [f"Job is still in state '{raw_state}'."],
        }

    completed = raw_state in _COMPLETED_STATES
    job_outputs = _normalize_outputs(_pick_first(job_doc, "outputs"))

    run_dirs: list[str] = []
    for key in ("run_dir", "output_dir", "work_dir", "outputs_dir"):
        val = _pick_first(job_doc, key)
        if isinstance(val, str) and val.strip() and val not in run_dirs:
            run_dirs.append(val.strip())
    for out in job_outputs:
        path = str(out.get("path") or "")
        if path:
            parent = posixpath.dirname(path.rstrip("/"))
            if parent and parent not in run_dirs:
                run_dirs.append(parent)

    written_params, settings_source, settings_path = await _load_run_settings(
        tools, site=resolved_site, job_outputs=job_outputs, run_dirs=run_dirs
    )
    spec_params = _extract_spec_parameters(job_doc)
    effective_params = written_params if written_params else spec_params
    if not written_params and spec_params:
        settings_source = "job_spec"

    parameter_checks: list[dict[str, Any]] = []
    parameter_mismatches: list[dict[str, Any]] = []
    missing_parameters: list[str] = []

    for name, expected_val in expected_parameters.items():
        found, actual_val = _lookup_param(effective_params, name)
        if not found:
            missing_parameters.append(name)
            parameter_checks.append(
                {"parameter": name, "expected": expected_val, "actual": None, "matched": False}
            )
            continue
        matched = _values_equal(expected_val, actual_val)
        row = {
            "parameter": name,
            "expected": expected_val,
            "actual": actual_val,
            "matched": matched,
        }
        parameter_checks.append(row)
        if not matched:
            parameter_mismatches.append(row)

    contract_outputs: list[dict[str, str]] = []
    if resolved_site and resolved_package:
        try:
            site_doc = await _call_relay(tools, "describe", site=resolved_site)
            contract_outputs = _find_contract_outputs(site_doc, resolved_package)
        except Exception:
            contract_outputs = []

    required_outputs = [
        out
        for out in contract_outputs
        if not _is_optional_unrequested_output(out, expected_parameters, effective_params)
    ]
    if expected_outputs:
        existing_names = {o["name"] for o in required_outputs}
        for name in expected_outputs:
            if name not in existing_names:
                required_outputs.append({"name": name, "path": name, "role": "", "path_kind": ""})

    dir_entries: list[dict[str, Any]] = []
    if resolved_site and run_dirs and required_outputs:
        for folder in run_dirs[:2]:
            try:
                listing = await _call_relay(
                    tools, "files_read", site=resolved_site, op="list", path=folder
                )
                dir_entries.extend(_extract_list_entries(listing))
            except Exception:
                continue

    output_checks: list[dict[str, Any]] = []
    missing_outputs: list[str] = []
    empty_outputs: list[str] = []

    for req in required_outputs:
        label = req.get("name") or req.get("path") or ""
        matched = _match_output(req, job_outputs, dir_entries)
        if matched is None:
            missing_outputs.append(label)
            output_checks.append(
                {"output": label, "path": None, "exists": False, "nonempty": False}
            )
            continue
        out_path = str(matched.get("path") or "")
        size = matched.get("size")
        exists = bool(matched.get("exists", True))
        nonempty = (size > 0) if isinstance(size, (int, float)) else True
        if resolved_site and out_path and (size is None or "exists" not in matched):
            exists, nonempty, stat_size = await _stat_nonempty(tools, resolved_site, out_path)
            if stat_size is not None:
                size = stat_size
        output_checks.append(
            {
                "output": label,
                "path": out_path or None,
                "exists": exists,
                "nonempty": nonempty,
                "size_bytes": int(size) if isinstance(size, (int, float)) else None,
            }
        )
        if not exists:
            missing_outputs.append(label)
        elif not nonempty:
            empty_outputs.append(label)

    reasons: list[str] = []
    if not completed:
        reasons.append(f"Job did not complete cleanly (state: {raw_state or 'unknown'}).")
    if settings_source == "none":
        reasons.append("Could not read settings from the completed run or job description.")
    if missing_parameters:
        reasons.append(f"Missing parameters in run record: {', '.join(missing_parameters)}.")
    if parameter_mismatches:
        names = ", ".join(m["parameter"] for m in parameter_mismatches)
        reasons.append(f"Parameter values did not match request: {names}.")
    if missing_outputs:
        reasons.append(f"Declared outputs missing: {', '.join(missing_outputs)}.")
    if empty_outputs:
        reasons.append(f"Declared outputs empty: {', '.join(empty_outputs)}.")

    passed = (
        completed
        and settings_source != "none"
        and not missing_parameters
        and not parameter_mismatches
        and not missing_outputs
        and not empty_outputs
    )

    return {
        "verdict": "pass" if passed else "fail",
        "completed": completed,
        "job": job,
        "job_state": raw_state or "unknown",
        "site": resolved_site,
        "package": resolved_package,
        "settings_source": settings_source,
        "settings_path": settings_path,
        "parameter_checks": parameter_checks,
        "parameter_mismatches": parameter_mismatches,
        "missing_parameters": missing_parameters,
        "output_checks": output_checks,
        "missing_outputs": missing_outputs,
        "empty_outputs": empty_outputs,
        "reasons": reasons,
    }
