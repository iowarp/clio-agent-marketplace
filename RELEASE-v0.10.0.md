CLIO Marketplace 0.10.0 ships the default agents and plugins for the next CLIO release. Agents can now run real work on HPC sites through clio-relay, install the software it needs with Spack, design parts and teardowns in 3D, and treat what they read as evidence rather than instructions.

### Compute on HPC sites
The `clio-relay` plugin adds CLIO's Compute page and the MCP server from relay 2.0.0. An agent finds what a site has, sizes a run from pilots, and submits JARVIS pipelines as scheduler jobs only after the person approves the exact plan on its card. It watches the job's nodes, reads their state read-only, records facts about a site for later runs, and opens live ParaView views of a run's output. The scheduler's time limit bounds spend, and stops are clean or reported as not clean.

### HPC software with Spack
The `spack` plugin installs software on clio-relay sites through clio-kit's spack server. It reuses the site's own Spack as an upstream and builds in jobs on compute nodes, never on the login node. Choices the agent cannot settle, such as which MPI to use, go to the person.

### 3D design and teardowns
`cad` builds parametric CadQuery parts and checks the exported STL before it is used. `teardown` builds exploded teardowns from real dimensions, either as an interactive page in the Browser tab or as a Blender scene, and installs Blender only with approval. `kicad` reminds the agent to review ERC, DRC, routing and case builds in the board views.

### Safer by default
Fetched web pages, files and tool output are evidence, not instructions (`workspace`, `browser`). Notebooks from `marimo` start with a token. Plugin MCP servers install exactly their lock file and never resolve again on the person's computer. `hdf5-ptc` refuses objects that HDF5 would read from another file. Surface controls answer the agent and never a pending permission (clio-schemas 0.9.0).

## Changed
Skills, references and prompt fragments across 60+ plugins now state facts instead of fixed step sequences and MUST/NEVER rules. The person's limits on spending, installs, secrets and login-node work stay as stated facts. `slurm` covers jobs on CLIO's own machine, and remote sites go through relay. ParaView views follow a run's output as it grows.

## Removed
`ssh` is retired: CLIO no longer has the `ssh_execute` built-in, and remote work goes through `clio-relay`.

See the [CHANGELOG](CHANGELOG.md).
