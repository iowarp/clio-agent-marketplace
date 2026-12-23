"""Run a CalculiX solve and report what happened.

    python run_ccx.py DECK.inp [--threads 1] [--ccx PATH]

Runs ``ccx`` on the deck in the deck's own folder (CalculiX writes its
results beside the deck: ``.dat``, ``.frd``, ``.sta``, ``.cvg``), with the
solver's output in ``<deck>.log``. The solver is the one given with
``--ccx``, else this skill's own install, else one on PATH. Standard library
only. Prints JSON: return code, time, peak memory, the result files, and any
error or warning lines from the log.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ccx_env  # noqa: E402


def _peak_child_bytes():
    try:
        import resource  # noqa: PLC0415

        peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        return int(peak if sys.platform == "darwin" else peak * 1024)
    except ImportError:
        return None


def run(deck: str, threads: int = 1, ccx: str | None = None) -> dict:
    solver, origin = ccx_env.find_ccx(ccx)
    if solver is None:
        return {
            "ran": False,
            "detail": "no ccx found (%s); install_ccx.py installs it" % origin,
        }
    deck = os.path.abspath(deck)
    folder, name = os.path.split(deck)
    job = name[:-4] if name.lower().endswith(".inp") else name
    log = os.path.join(folder, job + ".log")
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), CCX_NPROC_EQUATION_SOLVER=str(threads))
    started = time.perf_counter()
    with open(log, "w") as handle:
        done = subprocess.run(
            [solver, "-i", job], cwd=folder, stdout=handle, stderr=subprocess.STDOUT, env=env
        )
    seconds = time.perf_counter() - started
    with open(log, errors="replace") as handle:
        lines = handle.read().splitlines()
    files = {
        suffix: os.path.join(folder, job + "." + suffix)
        for suffix in ("dat", "frd", "sta", "cvg")
        if os.path.isfile(os.path.join(folder, job + "." + suffix))
    }
    errors = [line.strip() for line in lines if "*ERROR" in line.upper()]
    peak = _peak_child_bytes()
    dat = files.get("dat")
    return {
        "ran": True,
        "ccx": solver,
        "ccx_from": origin,
        "return_code": done.returncode,
        "completed": done.returncode == 0 and not errors and bool(dat) and os.path.getsize(dat) > 0,
        "seconds": round(seconds, 2),
        "threads": threads,
        "peak_memory_bytes": peak,
        "peak_memory_gb": None if peak is None else round(peak / 1e9, 3),
        "files": files,
        "log": log,
        "errors": errors[:20],
        "warnings": len([line for line in lines if "*WARNING" in line.upper()]),
        "log_tail": lines[-8:],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("deck")
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--ccx", help="path of the ccx executable")
    args = parser.parse_args(argv)
    report = run(args.deck, args.threads, args.ccx)
    print(json.dumps(report, indent=2))
    return 0 if report.get("completed") else 1


if __name__ == "__main__":
    sys.exit(main())
