"""Focused actual GPU evidence for full, continuous Siberian surface variation."""
import json
from pathlib import Path
import unittest
import numpy as np
from PIL import Image
E=Path(__file__).resolve().parents[1]/"reports/continuous_variation_v271"
class ContinuousVariation(unittest.TestCase):
    def pixels(self,name):
        with Image.open(E/(name+".png")) as im:return np.asarray(im.convert("RGB"),dtype=np.int16)
    def test_surface_changes_across_entire_sample(self):
        for place in ["lena","vitim","baikal"]:
            for month in ["january","july"]:
                case=place+"_"+month
                a,b=self.pixels("before_"+case),self.pixels("after_"+case)
                delta=np.max(np.abs(a-b),axis=2)
                self.assertGreater(float((delta>0).mean()),.65,case)
                self.assertGreater(float((delta>=12).mean()),.10,case)
                self.assertLess(float(np.abs(a.mean((0,1))-b.mean((0,1))).max()),20.,case)
    def test_non_northern_region_unchanged(self):
        np.testing.assert_array_equal(self.pixels("before_south_control_january"),self.pixels("after_south_control_january"))
    def test_stable_between_frames(self):
        np.testing.assert_array_equal(self.pixels("after_lena_july"),self.pixels("after_lena_july_repeat"))
    def test_neighbour_meshes_and_panning_share_world_field(self):
        a=self.pixels("after_lena_july")
        shift=json.loads((E/"continuity.json").read_bytes())["pan_pixels"]
        self.assertGreater(shift,0)
        for b in [self.pixels("neighbour_meshes"),self.pixels("panned_lena_july")[:,:-shift]]:
            ref=a if b.shape==a.shape else a[:,shift:]
            d=np.abs(ref-b)
            # Different triangle interpolation changes at most a handful of
            # 8-bit mip edge samples, not a continuous boundary/seam.
            self.assertLessEqual(int(d.max()),3)
            self.assertLessEqual(int((d.max(axis=2)>2).sum()),10)
            self.assertLess(float(d.mean()),.02)
    def test_roads_and_reserved_areas_keep_original_surface(self):
        np.testing.assert_array_equal(self.pixels("reserved_before"),self.pixels("reserved_after"))
        mask=self.pixels("protected_mask")[:,:,0]>128
        self.assertGreater(int(mask.sum()),100)
        a,b=self.pixels("before_lena_july"),self.pixels("after_lena_july")
        np.testing.assert_array_equal(a[mask],b[mask])
    def test_texture_and_draw_inventory_unchanged(self):
        a=json.loads((E/"before_frames.json").read_bytes())["samples"]
        b=json.loads((E/"after_frames.json").read_bytes())["samples"]
        self.assertEqual(set(a),set(b))
        for case in a:
            for key in ["texture_bytes","draw_calls"]:self.assertEqual(a[case][key],b[case][key],(case,key))
if __name__=="__main__":unittest.main()
