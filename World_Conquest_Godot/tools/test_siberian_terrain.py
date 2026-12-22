"""Focused assertions on actual GPU captures; run after probe_siberian_terrain.gd.

python tools/test_siberian_terrain.py --evidence <probe output directory>
No renderer/simulation fallback and no synthetic substitute for missing captures.
"""
import argparse
import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

EVIDENCE = Path(__file__).resolve().parents[1] / "reports/siberian_terrain_v264"


class SiberianTerrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = json.loads((EVIDENCE / "before_frames.json").read_text())
        cls.after = json.loads((EVIDENCE / "after_frames.json").read_text())

    def pixels(self, phase, case):
        with Image.open(EVIDENCE / f"{phase}_{case}.png") as image:
            self.assertEqual(image.size, (1280, 720))
            return np.asarray(image.convert("RGB"), dtype=np.float64) / 255

    def test_southern_control_is_pixel_identical(self):
        np.testing.assert_array_equal(self.pixels("before", "south_control_january"),
                                      self.pixels("after", "south_control_january"))

    def test_canopy_varies_without_replacing_the_original_palette(self):
        for case in self.after["samples"]:
            if case.startswith("south_control"):
                continue
            with self.subTest(case=case):
                before, after = self.pixels("before", case), self.pixels("after", case)
                self.assertGreater(np.count_nonzero(before != after), 100)
                self.assertLess(float(np.max(np.abs(before.mean(axis=(0, 1)) -
                                                    after.mean(axis=(0, 1))))), .04)

    def test_nonflat_canopy_and_seasonality_retained(self):
        for case in self.after["samples"]:
            with self.subTest(case=case):
                pixels = self.pixels("after", case)
                self.assertGreater(float(np.percentile(pixels, 95) -
                                         np.percentile(pixels, 5)), .10)
        for region in ("lena", "vitim", "baikal", "steppe"):
            winter = self.pixels("after", region + "_january")
            summer = self.pixels("after", region + "_july")
            self.assertGreater(float(np.abs(winter-summer).mean()), .001)

    def test_existing_texture_memory_and_draw_budgets_are_retained(self):
        self.assertEqual(set(self.before["samples"]), set(self.after["samples"]))
        self.assertEqual(len(self.after["samples"]), 9)
        for case, value in self.after["samples"].items():
            with self.subTest(case=case):
                for metric in ("texture_bytes", "draw_calls"):
                    self.assertEqual(value[metric], self.before["samples"][case][metric])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    args, remaining = parser.parse_known_args()
    EVIDENCE = args.evidence
    unittest.main(argv=[__file__, *remaining])
