---
id: ct-volumes.capabilities
section: capabilities
---
A question about what is inside a CT scan (how much porosity, where the pores
or defects are, how large) is answered from a segmentation of the scan, not
from its grey values alone. `read-ct-volume` reads a scan's size, voxel size
and memory need before anything loads it. `segment-ct-volume` says what a
segmentation has to deliver and which enabled segmenter to use; its result is
one label volume, kept, that every later step reads. `pore-statistics`
measures the void fraction and the pores from it, and `run-many-scans` applies
an accepted segmentation to other scans.
