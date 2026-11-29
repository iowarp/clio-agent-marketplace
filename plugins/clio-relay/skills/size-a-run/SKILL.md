---
name: size-a-run
title: Size a run with pilots
description: Before a job goes through a site's scheduler, read this to size it with cheap pilot runs.
---
# Size a run with pilots

A pilot is the real run made cheap, to measure what the real run will cost.
Cheap is in what the site charges for: fewer of its units (whole nodes on
most, devices on some), held for less time. Each unit a pilot holds is used
as the real run would use it, since using part of one costs the same.
Everything else is the real run's: the input, resolution, physics, solver
settings and how the work is divided. Pilot on sizes where those
choices still hold, so the projection follows the run you will make.

- A size is what a job holds, in the units the site hands out (whole nodes
  on most, devices on some), and the site charges for all of it, so a pilot
  gives the application work for all it holds, as the real run would. The
  application's own parallel units (ranks, threads, devices, subdomains) say
  how many of the site's units it can run on. Choose the pilots' sizes in the
  site's units, from what `describe` shows free: cheap, yet far enough apart
  to show how the cost of a unit of the application's work changes with
  size. Running the application on part of what a job holds is not another
  size: the job still holds, and is charged for, all of it. An application
  that runs on one of the site's units has one size, and one pilot.
- Submit the pilots together, in the site's test or debug queue when the
  site's skill names one, on resources no other job shares
  (`resources.exclusive_node_use: true`), so the timings are the pilots' own.
- A pilot's length comes from the application, not from the real run's
  length or a time limit: it runs past its startup and any tuning or load
  balancing (the application's documentation says whether it has one) until
  its cost per unit of work stops trending. End it there, through its input
  or with `cancel`. Watch it while it runs, since what it shows is what ends
  it. A pilot killed early is fine; a pilot running long is the failure.
- The cost per unit of work is the mean over the settled units in wall time,
  without startup. Startup comes from the run record's `phase_timings`.
  Output and restart writes, and anything else the first units miss, come
  from researching the application; time them apart.
- Fit the cost against size with a scaling model that suits how the
  application communicates, and project the real run at the sizes the queue
  allows: its units of work times the projected cost per unit, plus startup
  and writes. Trust the projection less the farther it reaches past the
  largest pilot.
- Offer a few sizes, each with its projected time, what the site charges for
  it and how far you trust it. Record the measured rates with the site,
  build, problem and resources, so that a later run of the same can skip its
  pilots.
