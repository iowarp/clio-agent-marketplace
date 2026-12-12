---
name: jarvis-package
title: Writing a JARVIS package for relay
description: Use this skill to write a new JARVIS package that relay can install and run on the person's compute sites, for an application the site's JARVIS root holds no package for (packages_read), or to change one it holds that does not fit the run (it misreads what its program prints or writes, or lacks what the run needs), reusing a build already on the site (facts.sched.installed, under any name the application goes by) when one fits. The package is generic and takes the application's own input; the person's case is that input, not a package. It says where the clio-jarvis examples are, how the repository is laid out, what its contract must hold, how to check it and how it reaches a site.
---

# Writing a JARVIS package for relay

`packages_read(site=..., match="<application>")` lists the packages the
site's JARVIS root holds; a package already there for the application takes
the person's case as its input (see `use-relay`) once it reads its program
right. One known to misread what its program prints or writes is fixed
before the run, as its next version (below): working around it leaves every
run's record wrong. A package is for the
application, not the case: it takes the application's own input (a script, a
namelist, a settings file, or several files as one input bundle) as a
parameter, and the case reaches it as that input. A package built around one
case (an obstacle flow, one protein) cannot run the next case.

Research the application before writing its package or a case for it (see
`use-relay`): its source, documentation and examples say what its input must
hold and what its checks reject.

Relay runs a program on a site as a plain JARVIS package with a contract:
`pkg.py` (the JARVIS class), `contract.yaml` (what relay reads before it runs
anything), and the providers `progress.py` and `artifacts.py`. clio-jarvis's
packages are the models to copy. The separate Jarvis connector drives a
JARVIS-CD of its own and is not needed to write, add or run a package through
relay.

## Read clio-jarvis

clio-jarvis is in every site root relay set up, at the commit relay pins:
`packages_read` gives each `clio_jarvis.*` package's `repo_dir`, and
`files(op="read")` reads it there. It is also public at
`https://github.com/iowarp/clio-jarvis`. Its repository directory holds:

- `clio_jarvis/_contract/`: the shared helpers the packages import
  (`spec.py` with `load_contract`, `runtime.py` with the provider adapters,
  `publisher.py` with `PollingPublisher`, which hands package code the
  program's stdout and, every second while it runs, a turn to publish what
  it has written whole (`lammps` and `gromacs` use it); files the ranks
  write on other nodes reach it late through the shared filesystem, so how
  fresh each is comes from its own counters, not the reader's clock), `files.py`,
  `flushwrap.py`, `fetch.py`). They are ordinary repository code,
  loaded the way JARVIS loads any repository.
- `clio_jarvis/<package>/`: the packages. The one nearest to the new program
  is the closest model: `gray_scott` (a short MPI solver with a growing BP5
  output), `wrf` (a case fetched on the site, one netCDF file per step, a
  Spack builtin recipe), `warpx` (a native inputs file, one AMReX plotfile
  per interval, a Spack recipe subclassed to fix one fault), `lammps` (a
  native input script, one particle frame per dump interval), `gromacs`
  (GROMACS's own case files, the gmx stages before the watched run, one frame
  per output interval) and `pvserver` (a service).
- `clio_jarvis/_spack/`: clio-jarvis's Spack recipes, only for what upstream
  Spack lacks or builds wrongly.
- `schemas/package-contract.v1.json`: the contract's schema, which settles
  any part of the contract.

## The repository's layout

The package lives in the person's workspace as a JARVIS repository of its
own, named for the work (`md_pkgs`, say). The outer directory and the package directory
inside it carry the same name:

```
<repo>/                        the directory you copy to the site and add
  pyproject.toml               [project].dependencies: what the code imports
  schemas/                     a copy of clio-jarvis's schemas/
  <repo>/
    __init__.py
    __main__.py                a copy of clio-jarvis's, for validate
    _contract/                 a copy of clio-jarvis's _contract/, unchanged
    _spack/                    only when a package brings its own recipes
    <package>/
      pkg.py  contract.yaml  progress.py  artifacts.py  [selftest.py]
```

`_contract` finds `schemas/` two levels above itself, so it works only in
this shape and as an unchanged copy. The copied `pkg.py`, `progress.py` and
`artifacts.py` import from `<repo>.` instead of `clio_jarvis.`. The
package's name for `run` is `<repo>.<package>`. Nothing in the repository
imports, subclasses or calls a jarvis-cd `builtin` package or clio-jarvis:
a site relay set up has no `builtin` repository, and the copy of `_contract`
makes the repository stand alone.

## Write pkg.py and contract.yaml

- `pkg.py` subclasses JARVIS's own `jarvis_cd.core.pkg.Application` (or
  `Service` for a service) and returns its parameters from `_configure_menu`
  as one literal list of literal dicts, each with `name`, `msg` and `type`.
  JARVIS lists that menu without importing the package, so it has to be
  literal. The job's scheduler block, which relay builds from the run's
  resources, sizes the allocation and never reaches the package: the run's
  pipeline gives the package its own `nprocs` and `ppn` to match that
  layout, and JARVIS calls `start`, `stop` and `clean`. An
  optional `check_config(self, config)` raises on a configuration the
  program would reject, before the person is asked or any job starts, and its
  message reaches you as the refusal's own words. It writes nothing, but it
  may read a file the configuration names (the input on the site's shared
  file system) to check the run's values against what that input sets. A
  check left to `start` fails only after the person has said yes and the job
  has waited in the queue.
- Take the application's input as a parameter naming a file (`script`, say,
  or `input` for a bundle unpacked into the run directory). A run sets it to
  the name of a job input, and relay puts that file in place (see `use-relay`).
  Keep every case-specific value in that input, not in `pkg.py` or the contract.
- One run is one piece of work. When the person's work has parts that do not
  depend on each other (independent stages, cases or ensemble members), each
  is its own run of the package with its own input, not a loop inside one:
  run in series in one job they take the sum of their times on the same
  nodes, and as separate runs they can go side by side. A part that needs
  another's output is a later run that takes it as its input.
- Expose the application's own parallel-decomposition controls as
  parameters. Many MPI codes split the work further than the rank count,
  through options of their own: groups of ranks that each take part of the
  problem, a process grid, a domain split, task or band groups. Read the
  application's parallel documentation for every such control it has, and
  make each one a parameter, passed where the application reads it (its
  command line, usually). Default each to the application's own default, so
  leaving it unset runs as the program would, and say in `msg` what it
  splits and what it must divide. A package with only the input and the rank
  count leaves the person no way to choose how a run divides its work for
  its size.
  A control that lives inside the application's input file
  stays in that input. Leave threads per rank alone: JARVIS sets them from
  each rank's share of the allocation.
- The contract needs every part: `parameters`, `resources`, `sizing`,
  `outputs`, `progress`, `provenance` and `selftest`, plus `service` for a
  service. A missing part refuses the package and names it. `title` is
  optional. The install is not a contract part: it lives in the menu (below).
  `selftest` is a tiny case, run the way a real run ends, showing that the
  package launches the program and that its progress, output and outcome
  parts read what the program really prints and writes. It is for whoever
  writes or changes the package, on a site where that copy has not run yet.
  Pilots stop once their rate settles, so they never show how a run ends.
- Write `sizing` so an agent can size a run against a partition: `ranks`
  names the problem's own parallel units (k-points, pools, images, domains,
  the process grid) and how the rank count and each decomposition control
  should relate to them, the memory each rank's share needs (a floor under
  the sizes, not a size to start from) and the most pieces the input can be
  cut into (where speedup flattens is the pilots' to measure), each as a rule
  over the problem's units, not a number; `nodes` follows from filling each
  node, its physical cores (ranks times threads per rank) for a build that
  runs on the CPU or its devices for one that runs on them, and is one for a program that cannot span
  nodes. Say there which input sets how much work a run does, how long
  the application's startup, tuning or load balancing lasts before its cost
  per unit of work settles, and which parts write output or change cost as
  the run goes, so a pilot can end once it settles (see `size-a-run`). The
  steps its progress reports are the finest unit that repeats many times
  within a pilot (an inner solver iteration inside a longer outer step, with
  the residual it reaches), since a pilot paced only by a unit longer than
  itself shows nothing moving until that unit ends, and a loop that stalls or diverges
  shows only in that residual. When
  the application takes a request to end cleanly while it runs (a signal, a
  file it watches; its documentation says), the package defines its own
  `stop()` to send it, and `cancel` runs that before the scheduler cancels
  the job. When the application can tell how long that clean end takes
  (its log reports the time to its next flush or checkpoint, say),
  `stop()` passes it on with `self.stopping_within(seconds, reason)`, and
  JARVIS waits that long, within the job's limit, before it releases the
  nodes; otherwise it waits two minutes, and an end that needs longer
  loses what it had not yet written. When the application honours that request and ends cleanly, the
  check that calls a run complete accepts the shorter run and records how
  far it got. A run ends before its input's own end only through that
  `stop()`, when its numbers say so, so the package adds no setting of its
  own that ends it after a set time or step count. Nor does it add a
  watcher that holds or ends a run on its own reading of memory, rank
  placement or telemetry: the job's limit (or `cancel`) bounds what it
  spends, a whole node's memory is the job's, and a program short of memory
  stops with its own error in its log, where a pilot shows it. Such a
  watcher reads counters a site may not keep, so it ends or blocks healthy
  runs. Write no node or
  rank count as a default or an example: the case's numbers live in its
  input, and the machine's in `describe`. When the program writes restart
  state as it runs, `artifacts.py` names it with the   `checkpoint` role:
    relay's job card then shows the newest one written, so
  whoever watches the run learns of each, and a later run can restart from it.
- The menu's `install_method`, `install_query` and `install_repos` say how
  JARVIS installs the software. `spack`, the method for every application,
  takes a Spack spec as `install_query`. A spec on the `mpi` virtual, with no
  MPI pinned, reuses the site's MPI. `install_query` names a Spack package and
  only the variants or version bounds the run needs; JARVIS offers any build
  already on the site that matches it (`facts.sched.installed` in `describe`,
  when present), whatever version name it carries. A fitting build there can
  carry any name the application goes by (project, repository, program) in any
  namespace, which may differ from the recipe you would write, and it matches only
  under the name it carries. A build's hash and prefix belong to one site,
  not the package: `install_query` leaves them out, and JARVIS names any
  matching site builds it offers. When the person takes one, JARVIS applies it
  as `install_method: site` and names that build in `install_site` (its
  `spack_hash` and prefix), so a `check_config` that needs one particular
  build reads those, not the method. Only when none fits does
  JARVIS build one: from upstream Spack's recipe when it has one, as `wrf`
  does, or from a recipe in `_spack/` when upstream Spack lacks one. A recipe that
  fails for the variants needed can be subclassed in the repository's
  `_spack/` with only the fault fixed, as clio-jarvis's `warpx` recipe does,
  and listed in `install_repos` (relative to the package directory,
  `["../_spack"]`). A recipe that patches the application for relay's tooling
  builds something other than the application. A Spack recipe is not a
  JARVIS package, so this is no `builtin` dependency.
- `pip`, `conda` or `container` is only for software with no MPI and nothing
  compiled against the site, such as a Python-only analysis tool. The
  contract refuses an MPI (or an MPI decomposition) installed with pip or
  conda: an MPI code is a Spack package, whatever else it offers.
- The package launches the program as the run asks and fixes nothing about
  its size: an MPI program as the run's `nprocs` ranks, `ppn` per node,
  through JARVIS's own `Exec(command, MpiExecInfo(nprocs=..., ppn=...,
  hostfile=self.hostfile, env=self.mod_env, ...)).run()`, as in `gray_scott`.
  It sets no rank, node, thread or device count of its own; how the program
  uses what it is given is the program's, through the controls above, each at
  the application's default. Site facts come from JARVIS and the resource
  graph, not from `pkg.py`: `shared_dir` and `private_dir` are where it
  writes. JARVIS launches on the package's own hosts inside the job, and
  refuses a layout that does not fit them rather than changing it. An
  `mpirun` line, module, launcher flag, node name or site path in the package
  ties it to one site. jarvis-cd's own `builtin` packages hardcode these; one
  in jarvis-cd's repository (`builtin/` in grc-iit/jarvis-cd) still shows how
  an application installs and launches.
- A value is a literal, `{param: name}` or two-operand arithmetic, `div`,
  `mul`, `add` or `ceil_div`, whose operands are numbers, parameter names or
  more arithmetic: frames that include the first are
  `{add: [{div: [nsteps, nstout]}, 1]}`.
- Give the package the output a live view follows (see `use-relay`, "A view
  of the run"), so the person, and you, can check the run as it goes. When
  the program writes it through its own input, the case turns it on. The
  output's `path` and `path_kind` (`file`, `directory` or `glob`) name its
  files as the program does, from parameters every run sets, with a glob for
  any part that comes from inside the input or that the program makes up
  itself (a stem, a probe name, an extent, a step number), narrow enough to
  leave out companion files beside it. Any part of it the caller must type,
  rather than one the package finds, leaves the view off in every run that
  omits it. A
  snapshots output gives its `reader` (a ParaView reader's name), `follow` and
  `display`. `follow.signal` is `reader-time-steps` when the reader finds new
  steps in a `file` or `directory` at a known path, `file-count` for a `glob`
  that gains a file each frame, and `mtime` for a `file` or a `glob` of one
  file reread whole when it changes. The run never waits for a viewer. A
  finished step need not mean a closed file: a view published only once the
  run ends shows nothing while the run can still be changed. So the view
  follows the program's own output while it is written, from the point the
  program says a step is finished (its source or documentation tells, such
  as a flush followed by its index naming the step); or files it closes step
  by step; or package code converts each finished step. File locks or
  open-for-write marks can stop a reader. Package code can then publish, as
  separate files a viewer can open, what it can safely read of each finished
  step. For HDF5, `HDF5_USE_FILE_LOCKING=FALSE` in the run's environment
  turns off the locks, not the marks; a copy of a file still open may keep
  them. A state over a space is shown where the case puts it: in the case's
  coordinates and units, on its mesh, with its axes. Where the program
  writes it in its own index order, with axes rotated or reordered, or in
  one piece per process or device, the reader or package code maps it back
  and places each piece where it lies, adding no gap or overlap the case
  does not have; a file format can order axes differently from the program
  writing it. The reader the view names, opened on frames from a small run
  split as the real one is, shows whether the pieces join. The pace it publishes at is set by
  the run, as steps or time between frames (see `use-relay`). The package
  publishes from the run's start; held back until the run ends, the output
  gives no view. So the package declares the view before
  the first pilot, from source or documentation showing how finished output
  can be read while the program runs, or from a small run that shows it;
  the pilot then shows the view following at its size, not whether there is
  one. A program can write its state more than one way (several outputs or
  formats, or a request it takes while running to write one now: a signal it
  catches, a file it checks between steps, a command), and one it rewrites in
  place says nothing of the others. Its documentation names its outputs; its
  source shows the requests it takes (the signals it handles, the files it
  looks for). Changing the program's source to add a view builds a different
  program from the one the person named, which every site then has to build
  and trust. Where none of them can be followed, the plan says so, and
  the person chooses what gives the view (a setting or format that writes
  step by step, a run split at restarts, a changed build) or goes without it.
- `progress.step_pattern` matches a line the program prints on the
  package's stdout as it goes, saying how far it has got, with a named group
  `step`; it need not come at every step. `done_pattern` matches its last
    line. The run's outcome is the program's own: its exit status and what it
    says at its end. A line the package cannot read leaves that value unknown;
    it does not make a finished run a failure. Give `total`, the steps a run
    takes, as a value over its parameters;
  for work that stops on its own (a relaxation that converges, an adaptive
  solver), the most it allows. JARVIS records when each step was seen, and
  relay turns that into the run's pace and its projected end beside the time
  limit, which is how anyone watching learns early that a run will not finish
  in time.
- The steps are either the frames of one snapshots output, which
  `progress.output` names, the step being the frames written so far, or the
  program's own steps (timesteps, iterations), with no `output`. Then each
  snapshots output whose frames come at a fixed spacing gives `every`, how
  many steps apart they are, and `first`, the step of its first frame when
  that is not step 0, both as values over the parameters; where the first
  frame lands is in the program's documentation or source. `expected_steps`
  is the frames a run writes, where that is known. An output followed by
  `mtime`, such as a table of a value over time or one file a glob matches,
  has no `every` or `expected_steps`: the viewer rereads it whole each time
  it changes.
- Give the package a `version` and raise it with every change. The review
  identity is the digest of the package directory and the repository's `_*`
  files as they sit on the site, so any edit is reviewed again. A change to a
  package the site already holds, a fix included, is that package's next
  version, not a second package for the application; finished runs keep
  the record of the version they ran.

## Checking it and adding it

`python -m <repo> validate <package>`, from the outer `<repo>/` directory,
checks the package statically on this machine and names the part at fault;
`python -m <repo> describe <package>` prints what relay reads. The program,
its self-test and its unit tests need the site's software, so they run on the
site. On the site the package code runs in JARVIS's own Python, which has
jarvis-cd and nothing of this machine's: `pyproject.toml` names in
`[project].dependencies` every module the repository's code imports beyond
jarvis-cd and the standard library (the copied `_contract` imports `pyyaml`
and `jsonschema`), and relay shows them in the package's review and installs
them there once it is approved.

The outer `<repo>/` directory reaches the site with `files`, into the
person's space there, and `packages(op="add", site=..., path="<that directory
on the site>")` registers it in the site's root; relay lists the site's
packages again, and `force: true` replaces an earlier copy of that
repository. The site checks the configuration again before any job starts and
returns its issues typed, naming what to change; an edited copy goes up with
`files` the same way.