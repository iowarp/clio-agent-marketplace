---
name: size-a-run
title: Size a run with pilots
description: Before a real run at scale, read this to size it with a few short pilot runs.
---
# Size a run with pilots

A pilot is the real case run for a few steps on fewer nodes, to measure what
the real run will cost. Only the node count and the step count change: the
input, resolution, physics, time step and solver settings are the real run's.

- Choose node counts well below the target, such as a quarter and a half of
  it, so the pilots stay cheap while still showing how the cost per step
  changes with nodes. Take the bounds from `describe`: partitions, idle
  nodes, cores and memory per node, and per-job node limits.
- Submit the pilots together, in the site's test or debug queue when the
  site's skill names one, on whole nodes (`resources.exclusive_node_use:
  true`) and using each node's cores.
- End each pilot once its cost per step has settled, through a short step
  count in its input or with `cancel`. A pilot killed early is fine; a pilot
  running long is the failure.
- The cost per step is the mean over the settled steps in wall time, without
  startup. Startup comes from the run record's `phase_timings`. Output and
  restart writes, and anything else the first steps miss, come from
  researching the application; time them apart.
- Fit the cost per step against nodes with a scaling model that suits how the
  application communicates, and project the run at the node counts the queue
  allows: its steps times the projected cost per step, plus startup and
  writes. Trust the projection less the farther it reaches past the largest
  pilot.
- Offer a few node counts, each with its projected time, node-hours and how
  far you trust it. Record the measured rates with the site, build, problem
  and layout, so that a later run of the same can skip its pilots.
