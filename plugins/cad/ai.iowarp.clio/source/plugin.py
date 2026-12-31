"""CAD: a skill that models parts with CadQuery, and a viewer for 3D files.

The page ``views/model.html`` is built from ``viewer/`` of this plugin, with React and the 3D
viewport of CLIO's view kit. It reads the open file itself, so it needs nothing of Python. A STEP
file is read by OpenCASCADE as WebAssembly, whose files are in ``views/occt/``, unmodified.
"""

from clio import Plugin, Viewer


class Cad(Plugin):
    """Parametric CAD with CadQuery: model a part (a wing section, a duct, a body, a bracket) as
    a script, run it on CLIO's own uv and Python with a CadQuery release that has wheels for that
    Python, and export STEP and a checked, watertight STL, for example as geometry for a
    simulation. A viewer opens 3D files (STEP, STL, 3MF, OBJ, PLY, glTF) for the person: the parts,
    measuring, sections and an exploded view."""

    title = "Parametric CAD"
    version = "0.2.0"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["cad", "cadquery", "step", "stl", "geometry", "3d"]
    viewers = [
        Viewer(
            "model",
            title="3D model",
            titles={"es": "Modelo 3D", "el": "Τρισδιάστατο μοντέλο", "ja": "3Dモデル"},
            icon="box",
            files=["*.step", "*.stp", "*.stl", "*.3mf", "*.obj", "*.ply", "*.glb", "*.gltf"],
            page="views/model.html",
            default=True,
        )
    ]
