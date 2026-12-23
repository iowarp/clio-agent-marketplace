---
name: prove-in-lean
title: State and prove mathematics in Lean
description: Use whenever asked to prove, derive, show, or check a mathematical claim, identity, inequality, or theorem in a conversation with Lean (even when Lean is not named), formalizing it in Lean 4 with Mathlib from live goals and verifying it with lean-verdict rather than leaving prose algebra alone.
keywords:
- lean
- lean4
- mathlib
- proof
- theorem
- level:L2
---

# State and prove mathematics in Lean

Use this skill whenever formalizing, checking, or proving a mathematical statement in Lean 4 through the Lean connector.

## What a Lean result establishes

A kernel-checked Lean proof establishes that a formal statement follows deductively from its explicit hypotheses and library definitions with no skipped steps. Keep three boundaries clear when interpreting or presenting any proof:

1. **Hypotheses versus nature.** Lean checks logical consequence from assumptions; it does not test whether idealized physical or empirical assumptions hold in the real world.
2. **Mathematical equations versus simulation code.** Proving an identity, conservation law, or bound on continuous or discrete mathematical equations says nothing about what a floating-point numerical solver, discretization, or script in the workspace actually computes (round-off, overflow, time-step instability, boundary bugs, or coding mistakes). When a person asks whether simulation code has a property, or asks about both equations and code, run and inspect the code for the code question and use Lean for the mathematical claim.
3. **Statement fidelity.** The Lean kernel checks the exact formal type written in the `.lean` file, not whether that type matches what the person meant in plain words. Watch for subtleties such as `ℕ` truncating subtraction and integer division, vacuous or contradictory hypotheses that make any conclusion provable, or conclusions weaker than what was asked.

## Proving workflow

1. **Confirm the project is ready.** Verify that `<workspace>/lean/` or the configured `lean_project` folder exists and builds; if Lean or a project is missing, follow `install-lean` first. Put new `.lean` files under the project's library source tree (for example `Proofs/Basic.lean` or `Proofs/<Topic>.lean`, matching the `[[lean_lib]]` root in `lakefile.toml` or `lakefile.lean`, and imported from `Proofs.lean` if you build the default target) so `lake build` and `lean_verdict.py` resolve modules cleanly.
2. **State the theorem first.** Write the imports and `theorem <name> ... := by sorry` with every assumption written explicitly as a hypothesis, and run `lean_diagnostic_messages` to make sure the statement elaborates cleanly before trying to prove it. Alongside the formal statement, write a plain-words reading and a symbol-to-quantity map (for instance, what each variable `f`, `g`, `x`, `c` represents and its domain) so type or meaning mismatches surface immediately.
3. **Search the library before proving.** Many algebraic, analytic, and order facts are already in Mathlib. Query `lean_local_search`, `lean_leansearch`, `lean_loogle`, `lean_leanfinder`, and `lean_hammer_premise`, and inspect candidate lemmas with `lean_hover_info` instead of guessing lemma names or argument order.
4. **Work from the live goal.** Call `lean_goal` (and `lean_term_goal`), `lean_diagnostic_messages`, and `lean_multi_attempt` as you develop tactics so each step responds to the actual goal state Lean reports rather than a guess.
5. **Keep short attempt notes when stuck.** If a proof takes several iterations, keep a brief scratch notes file beside the `.lean` file summarizing approaches tried and why they stalled, so later attempts build on what was learned instead of repeating dead ends.

## When a proof will not close

When a proof stalls, test boundary and edge cases (`0`, endpoints, sign changes, degenerate denominators) to distinguish a false claim from an unstated domain assumption:

- **False on its stated domain.** If the person asked whether a specific universal claim holds on a stated domain and a point in that domain violates it, report plainly that the claim as stated is **false**. Prove the negation or a concrete counterexample theorem in Lean when feasible. If adding a stronger hypothesis yields a true neighboring theorem, state and prove it only as a **separately named** theorem and lead with why the original claim fails.
- **Informal claim missing standard domain conditions.** Informal scientific derivations often leave positivity, finiteness, or nonzero-denominator conditions implicit. Add those conditions as explicit Lean hypotheses when the domain supports them, and call out every added assumption prominently to the person alongside the plain-words reading.

## What is not a proof

A `.lean` file that compiles without errors can still fail to prove the requested claim:

- Leaving `sorry` in the proof or in any helper it depends on.
- Declaring a custom `axiom` to bridge a missing step.
- Disabling kernel type-checking (such as `set_option debug.skipKernelTC true`).
- Quietly weakening or altering a theorem's statement while presenting it under the original claim's name.

Run `lean-verdict` (`lean_verdict.py`) on the finished theorem before reporting it proved.
