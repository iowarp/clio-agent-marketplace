---
name: size-a-run
title: Size a run with pilots
description: Read before sending any job to a site's scheduler, whatever the job is for. The first jobs there are pilots, cheap runs that prove it works at the site and measure the rate that sizes the real run.
---
# Size a run with pilots

A pilot is a short, cheap job that runs the application at the site on the
real run's problem: what sets the cost of its work (its size, resolution,
physics, settings and outputs) is the real run's. It does two things. It
shows the application works there: it builds, launches, reads the input,
steps and writes the outputs the real run writes. And it measures how long a
unit of the application's work takes at its size. A scaling model fitted to
the pilots gives what the real run needs; the pilots don't run at the real
run's size.

So the pilots are the first jobs at the site. A check that asks whether the
application runs, whether its outputs read as expected, or whether splitting
its work across more units changes them, reads what the pilots wrote by the
time they end, and no pilot runs longer for it. Pilots that run the same
input split it differently, so where they agree over the work they share,
the split leaves the answer alone. A detail of the input that leaves the cost
of its work alone can still change after the pilots without running them
again, so settling it holds up no pilot. A check needs a job of its own
at the site only when nothing cheaper settles it: not the application's
documentation or source, a calculation or run on the person's own machine,
or the pilots' output. When it would run, before or after them, does not
decide that, and a check at the real run's scale is the real run, read as it
goes. The one that comes before the pilots is a check whose wrong answer
would change the cost of the work, such as the geometry the solver built, and
it stops once the solver has built it, before any of the work a pilot times.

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
  within the limits of the queue they go to (nodes idle at the moment change
  by the minute and limit none of them) and how far this problem can split: the most pieces its input can be cut into,
  read from the input once it exists, against the pieces that fill one of the
  site's units. Each pilot fills every unit it holds, as the real run would;
  a size the problem cannot fill is past that limit, and keeping a partly
  filled layout the same across sizes times one no real run uses. The
  fewest units its memory fits on is a floor under the sizes, not a size,
  and a floor of one still starts them at two: whether more units finish it
  sooner for what they charge is what the pilots measure, so all of them go
  at once and none waits for another to show it is needed.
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
  its cost per unit of work stops trending. End it there with `cancel`, or
  through a stop its input offers that waits for that; a length set in
  advance guesses where it is. Watch it while it runs, since what it shows
  is what ends it. A pilot killed early is fine; a pilot running long is the failure.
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
