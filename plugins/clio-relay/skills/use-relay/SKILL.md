---
name: use-relay
title: Using relay's compute sites
description: Use this skill when the work or the data is on a cluster or other compute site the person names, to run jobs, commands, file transfers or services there through relay. It says how to find the sites and how to get each site's own guide.
---

# Using relay's compute sites

Relay reaches the compute sites the person has set up (a cluster over SSH, a
Globus Compute endpoint, a Tapis tenant). Its verbs are `describe`, `run`,
`exec`, `files` and `serve`; beside them, `packages` adds a JARVIS repository
the person wrote, `install` installs a package's software ahead of any run,
and `cancel` and `site_clean` stop and remove what relay started.

## Relay is the way to a site

Relay owns the connection to every site, whatever its transport, and keeps the
person's guard, their asks and the record of what ran. An `ssh`, `scp`,
`rsync` or scheduler command (`sbatch`, `squeue`, `qsub`) from a shell
reaches the site without any of those. When relay cannot reach a site,
`describe(site=...)` says why, with a typed refusal or the sign-in it needs;
that is the person's to fix, and a retry meets the same refusal. Software on
a site is installed by JARVIS through relay, from the site's Spack, modules
and MPI, so JARVIS can track it; the site's system packages (`apt`, `dnf`)
are its admins'.

## Work on a site runs as a package

A command that computes something on a site and a job you hand the scheduler
yourself both leave nothing behind. There is no job on the Compute page, no
record of which inputs and parameters gave the result, no declared output a
view can open, nothing the person can cancel, and nothing the next
conversation or a collaborator can run again by name. A number or a file you
will show the person needs all of that, so work on a site runs as a JARVIS
package: `run` with `package: {name, parameters}`.

A package exists for few programs, and none exists for a script you have just
written. That is the ordinary case, and it takes one call:

1. Write the script so it takes each input as `--name value` and writes its
   files under the folder given as `--out`. Upload it with `files`.
2. `packages(op="new", site=..., name="<repo>.<package>", script=<its path on
   the site>, parameters={name: default, ...}, outputs=[...], needs=[...])`.
   Relay makes the whole package around the script on the site and registers
   it. `needs` are the pip requirements the script imports.
3. `run(site=..., spec={"package": {"name": "<repo>.<package>",
   "parameters": {...}}})`. The script runs on a compute node; what it printed
   is in `run.log`, and `clio-run-result.json` records the parameters, the
   command and how long it took. Read `size-a-run` before planning or sending
   jobs: pilot sizing and when checks run relative to pilots and runs belong to
   `size-a-run`.

The next case is step 3 again with other parameters. A changed script is step
2 with `force=true`. Another script of the same work is step 2 with the same
`<repo>` and a new `<package>`: one repository holds them all. A program that needs more than one script, MPI, or a
live view of its output is a hand-written package (`jarvis-package`).

`exec` is for looking and preparing on the site's login side: listing,
probing what is installed, making an environment, staging or converting the
input data. It runs under the site's login allowance, a few gigabytes and a
few processor-minutes, which each result states as `login_allowance`; a
command that ends the way one past it does says so in `over_allowance`. A
scan held whole in memory, a segmentation, an analysis, a mesh or a solve does
not fit there and is not meant to: it is a package run. Relay refuses a
scheduler command through `exec` (`sbatch`, `srun`, `qsub` and the like) and a
bare executable through `run`, on every site, and the refusal gives the three
steps above.

## Reads never ask

`describe`, `exec_read`, `files_read`, `packages_read` and `runs_read` change
nothing and never ask the person, so they suit planning. `describe` lists the
sites, describes one (`site`) and observes a job or a service (`job`).
`packages_read(site=..., match="lammps")` lists the packages the site's
JARVIS root holds. `runs_read` returns typed records of past runs when
run-record memory is enabled. `exec_read` runs one read-only command as an argument list
with no shell: listings and file reads, the scheduler's queries, a node's own
state (`/proc`, `/sys`, `lscpu`, `free`), modules, quotas, `spack find` and
JARVIS's reads. Anything else is refused and names `exec` as the next step.

## Read what the site knows about itself

A site's facts are the site's own, not this skill's. `describe(site=...)`
gives them:

- `jarvis.python_version` (and `facts.jarvis.python_version`): the Python
  version JARVIS runs package and script code under on the site, which may be
  older than the Python on this machine (`packages` checks syntax and
  `requires-python` against it before registering).
- `facts.sched`: JARVIS's scheduler report: account, partitions (nodes, CPUs,
  memory, time limits), the MPI it found, and the site's skills. Idle node
  counts change by the minute; they hint when a job may start and cap no
  job's size.
- `facts.sched.installed`: the software the site already has, from its Spack
  and its modules. `packages_read` lists only JARVIS packages, so a name
  missing there may still be installed.
- `facts.resource_graph`: the site's JARVIS resource graph, with the networks
  MPI launches on and what was measured about single nodes (who, how, when).
  A node not listed is unknown, not known healthy.
- Site skills: what the person or the site's admins wrote down about the
  machine, read with `facts.jarvis.read` + `rg skill show NAME +json`.
- The person's own guide for the site, when there is one: the result then has
  a second text block holding it, and `skill.text` reads `(below)`; when relay
  cannot find the guide, the `skill` field says so. Relay also serves guides
  as MCP resources (`relay://sites/<site>/skill`);
  `files` refuses `relay://` URIs, and `describe` reads them.

`exec_read` with `facts.jarvis.read` followed by `sched info +json`, `rg facts
show +json`, `rg skill list +json` or `rg skill show NAME +json` reads them
again. A site fact changes through JARVIS, with `exec` and `facts.jarvis.exec`
followed by JARVIS's own arguments (`rg net set ...`, `rg skill set ...`),
once the person has confirmed it: a recorded fact is one the person stands
behind, so `--set_by` says who. On a guarded site `exec` takes a `plan`
saying what the command changes, and relay asks the person.

## Run work

- `run` submits a job as a PSI/J JobSpec, usually a JARVIS package
  (`package: {name, parameters}`). With tasks it returns a task; otherwise it
  waits up to `wait_s` and `describe(job=...)` observes it.
- `exec` runs one short command on the login side; `exec_read` for reads.
- `files` moves files. A file on this machine (a person's STL, a result to
  open here) moves with `files(op="upload", local_path=..., path=...)` or
  `op="download"`, at any size: relay streams it, checks its SHA-256 on the
  site and returns only metadata. `content_base64` instead carries every byte
  through the conversation. `stage` returns the SHA-256 a JobSpec input names;
  a package parameter set to the input's name gets the staged file's path.
- `serve` starts a job that serves ports. Its task completes when the service
  is ready, with each port's `address` (`host:port`) for the client; that says
  the service is up, not that the run is done.
  `serve(service=<operation>, until="steps")` waits for the run's compute
  steps to end and carries its outputs.
- A pipeline's package order is the order JARVIS starts them, not the way data
  moves: a service starts before the solver that feeds it. The direction is in
  the job card's `couplings` (each `from` feeds its `to`).
- A run does not wait for its viewer: a gate that holds the run until a view
  attaches stalls it when none does. Anything a package does wait on is judged
  by progress, failing only when that stops changing, not by a timer.

### A service beside a run

A service such as pvserver reading a run's output is sized by what it does
(the cores, memory or device its rendering needs), not by the run's node
count. Where the site shares nodes it is a small job of its own reading the
output in place on a shared file system. `lifetime.bound_to` set to the run's
operation keeps it up after the run ends, so the person sees the final frame;
that hold is charged, so `lifetime.hold_after_bound` is sized to how long they
need to look, or the service is cancelled once they have. Runs watched
together (pilots of several sizes) can share one service, unbound, whose time
limit covers all of them, their asks and queue waits; a view whose service
ends while a run still writes loses the rest. Runs far apart are better served
by one each. The service takes nodes of the run's own job (one `serve`
pipeline, each step placed with `host_slice`) only when its rendering needs
them, the site gives only whole nodes, or it cannot read the output from a job
of its own. A service package's `linger` keeps it serving briefly after the
run so the view draws its last steps; `cancel` once the view has them frees
the nodes at once.

### Outputs and storage

Runs write under the site's outputs directory (`describe`'s
`info.facts.outputs_dir`), and relay refuses a path under its own
`~/.clio-relay`. What runs write counts against the person's storage, and
most sites cap it. A pilot shows what one saved step or restart writes, so the
real run's total belongs beside its time and node-hours, next to what `quota`
or `df` says is free; a run that would not fit is the person's to settle,
since every fix changes what they get back. When they ask to free space,
say what a run's directory holds and its size, bring back what they still
want, then `files(op="delete", path=<its run_dir>, recursive=true)`.

### When relay or JARVIS refuses

A refusal carries a typed reason in `structuredContent.refusal`, and a
pipeline JARVIS refuses lists its issues in `refusal.data.issues`, each
naming the field to change. A `result.service_error` means relay could not
bring a running service here while the job runs on; its `reason` says why.

## Research the application before writing for it

Before writing an application's input or a package for it, learn how it
works: its source, documentation, examples and published work that used it.
Its rules live there, not in what a job happens to accept. When the
application rejects something, find the check that raised the message and
read what it requires. A guess submitted again spends a job and its queue
wait to learn what reading would have told you, and a guess that passes can
still be wrong. When the research does not settle it, bring it to the person.

## Size a job

Before planning any job for a site's scheduler, read the `size-a-run` skill:
the first jobs at a site are its pilots. A real run's time limit is its
projection times a margin, larger the less the projection is trusted: sites
charge the time a job used, so an underprovisioned run is killed and wasted
while an overprovisioned one only starts later.

## A view of the run

A live view lets the person and you see whether the science looks right while
there is still time to change it. For a run that computes over a space it is
that state across its domain (fields, particles, a structure), in the case's
own coordinates and units, beside what the case is built around (a geometry,
a molecule), opened in ParaView as the run writes it. A reduced value (a
probe signal, a residual) shows less; its chart sits beside the view, not in
its place. A run with no space, such as a circuit, has its series as its view.

While planning, find from the program's documentation and source how it
writes its state: the output options and formats, when each file is complete
enough to read (one held open until the run ends is not), and any request it
takes while running to write its state now. The plan names the output the
view follows. Where nothing can be followed while the run goes, the person
chooses before approving: a changed build, a view after the run, or none. A
plan that quietly falls back to a view after the run has made that choice for
them. Where it can be followed, the view and its pvserver are part of the
run's budget, not a cost to trade away.

In the plan, say what the view shows and how often and how finely it is
written, in the program's own terms. Its first frame is the starting state,
so a wrong start shows before a step is spent. Frames come at a wall-clock
pace that suits watching (every few minutes on a long run, more often on a
short one), turned into the program's output interval by the run's rate; a
fixed frame count spread over the run leaves its start with one. The person
watches it whether or not you are woken, so how often you are woken does not
set its pace. Where the run's end is not known ahead and the output setting
needs one, give the run's own limit. Writing the view stays a small share of
time and disk, and every run writes it, pilots too: a pilot shows the view
moving past its first frame where the person watches it (the capture's
`person_view`), and what it costs.

The view reads the output where it is written, through a ParaView that
reaches it there (see `paraview-scenes`; on a scheduler's nodes, a pvserver
relay serves with the run). A copy fetched to this machine is not that view:
it moves every frame over the network and shows the run only as of its last
fetch. Another run's view shows another run, and frames counted on disk are
not a view.

The view is also your evidence. When woken, look at it (its `capture`, with
the measure tools for exact values) and read it against what the physics and
input give by then: where the state should be, how far it has spread, its
range and units. A view that shows nothing, one colour, or a state the
physics does not give is a finding to explain before the run's numbers are
trusted: a wrong display is fixed in the view, a wrong state is the run's.

## Packages are applications, cases are inputs

A package is one application, written generically, taking that application's
own input (a script, a namelist, an input bundle). The case the person asks
for is that input, not a package; a package built around one case serves only
that case. `packages_read(match="<application>")` shows whether the site
already holds one, and its `contract.yaml` says which input it takes. Packages
already in the site's root and software already on the site weigh in choosing
an application when several fit, and are reused; only what is missing or
unfit is written. A package that misreads what its program prints or writes
is unfit even when the data is sound, since its record is what the person,
relay and later runs read: fix it as its next version before the run. Writing
or changing a package is the `jarvis-package` skill. jarvis-cd's `builtin`
packages are not on a site relay set up, since they hardcode a case or a
site, but they still show how an application installs and launches.

## A site's packages

`run` runs only a package the site's JARVIS root holds, named
`<repository>.<package>`. Relay sets the root up once per site, at the
jarvis-cd and clio-jarvis commits its release pins. `install` on a site not
set up, or set up at other pins, sets the root up first after the person's
yes and ends there (called again, it installs the software); `run` and
`serve` there refuse and name that step. A package the person wrote reaches
the site with `files`
(its repository directory, into their space) and is registered with
`packages(op="add", site=..., path=...)`; `files` keeps it between this
machine and the site, where a git push would publish it. Adding runs nothing.
Each package's review identity is its digest on the site, so an edit is
reviewed again, and a job's unreviewed packages come as one review.

## Install ahead of a run

`install(site=..., package={...})`, or `packages=[...]` for everything a plan
runs, is `run`'s install step on its own: nothing launches. One call for all
of a plan's packages gives the person one review, one set of questions and one
build, and the later `run` goes straight to its job. JARVIS first checks what
the site has, then builds only what is missing, after the person approves.
The approval names what it builds, where, and for how long; a build longer
than one job needs another `install`, which builds only the rest.

## Questions JARVIS asks

JARVIS asks what it cannot decide alone (which MPI, where checks and builds
run, which Spack, how a package installs), and relay turns each into an ask
for the person, with JARVIS's recommendation and evidence. JARVIS keeps the
answers for the site, so they are not asked again. MPI and compiled codes come
from the site's Spack and modules: a pip or conda MPI does not span nodes on
the site's fabric, and one placed with `exec` is one JARVIS does not track.
When JARVIS has no Spack on the site, its question offers a `prepare` command
that chains a JARVIS Spack to the site's, for a person who cannot write to the
site's own (the `spack` skill has the details). When a queued job's start is
far off and another partition would take it now, relay asks whether to move
it; JARVIS moves the same job, keeping its place in a way a cancel and resubmit
would not.

## Site facts JARVIS is unsure of

JARVIS decides deployment details (such as the network MPI launches on) by
fixed rules, and says nothing when its pick is sure. When a pick rests on
something it cannot settle, it raises a `site_fact_uncertain` issue instead of
guessing, in a refusal, a run's `result.issues`, a task's question, or
`rg facts show +json`. The issue carries what is uncertain, the ranked
candidates and why, the evidence, JARVIS's pick and what follows if it is
wrong, read-only probes, and the accepted answer form. A `block` issue stops
the submit; an `advisory` one lets the run go with JARVIS's pick, and matters
when the run is slow or failing the way it describes.

Settling one is finding out what this cluster really does: run its probes
(light ones through `exec_read` on the login node, anything that must see
compute nodes as a JARVIS job), read the site's skills, and bring the person a
proposal they can judge: the value, the evidence, the consequence if wrong,
and what changed since any previous answer. Once they confirm, record it with
`facts.jarvis.exec` + `rg facts answer <issue_id> --value <value> --reason
"<evidence>" --set_by <person> --proposed_by <agent> +json`. JARVIS then uses
it and stays silent until the evidence changes; `rg facts forget <fact>` drops
it.

## Long runs and failed runs

An install, the queue and the run can take hours. CLIO wakes the conversation
when a task ends or needs the person, but not when its numbers change:
`observe_tasks` with `notify=true` and `progress_every_s` wakes you on its
status as often as you set. Set it on every run whose numbers can change what
you do before it ends: a pilot's numbers are what end it, and a real run's
pace says early whether its time limit holds. A job waiting in the queue says
so in `result.queue`, with its estimated start.

Whenever you look at a running job, check its pace against what the person
needs. A package that reports steps gives `result.progress.data.pace` from
its second step: seconds per step, the projected end, the time limit's end
and the margin (negative when the limit ends the job first). Where the
package does not report steps, take the rate from the times the run printed.
When the projection lands past the limit, or costs far more than the person
meant to spend, bring them the decision early, while time can still change
the outcome: more of the site's nodes (restarting from its latest restart
point where it writes one), a longer partition, or stopping. Say the measured
rate and the projection. Waiting on is one of the options for the person to
choose, not one taken for them by silence.

When the pace falls well short of the pilots or the run's own earlier steps,
find why first. A heavier phase, or worse scaling at this size, is the work's
own rate and sizes what follows. A degraded resource (a slow node, a
contended file system) is a fault: size what follows from the healthy rate. A
parallel run goes at its slowest unit's pace, so read its units side by side
on the job's own nodes (`exec_read` with `srun --jobid=<id> --overlap -l
<command>`). Files written on one node reach a reader on another late,
tens of seconds while the writer holds them open, so a stale or missing
reading there is first the reader's view: the writer's own counters say
whether it is still writing. Stopping a run over a gap in what watches it
ends healthy work for the watcher's fault.

When a run ends, its outputs are on the site, and the person has only what
reaches this machine. What they asked to see or will work with comes here
with `files(op="download")`, or is shown by a view reading it in place,
before you say what the run found; your answer says where the rest is.

When a run fails, `result.issues` (JARVIS's typed issues) usually says more
than the logs. An `mpi_network` issue means the ranks could not reach each
other on the network JARVIS launched them on; it names the networks the nodes
share, and the confirmed fix is recorded with `rg net set` for every later
job. A failed install names the package Spack was building and holds the
whole log in `install_log`. A fix belongs where the cause lives (a package
parameter, an answer to JARVIS, the site's Spack), and the same `run` then
picks it up; the real decisions in it, such as a compiler or a larger
allocation, are the person's.

## Stop a service, clean a site

`cancel(operation=...)` ends a job or stops a service. JARVIS runs the
pipeline's own clean stop first when a package declares one; otherwise the
scheduler cancels it, and either way every rank on every node ends, so a
package needs no stopper of its own. What bounds a scheduled job when nothing
else does is its time limit, which holds whether or not this machine or the
link is up, so no watcher of your own is needed to bound its cost. A pilot
sent with `pilot: true` is cancelled by you once its rate settles, without a
further ask, since the person approved that end. Relay confirms any other
cancel with the person itself, so a question of your own first asks twice.

`site_clean(site=...)` removes relay's deployment so the next use deploys it
again. It asks first, keeps the site's Spack store and JARVIS's recorded
answers, and refuses while relay's jobs still run there, naming each.
`forget_decisions=true` also forgets the answers, for a person who wants to
be asked again from nothing. What relay's runs wrote is the person's: the
clean keeps it and lists it, unless `remove_outputs=true`.
