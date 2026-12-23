CLIO Marketplace 0.12.0 adds plugins for CT scans, meshing and desktop applications, a paper reconstruction plugin, and Compute on relay 2.0.9.

### From a CT scan to a mesh
`ct-volumes` reads reconstructed CT volumes (image stacks, NRRD, HDF5), finds pores and keeps an accepted segmentation as a recipe for other scans. `slicer3d` follows the 3D Slicer connector, `ftetwild` meshes a segmented part, and `calculix` and `ct-prepass` give quick local checks. The `as-built` pack selects the scan, Slicer and meshing plugins together.

### Reconstruct a paper
`paper-twin` rebuilds a paper from its described method as a marimo app with validation, assumptions and findings views backed by the science log, and audits its mathematics, data and references.

### Operate desktop applications
`desktop-control` lets CLIO work with applications on this computer with no connector or server. `cua` follows the Cua Driver connector.

### Compute on relay 2.0.9
The `clio-relay` plugin is pinned to relay 2.0.9 (`clio-relay` 1.6.304). Work on a site runs as a JARVIS package, and the Compute view fits CLIO's catalog.

## Changed
`visuals` gains the finite-element mesh view, and `abaqus`, `fea-methods`, `marimo`, `browser` and `science-log` are updated. Science log reports hold a turn that would end with a study in an undecided state.

See the [CHANGELOG](CHANGELOG.md).
