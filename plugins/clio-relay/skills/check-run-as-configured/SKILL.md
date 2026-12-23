---
name: check-run-as-configured
title: Check that a JARVIS package run completed as configured
description: Use after a JARVIS package run through clio-relay to confirm from describe(job=...), the settings the run wrote, and the package contract's declared outputs that the run finished with the parameters and outputs asked for.
keywords:
- check
- relay
- jarvis
- validation
---

# Check that a JARVIS package run completed as configured

Submitting a JARVIS package run does not by itself verify that the site ran with the
requested settings and produced every output the package contract promises. This recipe
reads the finished job with `describe(job=...)`, reads the settings the run wrote
(such as `clio-run-result.json`), reads the package contract's declared outputs from
`describe(site=...)`, and verifies through read-only relay tools that the job
completed, the recorded parameters match what was asked for, and each declared output
is present and non-empty.

## Logging the check before running

Log the `check` entry before checking the run:

- `role`: `"evidence"`
- `statement`: the package run completes with the requested parameters and produces the
  outputs named by the package's contract.
- `method`: `check-run-as-configured` via `run_python`, reading `value.verdict`.
- `basis`: `check-run-as-configured` recipe, the parameters requested for the run, and
  the package's contract.
- `links`: `{"serves": "<question, hypothesis, or experiment id>"}`.

## Running the recipe in `run_python`

Import `check_run_as_configured` from `SKILL_ROOT/scripts` (using the `SKILL_ROOT`
printed when this skill was loaded) and return its result as the final expression of
the `run_python` call so CLIO records the structured verdict under `value`:

```python
import sys

sys.path.insert(0, "<SKILL_ROOT>/scripts")
from check_run_as_configured import check_run_as_configured

await check_run_as_configured(
    tools,
    job="<operation id from relay.run>",
    expected_parameters={...},
    # optional: expected_outputs=[...], site="<site id>", package="<package name>"
)
```

`job` is the operation id returned by `relay.run`, and `expected_parameters` maps each
parameter name to the value asked for. `site`, `package`, and the contract's declared
outputs are inferred from `describe(job=...)` and `describe(site=...)` when omitted. If
the job has not yet reached a terminal state, the helper returns
`verdict: "inconclusive"`.

## Recording the outcome

Log an `observation` linking both `experiment` and `check`:

- `from_calls`: include the `call:` reference of the `run_python` call (and the
  `relay.run` call that produced the job).
- `outcome`: `{"call": "call:<session>/<run_python_call_id>", "field": "value.verdict"}`.
- `result`: summarize the job state, where the settings were read from, parameter
  matches or mismatches, and declared outputs checked.

The log resolves the check directly from the recorded `value.verdict` (`"pass"`,
`"fail"`, or `"inconclusive"`).
