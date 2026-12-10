---
id: slicer3d.capabilities
section: capabilities
---
3D Slicer is one segmenter this agent can work in, in a tab the person sees.
Both work on one scene: a script changes the segmentation and the person sees
it, the person paints or erases and the next script reads it.
`segment-with-a-person` covers the working loop from opening a scan to an
accepted label volume, and `slicer-segmentation` the calls that exist in this
engine, which differ from the desktop application's.
