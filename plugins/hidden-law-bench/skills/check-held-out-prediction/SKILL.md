---
name: check-held-out-prediction
title: Check a candidate law on held-out bench settings
description: Use to test a candidate formula on hidden-law-bench at settings the study has not measured, comparing its prediction error against the repeat scatter from the bench's measure tool.
keywords:
- check
- held-out
- hidden-law-bench
- validation
---

# Check a candidate law on held-out bench settings

A formula fitted to measurements from `hidden-law-bench` can match the training points
while missing the true dependence elsewhere in the apparatus's range. This recipe tests
the formula at unmeasured settings by calling the bench's `measure` tool and comparing
the RMS prediction error of setting means against the pooled repeat-to-repeat standard
deviation measured at those same settings.

## Choosing settings and repeats

Neither the number of held-out settings nor the number of repeats has a default. Choose
them from the study's experimental design and budget (and record the number of
independent runs on the experiment's `sample_size`):

- Provide either explicit unmeasured `settings` (covering the range of interest) or
  `n_settings` (sampled uniformly across the apparatus ranges while skipping settings
  already present in `bench.history()`).
- Provide `repeats` (at least two per setting so within-setting scatter is measured
  directly from the repeated readings).

## Logging the check before running

Log the `check` entry before calling the recipe:

- `role`: `"evidence"`
- `kind`: `"held_out"`
- `statement`: the formula being tested and that its held-out predictions fall within
  the scatter of repeated readings.
- `method`: `check-held-out-prediction` via `run_python`, reading `value.verdict` (or
  `value.within_scatter`).
- `basis`: `check-held-out-prediction` recipe, naming where the chosen setting count
  and repeat count came from (the study plan or apparatus budget).
- `links`: `{"serves": "<hypothesis or experiment id>"}`.

## Running the recipe in `run_python`

Import `check_held_out_prediction` from `SKILL_ROOT/scripts` (using the `SKILL_ROOT`
printed when this skill was loaded) and return its result as the final expression of
the `run_python` call so CLIO records the structured verdict under `value`:

```python
import sys

sys.path.insert(0, "<SKILL_ROOT>/scripts")
from check_held_out import check_held_out_prediction

await check_held_out_prediction(
    tools,
    formula="<target> = <expression>",
    settings=[...],  # or n_settings=<chosen int>, seed=<optional int>
    repeats=<chosen int>,
)
```

`formula` uses the apparatus's input names and expresses either `ten_cycles_s` or
`period_s` (multiplied by ten to compare with `ten_cycles_s`). The helper checks
`bench.history()` first and refuses any setting that was already measured, then calls
`bench.measure(settings=..., repeats=...)` at each held-out setting.

## Recording the outcome

Log an `observation` linking both `experiment` and `check`:

- `from_calls`: include the `call:` reference of the `run_python` call (and any
  underlying measurements you cite).
- `outcome`: `{"call": "call:<session>/<run_python_call_id>", "field": "value.verdict"}`.
- `result`: summarize the RMS error, pooled repeat scatter, and number of held-out
  settings and repeats.

The log resolves the check directly from the recorded `value.verdict` (`"pass"` when
`rms_error_s <= pooled_repeat_sd_s`, `"fail"` otherwise).
