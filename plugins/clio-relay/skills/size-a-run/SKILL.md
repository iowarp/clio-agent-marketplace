---
name: size-a-run
title: Size a run with pilots
description: Read before planning or sending any job for a site's scheduler, whatever the job is for. Pilots prove a run works at the site, with its live view open, and measure the rate that sizes the real run — unless recorded past runs (runs_read) already supply the evidence needed, or the whole run is already about the size of a pilot.
---
# Size a run with pilots

A pilot is a short, cheap job that runs the application at the site on the
real run's problem: what sets the cost of its work (its size, resolution,
physics, settings and outputs) is the real run's. It does two things. It
shows the application works there: it builds, launches, reads the input,
does its work and writes the outputs the real run writes, its view among
them, open and followed as the pilot writes it (see `use-relay`, "A view of
the run"). And it measures how long a
unit of the application's work takes at its size. A scaling model fitted to
the pilots gives what the real run needs; the pilots don't run at the real
run's size. Work made of several computations sent as jobs of their own,
each one's input setting its own cost, is several real runs: each is sized
this way before it is sent, from pilots of its own work or of work that
costs the same per unit. Sizing one from its own first steps once it runs
sizes it from nothing.

Pilots only pay for themselves when the real run is much larger or longer
than a pilot — enough that getting its node count or walltime wrong would
waste substantial queue time or allocation. When the whole real run fits on
a small allocation and finishes in roughly the length of a pilot itself,
running multi-size scaling pilots spends more queue waits and node-hours
than the work they are trying to size. In that case the real run is its own
pilot: send it once on a sensible small allocation, with a margin on its
walltime limit, watch its opening and pace the way a pilot is watched
(cancel early if anything is wrong or it is far slower than expected), and
let its recorded timings serve as evidence for larger runs later.

So the pilots are usually the first jobs at the site when no comparable past
runs exist. A pilot's cost includes the queue wait for its nodes, not only the
compute it spends while running. On sites where waiting for a node takes hours
— about 24 hours on a machine like Aurora — a pilot is far from cheap, and
paying that wait again for work whose behaviour is already measured wastes a
day before real work starts. Relay records finished runs automatically (unless
turned off on the relay, or opted out for one run with `remember: false`) and
shares them across agents on the same site. Before planning pilots, check
`runs_read` for past runs of the same package or computation on this site or
others. Matching is about what sets the work's cost: size, resolution,
physics, outputs, package version, input fingerprint and byte size,
decomposition, and the site and node profile from the resource graph. Decide
from that typed evidence — and its explicit unknowns — whether past runs cover
this problem closely enough to size the real run directly, project a changed
problem size from their recorded scaling, or skip pilots outright; if
`runs_read` reports `enabled: false` or returns nothing close enough, run
pilots as usual. State in your plan which past records you relied on and why
they apply. Records from another site can still inform sizing, but only after
translating them through both sites' resource graphs (cores, memory,
accelerators, interconnect and node facts), and the plan must state how sure
that translation is and widen the margin accordingly.

Skipping pilots does not skip their checks. Without a pilot ahead of it, the
real run itself is the first time this invocation runs, so watch its opening
the way a pilot would — startup, input read, first steps, outputs and live
view — and cancel early if anything is wrong or its measured pace diverges
from the projection. The real run's walltime limit still overprovisions
(projected time times a margin that reflects how closely the past runs match
and whether they came from this site or another).

When pilots are needed, a check, calibration
or reference case sent there as a job of its own costs a job and a queue
wait. One that looks at the run's own input or outputs buys nothing: what it
would find shows where a pilot or the real run first writes that part, a
part later than the pilots reach included, and that run is cancelled there
if it is wrong, at about the check's cost and with no queue wait or startup
of its own. Nor does it spare the pilots anything: what it would find shows
in a pilot as soon as it would in that job, and the pilot is cancelled
there, so at their small sizes the pilots lose little more than the check
costs, and waiting for it adds its queue wait and startup to theirs.
What the pilots wrote by the time they end answers whether the application
runs there, what memory it holds, whether its outputs read as expected for
what each ran (a part of the run it did not reach shows nothing yet) and
whether splitting its work changes them, and no pilot runs past its end
below to reach a later part: pilots split the same input differently, so
where they agree over the work they share, the split leaves the answer alone.

## Checks wait on the run, not the run on them

A check, calibration, reference case or audit says how far the answer can be
trusted. What it finds changes how the run's outputs are read, and those
outputs stay there to be read again, so it is needed before the answer is
read, never before the pilots or the real run. Holding a run for one adds
the run's whole queue wait and length to the answer's delay and buys nothing
its outputs would not show. One you can't settle yet, or have nowhere to run
yet, holds nothing up either: the answer states that limit and what would
settle it. Which check settles what:

- How the application defines its inputs, units, signs and outputs, and
  whether it computes them right: its documentation, source and published
  validation.
- The input you built: what the solver builds from it and what the pilots
  write. A detail added or changed after the pilots (an output, a probe, a
  material, the geometry the solver builds) needs no pilot again: what it
  adds to the cost, such as an output's writes, comes from the application's
  documentation and source and goes into the projection; whether it is right
  shows where a run first logs or writes it, a pilot or the real run, and a
  wrong one is cancelled there and fixed, so a job of its own to find out
  first shows nothing that start does not. What the solver builds differs from the source
  wherever the source holds detail finer than the resolution the answer
  needs. Such a difference is wrong by how far it can move the answer, judged
  from its size, where it sits and what it joins or separates, against the
  scales the answer resolves; one that cannot move it stays as built, and
  refining the whole input to remove it makes a larger problem, not a more
  right answer.
- How you read the outputs, and any reference or baseline that reading uses:
  a known answer, on made-up data or a reference case. A reference case runs
  where it costs least: on the person's machine when the application runs
  there, already installed or from a release its makers publish for that
  system (its own download and install pages say which), otherwise at the
  site. There its length comes from its size and the application's rate, and
  that rate is what the pilots measure, so before them its length is a guess:
  put in a pilot's job, it runs ahead of or after the work the pilot is
  there to time, and a guess too short spends the pilot's cap before that
  work settles. So it goes with the real run, sized from the pilots' rate
  like the real run: one short next to it as one more step of the real run's
  pipeline, on the nodes it already holds, its length added to that job's
  limit; one that is a run in its own right as a run of its own sent beside
  it. Its answer is needed only when the real run's outputs are read. What the application builds from its input (a port, a material, a
  boundary) shows as it starts, in that run as in any other, and a wrong one
  is cancelled there.
- A check at the real run's scale is the real run, read as it goes.

## Pilot sizes and the fit
- A size is what a job holds, in the units the site hands out and charges
  for (whole nodes on most, devices on some). A pilot uses all it holds, as
  the real run would: running the application on part of a job is still the
  whole job's size and cost.
- The application's own parallel units (ranks, threads, devices, subdomains)
  say across how many of the site's units it can split its work. An
  application that cannot split it across more than one of the site's units
  has one size and one
  pilot, and that pilot's rate sets how long to hold the real run.
- For one that can, when the real run is large enough that scaling pilots pay
  for themselves, the pilots are a few small sizes, all on more than one
  unit (going from one unit to two changes how the work communicates),
  usually doubling (2, 4, 8 of the site's units), at least one more than
  the scaling model has unknowns, so the pilots check the fit as well as make
  it. They stay small however large the real run will be,
  within the limits of the queues that take those sizes (nodes idle at the
  moment change by the minute and limit none of them) and how far this
  problem can split: the most pieces its input can be cut into, against the
  pieces that fill one of the site's units. That limit comes from how the
  application cuts its input (what part or direction it splits, and the
  least each piece must hold, boundary layers and overlaps included), read
  from its source or documentation and applied to what each job's input
  holds once it exists (its cells, members or particles) and to how that
  job arranges its pieces, with the program's own arithmetic, before the
  sizes are chosen. Advice in a package, manual or guide on how many to use, or
  on where adding more stops paying, is not such a limit: that is what the
  pilots measure. Each pilot fills every unit it holds, as the real run would;
  a size the problem cannot fill is past that limit, and keeping a partly
  filled layout the same across sizes measures one no real run uses. The
  fewest units its memory fits on is a floor under the sizes, not a size.
  It is worked out before any job, from what the application stores for
  each cell, member or particle (its source says) times how many each piece
  holds, against a unit's memory in the resource graph; a pilot confirms
  it rather than finds it, so one that did its work without running out has
  confirmed it, whatever memory counters the site keeps. Whether asking for memory reserves it is each
  scheduler's own setting: some hold it for the job, others count only
  cores and record the request without holding anything. A whole
  (exclusive) node's memory is the job's either way, so a job that checks
  for a reservation the site never makes fails before it starts. A floor of one still starts them at two: whether more units finish it
  sooner for what they charge is what the pilots measure, so every size is
  chosen at the start and none waits for another's result to justify it.
  The model projects from the pilots to the real run's size; the farther
  that is from them, the larger the margin on the real run's time limit.
- How a pilot cuts down the work depends on how the computation advances:
  - When every step runs the whole loop (a time-stepping or iterative solver),
    each pilot runs the real run's input when it fits in memory at its size,
    or a smaller problem of the same kind that keeps the work per unit near
    the real run's share, and ends after a few settled steps.
  - When stages run one after another over a domain or dataset (loading,
    filtering, segmentation, meshing, post-processing) or a study sweeps
    settings, starting on the full domain, multiple padded windows whose halos
    add up past the dataset, or several sweep variants spends the cap inside
    stage 1 and leaves later stages unrun and untimed. Its pilot is one small
    representative slice or subdomain — carrying only the boundary margin that
    one baseline setting needs — run end-to-end through every stage to output
    across the cores the allocation holds, recording per-stage wall times and
    peak memory in a few minutes. Full-domain and sweep runtimes then project
    from each stage's measured rate per unit of volume or item.
- Submit all the pilots at the start, on resources no other job shares
  (`resources.exclusive_node_use: true`) so each one's timings are its own.
  Every queue on the same kind of node whose limits and policy take a short
  pilot that nothing interrupts is a place for a size, so when one cannot
  take them all, spread the sizes over them. A queue's limit on how many of a
  person's jobs run or wait counts only its own jobs: one that runs one at a
  time still takes them all and runs them one after another, and one that
  holds only so many takes what it holds now and the rest as places free
  there. No size is dropped, or held back while another place for it has
  room.
- A pilot's length comes from the application, not from the real run's
  length or a time limit: it runs past its startup and any tuning or load
  balancing (the application's documentation says whether it has one) until
  its cost per unit of work stops trending (several measurements agree; one
  has no trend). End it there with `cancel`; when
  the application takes a request to end cleanly, its package's own `stop()`
  sends it and `cancel` runs that first (see `jarvis-package`); a step count or time limit set short in advance guesses where that is, so the
  input keeps the real run's length and the time limit is only a cap past
  where it should settle, counted from the job's start. Its rate is what ends it, so time a running pilot goes with nothing waking you on its rate is spent past where it settled. The pace relay reports for its package's steps shows
    it moving (see `use-relay`, "Long runs and failed runs"); the unit whose
    cost sizes the run is the step the real run repeats to its end. Where each
    such step holds an inner loop whose length changes from one to the next (a
    solve to a tolerance inside each time or geometry step), the first, started
    cold, runs longest, so the pilot settles on the steps after it and its cap
    reaches several of them. A pilot with no
    step past when one was due, or whose residual is not falling, has
    already answered: its log says why, and it is a failed pilot (below),
    not one to wait out. A pilot killed early
  is fine; a pilot running long is the failure. Its view (see `use-relay`, "A
  view of the run") starts with it and shows the person and you that the
  science looks right; it does not decide when the pilot ends. A pilot can
  settle a few minutes after it starts, so a view opened after the rest of
  its setup can find it already ending, with nothing shown moving on. What a pilot
  measured is read from its log, run record and outputs. A run that is one solve with
  no repeating unit, or a multi-stage pipeline whose stages finish one by one,
  has no outer step rate to settle partway: its pilot finishes all stages whole
  on a small slice or problem of the same kind in a few minutes rather than
  stretching the walltime cap around real-run work.
- What the input turns on (a solver option, an output, a probe, a parallel
  setting) can meet a known fault in the build it runs on: the application's
  issue tracker, release notes and source say which, and which pairings
  bring it out. Documentation says what an option is meant to do; the
  tracker says where it breaks, found by searching it for the option's own
  name, open and closed issues alike, since a general web search returns
  what ranks, not what applies. A fault that stops the run or spoils the answer does so in
  the pilots and the real run alike, so the input the pilots run already
  avoids it, by a choice the fault leaves alone or, cheapest, by leaving out
  an option the answer can do without.
- A pilot that fails ran the real run's input, so the real run would fail the
  same way, and what clears it is a change to the real run that the next
  pilots carry. Its log and run record say where it stopped, and the same
  sources say whether that matches a known fault. A job that tries such a
  change is a pilot like the others, with the same input and sizes and each
  unit filled.
- The cost per unit of work is the mean wall time over the settled part of
  the work, without startup: the time before it settled, from the run's
  progress and the run record's `phase_timings`. Output and restart writes,
  and anything else the early part misses, come from researching the
  application and go into the projection on their own, with no job of their
  own.
- Fit the cost against size with a scaling model that suits how the
  application communicates, and project the real run's time at each size it
  could take: its units of work times the projected cost per unit, plus
  startup and writes. Work that ends when it meets a criterion (it converges,
  decays, or reaches a tolerance) takes the units that criterion needs, not
  the most its input allows as a guard against never meeting it: an earlier
  run of the same or a nearby problem, the pilots' own trend toward it, or the
  physics of how fast the system settles says about how many. The margin on
  the limit covers how sure that is, more so where the application cannot
  restart from where a limit stopped it; with nothing to go on, the most it
  allows is the projection. When the projection at every size is longer
  than any queue holds a job, the real run carries on across jobs from the
  application's own restart files (its documentation says how it writes and
  reads them), each job sized like the rest with those writes in its time;
  that is a size to offer, not a reason to stop. An application that cannot
  restart has no size that fits there, and the offer says so. A pilot the fit misses is evidence like the others:
  its log, the units it held and its run record say whether that job met a
  fault of its own (a slow or failing unit, a neighbour's traffic) or the
  model does not hold across those sizes. Its records set beside the other
  pilots' show which: one rank or unit lagging its peers in the same job,
  or a phase that held steady or shrank at the other sizes (startup,
  reading input, the first steps) taking far longer in that one, points at
  that job's units or a neighbour's load rather than the scaling. Leaving it
  out rests on finding such a fault, and once only as many pilots remain as
  the model has unknowns, the fit no longer checks itself; how far the offer
  is trusted says both. When its records show neither, that size again on
  other units, where the site has others, is a pilot like the others and
  costs what it did: a rerun that meets the fit shows the first met a fault,
  and one that repeats the miss shows the model does not hold there, so
  another model or another size is what settles it. A plan written before
  the pilots cannot know which a miss will be, so for a miss it plans this
  look and rerun, not a report of the miss: the records that say why are
  yours to read, and the person given only the miss has fewer means to
  find it. Until then the real run's size is open, and the largest pilot's
  size is no fallback.
- A fault the records pin on one unit (its clock, its memory, its link) is
  the site's, not this run's, and a later run there knows it only if it is
  written down: `site_fact` proposes it to the person with the evidence that
  showed it, and `describe` returns it to every run after. Whether a run
  leaves that unit out stays that run's choice, from what the fact says.
- When the work splits across units, the largest pilot is no ceiling on
  the real run: the pilots stay small so they cost little, and the fit is
  what reaches past them, within how far the problem splits and what the
  site's queues allow. The sizes worth offering run from where added units
  still shorten the run about in proportion (the site charges about the
  same and the answer comes sooner) to where they buy too little time for
  what they add to the charge. The person asked for the run's answer, not
  its size, so the real run belongs to the same plan as its pilots: once
  their rate settles, they have sized it. What they leave unsure (how many
  units of work the criterion needs, memory the site's counters did not
  cover, a view no one was watching) widens the margin and goes into the
  ask with how far you trust it, for the person to weigh; it holds nothing
  back, since the real run, read as it goes, settles each sooner than
  another pilot would. So send it at the size you recommend. The site's ask before
  it runs is where the person agrees or picks another size, so that ask
  gives each size worth running with its projected time, what the site
  charges for it and how far you trust it. A report of the sizes in its
  place leaves the run unsent until the person asks again. Relay records each
  finished run's spec, resources, measured timings, pace, outcome and site
  profile automatically (unless disabled on the relay or opted out via
  `remember: false`), so later runs on the same site or across a swarm can size
  from it or skip pilots.
