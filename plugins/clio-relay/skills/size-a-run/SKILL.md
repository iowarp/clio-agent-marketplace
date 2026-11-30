---
name: size-a-run
title: Size a run with pilots
description: Read before running an application through a site's scheduler. Its first jobs there are pilots, cheap runs that prove it works at the site and measure the rate that sizes the real run.
---
# Size a run with pilots

A pilot is a short, cheap job that runs the application at the site with the
real run's input and settings. It does two things. It shows the application
works there: it builds, launches, reads the input and steps, so a check
that only asks whether the application runs needs no job of its own. A check
that answers what a pilot cannot, such as looking at the geometry the solver
built before paying for its steps, can be worth one. And it measures how long a unit of the
application's work takes at its size. A scaling model fitted to the pilots
gives what the real run needs; the pilots don't run at the real run's size.
Checks that judge the science, such as convergence or agreement with a
reference, wait for the real run's results.

- A size is what a job holds, in the units the site hands out and charges
  for (whole nodes on most, devices on some). A pilot uses all it holds, as
  the real run would: running the application on part of a job is still the
  whole job's size and cost.
- The application's own parallel units (ranks, threads, devices, subdomains)
  say across how many of the site's units it can split its work. An
  application that cannot split it across more than one has one size and one
  pilot, and that pilot's rate sets how long to hold the real run.
- For one that can, the pilots are a few small sizes, all on more than one
  unit (going from one unit to two changes how the work communicates),
  usually doubling (2, 4, 8 of the site's units), as many as the scaling
  model has unknowns. They stay small however large the real run will be,
  within what `describe` shows free and the limits of the queue they go to.
  The model reaches the real run's size; the farther it reaches, the larger
  the real run's margin.
- Each pilot runs the real run's input when it fits its size. When it does
  not, it runs a smaller problem of the same kind with as much work on each
  unit as the real run will put there, so its cost per unit is the real run's.
- Submit the pilots together where the queue's limits allow, on resources no
  other job shares
  (`resources.exclusive_node_use: true`), so the timings are their own.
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
  application communicates, and project the real run's time at each size it
  could take: its units of work times the projected cost per unit, plus
  startup and writes.
- Offer a few sizes, each with its projected time, what the site charges for
  it and how far you trust it. Record the measured rates with the site,
  build, problem and resources, so that a later run of the same can skip its
  pilots.
