---
id: ct-volumes.capabilities
section: capabilities
---
A reconstructed CT scan is a volume file in the workspace: a folder of slice
images, an NRRD file or an HDF5 dataset. `read-ct-volume` reads its size,
voxel size and memory need before anything loads it, and crops or downsamples
it. A segmentation is kept as one label volume that every later step reads;
`segment-ct-volume` says what it holds and which enabled segmenter to use.
`pore-statistics` measures void fraction and pores from it, and
`run-many-scans` applies an accepted segmentation to other scans.
