"""Contract tests for the slicer3d plugin: it follows its connector and names live tools."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SKILLS = {
    name: (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    for name in ("slicer-segmentation", "segment-with-a-person")
}

#: The tools of clio-kit's slicer3d server that the model sees (unprefixed MCP names).
TOOLS = {"open_view", "run_slicer_script", "export_label_volume", "save_scene", "capture"}
#: The view's own tool, and names from other servers or the desktop application.
NOT_FOR_THE_MODEL = {
    "view_status",
    "run_scene_script",
    "export_artifact",
    "load_volume",
    "set_connector_value",
}
#: The names a script is given.
SCRIPT_NAMES = {"app", "editor", "scene", "np", "open_volume"}

MEMORY = (
    "Segmenting a volume peaks at about 3.5 times its size in memory. Before opening a "
    "large scan, compare that figure with the machine's free memory and tell the person "
    "both numbers. If it does not fit, recommend running Slicer on a remote node through "
    "the `slicer3d` package, and offer a cropped or downsampled copy as the local alternative."
)


class Slicer3dPluginTests(unittest.TestCase):
    def test_it_follows_the_connector_and_requires_ct_volumes(self) -> None:
        data = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        ext = data["extensions"]["ai.iowarp.clio"]
        self.assertEqual(ext["follows"], "slicer3d")
        self.assertEqual(ext["connections"], {"slicer3d": "slicer3d"})
        self.assertEqual(ext["requires"], ["ct-volumes"])
        self.assertFalse((PLUGIN / "mcp.json").exists())

    def test_where_the_engine_runs_is_decided_before_anything_opens(self) -> None:
        """A scan on a site is opened there. The agent meets that before the tools."""
        skill = SKILLS["slicer-segmentation"]
        where = skill.index("## Where the engine runs")
        self.assertLess(where, skill.index("## The tools"))
        section = skill[where : skill.index("## The tools")]
        self.assertIn("The scan is not copied here", section)
        # The record is a secret: it goes to the scratch folder, never the workspace.
        self.assertIn("scratch folder", section)
        self.assertIn("Never the\n   workspace", section)
        self.assertNotIn("path in the workspace", skill)
        # Where the engine runs is not put to the person as a question.
        self.assertIn("without\nasking", section)

    def test_the_skills_name_only_live_tools(self) -> None:
        everything = "\n".join(SKILLS.values())
        named = set(re.findall(r"`([a-z_]+)`", everything))
        self.assertLessEqual(TOOLS, named)
        self.assertFalse(named & NOT_FOR_THE_MODEL)
        # Anything written like a tool call is a tool, a script name or a Python call.
        tool_like = {name for name in named if "_" in name} - TOOLS - SCRIPT_NAMES
        python_names = {
            "script_error",
            "engine_gone",
            "confirm_memory",
            "slice_images_not_read",
            "renderer_dir",
            "install_python",
            "state_dir",
            "local_path",
            "engine_address",
            "endpoint_not_answering",
            "as_numpy_array",
            "get_segment_labelmap",
            "add_empty_segment",
            "set_active_effect_type",
            "apply_closing",
            "apply_opening",
            "apply_median_smoothing",
            "apply_gaussian_smoothing",
        }
        self.assertLessEqual(tool_like, python_names)
        for name, text in SKILLS.items():
            with self.subTest(skill=name):
                self.assertIn("run_slicer_script", text)

    def test_the_memory_guidance_is_the_agreed_text(self) -> None:
        self.assertIn(MEMORY, SKILLS["slicer-segmentation"])

    def test_the_engine_facts_are_stated(self) -> None:
        text = SKILLS["slicer-segmentation"]
        self.assertLessEqual(SCRIPT_NAMES, set(re.findall(r"`([a-z_]+)`", text)))
        self.assertIn("`slicer.util` is present", text)
        self.assertIn("`slicer.app` and `slicer.mrmlScene` are not", text)
        self.assertIn("k, j, i order", text)
        for absent in ("grow from seeds", "fill between slices", "hollow", "level tracing"):
            self.assertIn(absent, text)
        self.assertIn("get_segment_labelmap(segment_id, as_numpy_array=True)", text)

    def test_the_working_loop_ends_in_a_label_volume_and_a_recipe(self) -> None:
        text = SKILLS["segment-with-a-person"]
        for needed in ("histogram", "one undo step", "one step\n   either side", "recipe"):
            self.assertIn(needed, text)
        self.assertLess(text.index("open_view"), text.index("export_label_volume"))


if __name__ == "__main__":
    unittest.main()
