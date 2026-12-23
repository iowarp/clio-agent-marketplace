---
name: jarvis-package
title: Writing a JARVIS package for relay
description: Use this skill to write a new JARVIS package that relay can install and run on the person's compute sites, for an application the site's JARVIS root holds no package for (packages_read), or to change one it holds that does not fit the run (it misreads what its program prints or writes, or lacks what the run needs), reusing a build already on the site (facts.sched.installed, under any name the application goes by) when one fits. The package is generic and takes the application's own input; the person's case is that input, not a package. It says where the clio-jarvis examples are, how the repository is laid out, what its contract must hold, how to check it and how it reaches a site.
---

# Writing a JARVIS package for relay

A single script of your own (a conversion, a segmentation, an analysis, a
mesh) needs none of what follows: `packages(op="new", ...)` makes its package
in one call, as `use-relay` describes under "Work on a site runs as a
package". This skill is for a package written by hand: an application with
its own input files, an MPI program, a service, or a run whose output a view
follows while it goes.

A package is for the application, not the case: it takes the application's
own input (a script, a namelist, a settings file, or an input bundle) as a
parameter, and the person's case reaches it as that input, so the next case
needs no new package. Research the application first (see `use-relay`): its
source, documentation and examples say what its input must hold and what its
checks reject. A package the site already holds that misreads what its
program prints or writes is fixed as its next version before the run, since
working around it leaves every run's record wrong.

A package is a plain JARVIS package with a contract: `pkg.py` (the JARVIS
class), `contract.yaml` (what relay reads before it runs anything), and the
providers `progress.py` and `artifacts.py`. The separate Jarvis connector
drives a JARVIS-CD of its own and is not needed to write, add or run a package
through relay.

## Read clio-jarvis

clio-jarvis's packages are the models to copy. It is in every site root relay
set up (`packages_read` gives each `clio_jarvis.*` package's `repo_dir`, and
`files(op="read")` reads it) and public at
`https://github.com/iowarp/clio-jarvis`. It holds:

- `clio_jarvis/_contract/`: the shared helpers the packages import, such as
  `load_contract`, the provider adapters, and `PollingPublisher`, which hands
  package code the program's stdout and, every second, a turn to publish what
  it has written whole. Files that ranks on other nodes write reach it late
  through the shared file system, so how fresh each one is comes from its own
  counters, not the reader's clock.
- `clio_jarvis/<package>/`: the packages. The nearest one to the new program
  is the closest model: `gray_scott` (a short MPI solver with a growing BP5
  output), `wrf` (a case fetched on the site, one netCDF file per step),
  `warpx` (a native inputs file, a Spack recipe subclassed to fix one fault),
  `lammps` (a native script, one particle frame per dump), `gromacs` (stages
  before the watched run) and `pvserver` (a service).
- `clio_jarvis/_spack/`: recipes only for what upstream Spack lacks or builds
  wrongly.
- `schemas/package-contract.v1.json`: the contract's schema, which settles any
  question about the contract.

## The repository's layout

The package lives in the person's workspace as a JARVIS repository of its own,
named for the work (`md_pkgs`, say):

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

`_contract` finds `schemas/` two levels above itself, so it works only in this
shape. Copied code imports from `<repo>.` instead of `clio_jarvis.`, and the
package runs as `<repo>.<package>`. Nothing imports a jarvis-cd `builtin`
package or clio-jarvis: a site relay set up has no `builtin` repository, and
the copied `_contract` makes the repository stand alone.

## pkg.py

- It subclasses `jarvis_cd.core.pkg.Application` (or `Service`) and returns
  its parameters from `_configure_menu` as one literal list of literal dicts
  (`name`, `msg`, `type`), since JARVIS lists the menu without importing the
  package.
- The application's input is a parameter naming a file; a run sets it to a
  job input's name and relay puts the file in place. Every case-specific value
  stays in that input.
- It launches the program as the run asks and fixes nothing about its size:
  an MPI program as the run's `nprocs` ranks, `ppn` per node, through
  `Exec(command, MpiExecInfo(nprocs=..., ppn=..., hostfile=self.hostfile,
  env=self.mod_env, ...)).run()`, as `gray_scott` does. Site facts come from
  JARVIS and the resource graph (`shared_dir`, `private_dir`); an `mpirun`
  line, module, launcher flag, node name or site path ties it to one site.
  Threads per rank are JARVIS's, from each rank's share of the allocation.
- The application's own parallel-decomposition controls (rank groups, a
  process grid, a domain split, k-point or band groups) are each a parameter,
  passed where the application reads it, defaulting to the application's own
  default, with `msg` saying what it splits and what it must divide. Without
  them the person has no way to choose how a run divides its work for its
  size. A control inside the input file stays there.
- One run is one piece of work. Independent parts (stages, cases, ensemble
  members) are separate runs, which can go side by side; in a loop inside one
  job they take the sum of their times. A part that needs another's output is
  a later run taking it as input.
- An optional `check_config(self, config)` raises on a configuration the
  program would reject, before the person is asked or a job queues, and its
  message reaches you as the refusal. It may read the input it names; a check
  left to `start` fails only after the yes and the queue wait.
- When the application takes a request to end cleanly (a signal, a file it
  watches), `stop()` sends it, and `self.stopping_within(seconds, reason)`
  passes on how long the clean end takes when the application can tell, so
  JARVIS waits that long before releasing the nodes (two minutes otherwise).
  The completion check then accepts the shorter run and records how far it
  got. A run ends early only through `stop()`, so the package adds no setting
  that ends it after a set time or step count, and no watcher that holds or
  ends it on its own reading of memory or telemetry: the job's limit bounds
  what it spends, a program short of memory stops with its own error, and
  such a watcher reads counters a site may not keep.

## contract.yaml

Every part is required (`parameters`, `resources`, `sizing`, `outputs`,
`progress`, `provenance`, `selftest`, plus `service` for a service); a missing
one is refused by name. A value is a literal, `{param: name}` or two-operand
`div`, `mul`, `add` or `ceil_div`: frames including the first are
`{add: [{div: [nsteps, nstout]}, 1]}`.

- `sizing` lets an agent size a run against a partition (see `size-a-run`).
  `ranks` names the problem's own parallel units and how the rank count and
  each decomposition control relate to them, the memory each rank's share
  needs (a floor, not a starting size) and the most pieces the input can be
  cut into, each as a rule over the problem's units, not a number. `nodes`
  follows from filling each node's physical cores, or its devices for a build
  that runs on them, and is one for a program that cannot span nodes. Say
  which input sets how much work a run does, how long startup or tuning lasts
  before the cost per step settles, and what changes cost as the run goes, so
  a pilot can end once it settles. Write no node or rank count as a default
  or example: the case's numbers live in its input, the machine's in
  `describe`.
- `progress.step_pattern` matches a line the program prints as it goes, with
  a named group `step`; `done_pattern` matches its last line; `total` is the
  steps a run takes (for work that stops on its own, the most it allows).
  The steps are the finest unit that repeats many times within a pilot (an
  inner iteration with its residual rather than a long outer step), since a
  pilot paced by a unit longer than itself shows nothing moving, and a loop
  that stalls shows only in that residual. Relay turns the seen steps into
  the run's pace and projected end. The run's outcome is the program's own
  (its exit status and last words); a line the package cannot read leaves a
  value unknown, it does not fail a finished run.
- The steps are either the frames of one snapshots output (`progress.output`)
  or the program's own steps. Then each snapshots output at a fixed spacing
  gives `every` and, when its first frame is not step 0, `first` (the program's
  documentation or source says where it lands); `expected_steps` is the frames
  a run writes where that is known. An output followed by `mtime` has neither.
- `selftest` is a tiny case run the way a real run ends, showing that the
  package launches the program and that its progress, output and outcome
  parts read what the program really writes. Pilots stop once their rate
  settles, so they never show how a run ends.
- `artifacts.py` names restart state with the `checkpoint` role, so the job
  card shows the newest one and a later run can restart from it.
- `version` rises with every change. The review identity is the digest of the
  package and the repository's `_*` files on the site, so any edit is reviewed
  again; a fix is the package's next version, not a second package, and
  finished runs keep the record of the version they ran.

## The output a view follows

The package gives the output a live view follows (see `use-relay`, "A view of
the run"), so the person and you can check the run as it goes.

- The output's `path` and `path_kind` (`file`, `directory` or `glob`) name its
  files as the program does, from parameters every run sets, with a glob for
  any part the program makes up or the input sets (a stem, a step number),
  narrow enough to leave out companion files. A part the caller must type
  leaves the view off in every run that omits it.
- A snapshots output gives its `reader` (a ParaView reader's name), `follow`
  and `display`. `follow.signal` is `reader-time-steps` when the reader finds
  new steps at a known path, `file-count` for a glob that gains a file per
  frame, and `mtime` for one file reread whole when it changes.
- The view follows the output while it is written, from the point the program
  says a step is finished (its source or documentation tells), from files it
  closes step by step, or from package code converting each finished step to
  files a viewer can open. Output published only when the run ends gives no
  view while the run can still change. File locks or open-for-write marks can
  stop a reader; for HDF5, `HDF5_USE_FILE_LOCKING=FALSE` turns off the locks,
  not the marks. The package declares how the view follows before the first
  pilot, from the source or documentation; the pilot (`size-a-run`) then
  shows it following at size.
- A state over a space is shown where the case puts it: in its coordinates and
  units, on its mesh. Where the program writes in its own index order, with
  axes reordered, or one piece per process or device, the reader or package
  code maps it back and places each piece where it lies, with no gap or
  overlap the case lacks. A pilot split as the real run is (`size-a-run`) shows
  whether the pieces join.
- A program may write its state more than one way (several outputs, or a
  request it takes while running to write one now); its documentation names
  its outputs and its source shows the requests it takes. Changing the
  program's source to add a view builds a different program from the one the
  person named. Where none can be followed, the plan says so and the person
  chooses.

## How it installs

The menu's `install_method`, `install_query` and `install_repos` say how
JARVIS installs the software.

- `spack` is the method for every application: `install_query` names a Spack
  package and only the variants or version bounds the run needs, with an MPI
  dependency on the `mpi` virtual so the site's MPI is reused. JARVIS offers
  any matching build already on the site, so the query leaves out hashes and
  prefixes, which belong to one site. A fitting build there may carry any name
  the application goes by, and matches only under the name it carries. When
  the person takes one, JARVIS applies it as `install_method: site` with the
  build in `install_site`, which a `check_config` that needs one build reads.
- Only when nothing fits does JARVIS build: from upstream Spack's recipe, or a
  recipe in `_spack/` when upstream lacks one. A recipe that fails for the
  needed variants is subclassed with only the fault fixed (as clio-jarvis's
  `warpx` is) and listed in `install_repos` (`["../_spack"]`). A recipe that
  patches the application for relay's tooling builds something other than the
  application.
- `pip`, `conda` or `container` is only for software with no MPI and nothing
  compiled against the site, such as a Python-only tool: a pip or conda MPI
  does not span nodes on the site's fabric, and the contract refuses one.

## Checking it and adding it

`python -m <repo> validate <package>`, from the outer `<repo>/`, checks the
package on this machine and names the part at fault; `python -m <repo>
describe <package>` prints what relay reads. Because this machine can run a
newer Python than the site's JARVIS (`describe(site=...)` reports
`jarvis.python_version`), check every `.py` file and `requires-python` against
that version (`ast.parse(..., feature_version=...)`) before uploading;
`packages(op="add")` also compiles the repository on the site's JARVIS Python
before registering it. The program, self-test and unit
tests need the site's software, so they run on the site, in JARVIS's own
Python: `pyproject.toml` lists in `[project].dependencies` every module the
code imports beyond jarvis-cd and the standard library (the copied
`_contract` needs `pyyaml` and `jsonschema`), and relay installs them there
once the package is approved.

The outer `<repo>/` reaches the site with `files`, into the person's space,
and `packages(op="add", site=..., path=...)` registers it (`force: true`
replaces an earlier copy). The site checks the configuration again before any
job starts and returns typed issues naming what to change; an edited copy goes
up the same way.
