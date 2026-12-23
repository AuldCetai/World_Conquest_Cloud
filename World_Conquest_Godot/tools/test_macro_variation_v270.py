"""Focused checks of actual GPU relief captures; no simulation fixtures."""
import json
from pathlib import Path
import unittest
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "reports/macro_variation_v270"
class MacroVariation(unittest.TestCase):
    def pixels(self, name):
        with Image.open(E / (name + ".png")) as image:
            return np.asarray(image.convert("RGB"), dtype=np.int16)
    def test_patch_coverage_is_small(self):
        coverage = []
        for place in ["lena", "vitim", "baikal"]:
            for month in ["january", "july"]:
                case = place + "_" + month
                a, b = self.pixels("before_" + case), self.pixels("after_" + case)
                fraction = np.any(a != b, axis=2).mean()
                coverage.append(float(fraction))
                self.assertLess(fraction, .20, case)
                self.assertLess(float(np.abs(a.mean((0,1))-b.mean((0,1))).max()), 2., case)
        self.assertGreater(max(coverage), .025)
    def test_changes_are_visible_not_just_pixel_differences(self):
        # Broad-patch luminance/colour changes must exceed small sampling noise.
        for case in ["lena_july", "vitim_july", "baikal_july"]:
            a,b=self.pixels("before_"+case),self.pixels("after_"+case)
            delta=np.max(np.abs(a-b),axis=2)
            self.assertGreater(float((delta>=12).mean()), .01, case)
            self.assertGreater(float(delta.max()), 25., case)
    def test_controls_unchanged(self):
        for case in ["south_control_january", "steppe_january", "steppe_july"]:
            np.testing.assert_array_equal(self.pixels("before_"+case), self.pixels("after_"+case))
    def test_stable_between_frames(self):
        np.testing.assert_array_equal(self.pixels("after_lena_july"), self.pixels("after_lena_july_repeat"))
    def test_resources_unchanged(self):
        a=json.loads((E/"before_frames.json").read_bytes())["samples"]
        b=json.loads((E/"after_frames.json").read_bytes())["samples"]
        self.assertEqual(set(a),set(b))
        for case in a:
            for key in ["texture_bytes", "draw_calls"]:
                self.assertEqual(a[case][key], b[case][key], (case,key))
if __name__ == "__main__": unittest.main()
