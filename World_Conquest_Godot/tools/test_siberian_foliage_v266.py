"""Focused assertions against actual original/current GPU shader captures."""
import json
from pathlib import Path
import unittest
import numpy as np
from PIL import Image

EVIDENCE=Path(__file__).resolve().parents[1]/'reports/visuals_v266/terrain'
class Foliage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=json.loads((EVIDENCE/'before_frames.json').read_bytes())['samples']
        cls.after=json.loads((EVIDENCE/'after_frames.json').read_bytes())['samples']
    def pixels(self,phase,case):
        with Image.open(EVIDENCE/f'{phase}_{case}.png') as im:return np.asarray(im.convert('RGB'),dtype=float)/255
    def test_southern_and_steppe_controls_are_pixel_identical(self):
        for case in ['south_control_january','steppe_january','steppe_july']:
            np.testing.assert_array_equal(self.pixels('before',case),self.pixels('after',case))
    def test_boreal_foliage_changes_without_recolouring_or_losing_seasons(self):
        for place in ['lena','vitim','baikal']:
            for season in ['january','july']:
                case=place+'_'+season;a=self.pixels('before',case);b=self.pixels('after',case)
                self.assertGreater(np.count_nonzero(a!=b),100)
                self.assertLess(float(np.max(np.abs(a.mean((0,1))-b.mean((0,1))))),.04)
            self.assertGreater(float(np.abs(self.pixels('after',place+'_january')-self.pixels('after',place+'_july')).mean()),.001)
    def test_texture_memory_and_draw_counts_unchanged(self):
        self.assertEqual(set(self.before),set(self.after));self.assertEqual(len(self.after),9)
        for case in self.before:
            for key in ['texture_bytes','draw_calls']:self.assertEqual(self.before[case][key],self.after[case][key])
if __name__=='__main__':unittest.main()
