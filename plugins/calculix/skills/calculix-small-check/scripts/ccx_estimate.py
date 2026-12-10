# /// script
# requires-python = ">=3.10"
# dependencies = ["psutil>=5.9"]
# ///
"""Estimate a CalculiX solve before running it: size, expected time and memory.

    python ccx_estimate.py DECK.inp [--large-seconds 600] [--memory-fraction 0.5]

It counts the deck's nodes and elements, reads the step (procedure, geometric
nonlinearity, plasticity, contact), reads this machine's cores and memory,
and scales the reference runs below to the deck's size. It never refuses a
solve: it reports, and when the estimate is large it recommends a cluster
solver. The person decides.

The references are linear static solves of tetrahedral meshes on one core:
20 s at 73,312 nodes and 323 s at 371,666 nodes for time, and the memory
figures in ``MEMORY_REFERENCE``. Between and beyond them the estimate follows
the power law through the two points. Anything other than a linear static
step is outside the references, and the estimate is then a lower bound.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

#: (nodes, seconds) of the reference linear static solves, one core.
TIME_REFERENCE = ((73_312, 20.0), (371_666, 323.0))
#: (nodes, peak bytes) measured with this skill on tetrahedral blocks, one core.
MEMORY_REFERENCE = ((6_913, 0.076e9), (100_316, 1.28e9))

NONLINEAR_KEYWORDS = ("*PLASTIC", "*CONTACT PAIR", "*HYPERELASTIC", "*CREEP", "*GAP")
PROCEDURES = (
    "*STATIC",
    "*DYNAMIC",
    "*FREQUENCY",
    "*BUCKLE",
    "*HEAT TRANSFER",
    "*COUPLED TEMPERATURE-DISPLACEMENT",
    "*UNCOUPLED TEMPERATURE-DISPLACEMENT",
    "*VISCO",
    "*MODAL DYNAMIC",
    "*STEADY STATE DYNAMICS",
    "*COMPLEX FREQUENCY",
    "*GREEN",
)


def power_law(reference, nodes: int) -> float:
    (n1, v1), (n2, v2) = reference
    exponent = math.log(v2 / v1) / math.log(n2 / n1)
    return v1 * (nodes / n1) ** exponent


def read_deck(path: str) -> dict:
    """Counts and step facts of a deck, read line by line."""

    nodes = elements = 0
    types: dict[str, int] = {}
    steps: list[dict] = []
    found: set[str] = set()
    mode, current, continued = None, None, False
    with open(path) as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            if line.startswith("*"):
                keyword = " ".join(line.split(",")[0].upper().split())
                params = {
                    part.split("=")[0].strip().upper(): part.partition("=")[2].strip()
                    for part in line.split(",")[1:]
                }
                mode, continued = None, False
                if keyword == "*NODE":
                    mode = "node"
                elif keyword == "*ELEMENT":
                    mode, current = "element", params.get("TYPE", "?").upper()
                elif keyword == "*STEP":
                    steps.append(
                        {"procedure": None, "nlgeom": "NLGEOM" in params
                         and params["NLGEOM"].upper() != "NO", "increments": params.get("INC")}
                    )
                elif steps and steps[-1]["procedure"] is None and keyword in PROCEDURES:
                    steps[-1]["procedure"] = keyword[1:].title()
                if keyword in NONLINEAR_KEYWORDS:
                    found.add(keyword[1:].title())
                continue
            if mode == "node":
                nodes += 1
            elif mode == "element":
                if not continued:
                    elements += 1
                    types[current] = types.get(current, 0) + 1
                continued = line.endswith(",")
    return {
        "nodes": nodes,
        "elements": elements,
        "element_types": types,
        "steps": steps,
        "nonlinear_features": sorted(found),
    }


def machine() -> dict:
    cores = os.cpu_count() or 1
    try:
        import psutil  # noqa: PLC0415

        memory = psutil.virtual_memory()
        return {
            "cores": cores,
            "memory_total_bytes": int(memory.total),
            "memory_available_bytes": int(memory.available),
        }
    except ImportError:
        return {"cores": cores, "memory_total_bytes": None, "memory_available_bytes": None}


def estimate(path: str, large_seconds: float = 600.0, memory_fraction: float = 0.5) -> dict:
    deck = read_deck(path)
    here = machine()
    nodes = deck["nodes"]
    seconds = power_law(TIME_REFERENCE, nodes) if nodes else 0.0
    memory = power_law(MEMORY_REFERENCE, nodes) if nodes else 0.0
    procedures = [step["procedure"] for step in deck["steps"]]
    linear_static = (
        bool(deck["steps"])
        and all(p == "Static" for p in procedures)
        and not any(step["nlgeom"] for step in deck["steps"])
        and not deck["nonlinear_features"]
    )
    reasons = []
    if seconds > large_seconds:
        reasons.append(
            "the expected time on one core, about %s, is above %s"
            % (_duration(seconds), _duration(large_seconds))
        )
    available = here["memory_available_bytes"]
    if available and memory > memory_fraction * available:
        reasons.append(
            "the expected memory, about %.1f GB, is more than %d%% of the %.1f GB free here"
            % (memory / 1e9, round(100 * memory_fraction), available / 1e9)
        )
    if not linear_static:
        what = ", ".join(
            [p or "no procedure" for p in procedures if p != "Static"]
            + (["geometric nonlinearity"] if any(s["nlgeom"] for s in deck["steps"]) else [])
            + deck["nonlinear_features"]
        ) or "no step"
        reasons.append(
            "the deck is not a plain linear static step (%s), which the reference runs do not "
            "cover; the figures are a lower bound" % what
        )
    large = bool(reasons)
    return {
        "deck": os.path.abspath(path),
        **deck,
        "machine": here,
        "linear_static": linear_static,
        "expected": {
            "seconds_one_core": round(seconds, 1),
            "time": _duration(seconds),
            "memory_bytes": int(memory),
            "memory_gb": round(memory / 1e9, 2),
            "from": "a power law through the reference runs: 20 s at 73,312 nodes and 323 s at "
            "371,666 nodes, one core, linear static; memory from this skill's own runs",
        },
        "large": large,
        "why": reasons,
        "recommendation": (
            "This is beyond a small local check. Recommend solving it with `abaqus` through "
            "`slurm` on a cluster; CalculiX can still run it here if the person wants."
            if large
            else "A small local check: fine to run here."
        ),
        "suggested_limits": {
            "large_seconds": large_seconds,
            "memory_fraction_of_free": memory_fraction,
            "note": "suggestions, set with --large-seconds and --memory-fraction; neither stops "
            "a run",
        },
    }


def _duration(seconds: float) -> str:
    if seconds < 1:
        return "under 1 s"
    if seconds < 90:
        return "%d s" % round(seconds)
    if seconds < 5400:
        return "%d min" % round(seconds / 60)
    return "%.1f h" % (seconds / 3600)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("deck")
    parser.add_argument("--large-seconds", type=float, default=600.0)
    parser.add_argument("--memory-fraction", type=float, default=0.5)
    args = parser.parse_args(argv)
    try:
        report = estimate(args.deck, args.large_seconds, args.memory_fraction)
    except OSError as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
