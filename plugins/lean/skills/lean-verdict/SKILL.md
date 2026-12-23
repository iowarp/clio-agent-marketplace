---
name: lean-verdict
title: Verify a Lean theorem and record the verdict
description: Use to run lean_verdict.py for an independent Lean kernel verdict on a theorem, log study checks and exit-code outcomes, record statement fidelity separately, and supersede checks cleanly if a statement changes.
keywords:
- lean
- lean4
- verdict
- science-log
- check
- level:L2
---

# Verify a Lean theorem and record the verdict

Use this skill to obtain an independent kernel verdict on a completed Lean theorem and, when working inside a study, to record both the verdict and statement fidelity in the science log.

## 1. Run `lean_verdict.py`

Run the bundled script via `shell_bash` using `uv`:

```sh
uv run --no-project "<skill_dir>/scripts/lean_verdict.py" <file.lean> <theorem_name>
```

Optional flags:

- `--project <dir>`: path to the Lean project folder (containing `lean-toolchain` and `lakefile.toml` or `lakefile.lean`) when not running from the project root.
- `--module <mod>`: explicit Lean module name when it differs from the file's path under the project or lakefile `srcDir`.

The script performs an independent check outside the interactive editor session:

1. Compiles the module with `lake build <module>`.
2. Runs a fresh `lake env lean --json` process on a scratch file that imports the module, verifying that `<theorem_name>` exists and is a `theorem` (`ConstantInfo.thmInfo`, whose type the Lean kernel requires to be in `Prop`), rather than a definition, axiom, or opaque constant.
3. Captures `#check` (the exact statement Lean elaborates) and `#print axioms`, accepting only proofs whose axioms stay within the standard set (`propext`, `Classical.choice`, `Quot.sound`) and rejecting `sorryAx` or any custom axiom.
4. Scans the project's `.lean` sources for `debug.skipKernelTC true`.

Exit codes and JSON output:

- `0` (`verdict: "proved"`): proved — maps to `pass` in a study check.
- `1` (`verdict: "not_proved"`): not proved — maps to `fail`; inspect `reasons`, `errors`, `sorries`, `axioms_beyond_standard`, and `kernel_check_off`.
- `2` (`verdict: "not_proved"` with setup `detail`): the check could not run (Lean missing, file or project missing, or invalid theorem name); fix the setup and re-run rather than treating exit `2` as a mathematical verdict.

## 2. Study `check` and `observation`

When working in a study, the check states what the Lean kernel decides, and the observation derives its outcome directly from the `lean_verdict.py` shell call's `exit_code`.

Declare the `check` with `log_entry` **before** running `lean_verdict.py` so the log records the criterion ahead of the run (`declared_after_run: false`). Choose `role` to match what the study is doing:

- `"objective"` when proving the theorem is a target the study aims to establish (an open `objective` check requires a cited `pass` outcome before concluding, or superseding/waiving with the person's approval).
- `"evidence"` when testing whether an external or conjectured claim holds as stated, so either `pass` or `fail` informs the conclusion and a failed check on a false claim can stand openly in the log alongside a passing check on its counterexample.

```json
{
  "type": "check",
  "fields": {
    "statement": "A complete Lean proof of theorem <Theorem> in <File.lean> exists (<plain mathematical claim>).",
    "role": "objective",
    "method": "lean_verdict.py <File.lean> <Theorem>; exit_code",
    "basis": "<why this formal theorem tests the question or hypothesis>",
    "kind": "lean_proof"
  },
  "links": {
    "serves": "<question_or_hypothesis_or_experiment_id>"
  }
}
```

Next, run `lean_verdict.py` through `shell_bash`, copy its `call:<session>/<call_id>` reference, and record the `observation`:

```json
{
  "type": "observation",
  "fields": {
    "from_calls": ["call:<session>/<call_id>"],
    "result": "Theorem <Theorem> (<statement summary>); axioms: [propext, Classical.choice, Quot.sound]; verdict: proved.",
    "outcome": {
      "call": "call:<session>/<call_id>",
      "field": "exit_code"
    }
  },
  "links": {
    "experiment": "<experiment_id>",
    "check": "<check_id>"
  }
}
```

`result` is a concise string summary; the science log reads `exit_code` from the cited call (`0` becomes `"pass"`, any non-zero integer becomes `"fail"`).

**Interpreting `pass` and `fail`.** `pass` means the theorem was proved; `fail` means no complete proof was produced, which does **not** by itself mean the mathematical claim is false (a proof can also fail because a hypothesis is missing or tactics did not close).

### Worked example A — proved statement

1. Declare `check` `<chk_1>` (`role: "objective"`, `serves: "<hyp_1>"`) for `Proofs/Basic.lean` and `f_bound`.
2. Run `uv run --no-project "<skill_dir>/scripts/lean_verdict.py" Proofs/Basic.lean f_bound` via `shell_bash` -> exits `0` (`call:<sess>/<call_1>`).
3. Log `observation` `<obs_1>` linking `experiment: "<exp_1>"` and `check: "<chk_1>"`, with `outcome: {"call": "call:<sess>/<call_1>", "field": "exit_code"}` -> outcome recorded as `pass`.
4. Log statement-fidelity `evidence` `<ev_1>` linking `observation: ["<obs_1>"]` and `supports: ["<hyp_1>"]`.

### Worked example B — disproved statement

1. Declare `check` `<chk_orig>` (`role: "evidence"`, `serves: "<hyp_orig>"`) for the stated claim `f_universal` in `Proofs/Basic.lean`. Running `lean_verdict.py` on the unproved theorem exits non-zero -> log `observation` `<obs_orig>` on `<chk_orig>` (`outcome` recorded as `fail`, meaning not proved, which stands in the study because `role: "evidence"` informs either way).
2. State and prove a separately named negation or counterexample theorem `not_f_universal` in `Proofs/Basic.lean`, and declare a **second** `check` `<chk_neg>` (`role: "objective"`, `serves: "<hyp_orig>"`) for `not_f_universal`.
3. Run `uv run --no-project "<skill_dir>/scripts/lean_verdict.py" Proofs/Basic.lean not_f_universal` -> exits `0` (`call:<sess>/<call_2>`).
4. Log `observation` `<obs_neg>` on `<chk_neg>` -> outcome recorded as `pass` on the negation theorem.
5. Log statement-fidelity `evidence` `<ev_neg>` linking `observation: ["<obs_neg>"]` and `refutes: ["<hyp_orig>"]`, explaining how `not_f_universal` refutes the stated claim, and cite `<obs_neg>` and `<ev_neg>` (plus `<obs_orig>`) in the conclusion.

## 3. Statement fidelity and conclusions

Whether the formal Lean type faithfully captures the plain-words claim is separate from whether Lean proved it. Record statement fidelity as its own `evidence` entry citing the verdict `observation`:

```json
{
  "type": "evidence",
  "fields": {
    "interpretation": "Plain-words reading: <plain mathematical statement>. Symbol map: f = <quantity>, x = <quantity>, c = <quantity>. Fidelity reviewed by: <the person | independent review child session that did not write the proof>. Added assumptions: <none | explicit list of hypotheses added beyond the informal wording>.",
    "strength": "strong"
  },
  "links": {
    "observation": ["<verdict_observation_id>"],
    "supports": ["<hypothesis_id>"]
  }
}
```

Use `"refutes"` instead of `"supports"` when a proved negation refutes a hypothesis. When an independent check of statement fidelity is warranted (or expected in a study), spawn a separate review child session that did not author the proof so it can read the `.lean` theorem cold against the plain-words question.

When writing a study `conclusion` (`type: "conclusion"`):

- Cite **both** the verdict `observation` ID and the fidelity `evidence` ID in `claims[].cites`.
- If no empirical `evidence`-role check ran in the study, state explicitly in `fields.unvalidated` what Lean did not test (for example, whether the idealized hypotheses hold empirically or whether numerical/simulation code implements the equations without floating-point or discretization errors). This states the scope honestly and satisfies the log's validation gate.

Outside a study, include the same plain-words reading, symbol map, and list of any added assumptions directly in the reply to the person alongside the verdict summary.

## 4. Changing a statement after an outcome

Keep prior theorems and prior checks intact rather than overwriting a theorem in place to make an already-evaluated check pass. When a theorem statement needs to change after a check has an outcome:

1. Add the revised statement as a new theorem declaration (keeping the earlier one and its verdict traceable).
2. Declare a **new** `check` linking both `serves` and `supersedes`:

   ```json
   {
     "links": {
       "serves": "<target_id>",
       "supersedes": "<prior_check_id>"
     }
   }
   ```

When `<prior_check_id>` already has an outcome, `log_entry` asks the person for approval before accepting the replacement check: if the person declines, the log records a `stop` entry; if the person approves, the replacement check is recorded with `changed_after_outcome: true` so the history of the statement stays visible.
