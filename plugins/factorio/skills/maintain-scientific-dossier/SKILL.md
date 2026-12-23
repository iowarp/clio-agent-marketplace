---
name: maintain-scientific-dossier
title: Maintain the Scientific Dossier
description: Keep research identity, evidence, assumptions, decisions and artifact status traceable across the conversation as entries of the study log, never as a separate prose record.
keywords:
- level:L1
- factorio
- provenance
---

The dossier is the study log: the scientific state of the investigation lives as
log entries (`log_entry`, `set_status`, `link`, `query_log`), not as a file of
prose. `run-a-study` covers how entries and their links work.

The study log records claims and evidence about the phenomenon, specimen,
material, physical model, data, or measurement validity — never software
construction, wrapper scripts, static code review, scheduler flags, or approval
plumbing:

- **A consequential scientific or modeling decision** is a Question (the
  scientific or formulation choice, with its units and alternatives) answered by
  a Conclusion whose claims cite the empirical or literature evidence, with the
  rationale, owner and caveats. A correction is a new Conclusion; the old one
  gets `set_status` superseded with the reason and what must be revisited.
  History is never overwritten.
- **A physical or measurement assumption** that the scientific result rests on
  (an unstated material condition, boundary idealization, calibration, or unit
  convention) is a Hypothesis with the empirical prediction that would show it
  wrong; `set_status` records when data or the scientist supports, refutes or
  supersedes it. Packaging, runtime environment, and execution-governance
  mechanics are engineering plumbing, never Hypotheses.
- **An Observation** records an actual solver, simulation, experiment, or
  measurement run and its quantitative readings, citing the tool call that
  produced them. Code generation, static syntax/package checks, and scientist
  approvals are not Observations in the study log.

A deliverable file useful outside chat (an input deck, mesh, segmented volume,
or specification) is registered with `create_artifact` (runtime-provided) with
complete content, a workspace-relative name, and exact inputs in `used`. The
returned artifact identity and version name it; a rejected call created nothing.
