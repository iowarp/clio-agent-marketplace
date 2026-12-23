---
id: abaqus.views
section: capabilities
when: {"tools": ["create_a2ui_surface"], "session": "root"}
---
Abaqus geometry and results are shown, not described: `abaqus-visualization`
reads results from an ODB for the 3D view, and `fe-mesh-view` exports meshes
and renders report figures. For a Tosca
topology run, `visualize-topology-optimization` builds the before-and-after
and design-history views of the `a2ui-catalog-abaqus-topology` catalog. Every
mesh and number in a view comes from solver output observed in this session.
