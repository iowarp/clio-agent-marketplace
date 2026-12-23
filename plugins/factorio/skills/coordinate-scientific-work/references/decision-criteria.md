# Scientific coordination decision criteria

The least coordination that improves the scientific answer is usually best.

- **A direct answer** fits a greeting, an ordinary conceptual question, or
  anything the study log resolves faithfully.
- **A skill without delegation** fits when a repeatable method helps but no
  independent judgment is needed.
- **Running it directly** fits a self-contained execution the loaded program
  skill covers: a mesh check, a solve, a batch job, a data summary.
- **`ask_user`** fits a scientist-owned ambiguity that changes the claim,
  physics, evidence boundary, feasibility or requested artifact. The smallest
  high-information question, with why the answer matters, costs the scientist
  least. Facts already in the study log, and low-risk details that can be
  labelled as proposed defaults, need no question.
- **One specialist** fits one bounded responsibility that needs independent
  judgment or a specialist's own work.
- **Parallel consultations** fit two or more assignments that are
  independent, neither needing the other's result, whose outputs can be
  reconciled, and whose expected information gain justifies the cost.

## Who owns which question

| Question | Specialist |
| --- | --- |
| Is this an answerable question? Hypotheses, rivals, scope, novelty burden | `research_methodologist` |
| What does the literature establish, and against what counterevidence? | `evidence_researcher` (it runs its own `evidence_leaf` and `evidence_critic` lanes) |
| What can the scientist actually execute: equipment, software, licences, compute, access, schedule? | `virtual_lab` |
| Which model can answer the claim: physics, idealization, loads, mesh, validation plan? | `simulation_methodologist` |
| Write and run the Abaqus or Tosca package for an approved formulation | `abaqus_engineer` |
| Why does this material behave so: processing, microstructure, heat treatment, properties | `materials_scientist` |
| How does the design become a part: process, parameters, orientation, post-processing | `manufacturing_expert` |
| What is the part actually like: XCT, porosity, roughness, microstructure, fracture surfaces | `characterization_expert` |
| What should be tested and how, and what do the test data say | `mechanical_testing_expert` |
| How long will it last, and why did it fail | `fatigue_failure_expert` |
| Statistics, uncertainty and figures for a result set | A copy of yourself (delegated without naming an agent): it carries the `statistics`, `uncertainty-quantification` and `data-visualization` skills and the shell |
| Is a deliverable simulation deck or study specification coherent before handing it to the scientist? | `independent_reviewer` |

Programs other than Abaqus (for example Morphorm), analysis scripts, and Relay
batch jobs (`use-relay`, `size-a-run`, `packages(op="new")`) run directly with
their skills; Relay's own package digest, plan, and job-approval cards govern
cluster execution, so transient batch wrappers and pilots do not go through
`independent_reviewer` loops or custom in-code containment guards.

## What a specialist needs

A consultation works from a bounded decision, the relevant study-log entries
and file paths, trusted inputs, exclusions, and the shape of the answer
needed. A generic opinion, or the whole campaign sent to every specialist,
adds little. Disagreements between specialists are material for synthesis.
