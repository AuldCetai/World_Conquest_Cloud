"""Lossless bounded fog revisions and cancellation without Tk side effects."""
import unittest
from unittest.mock import patch
from PIL import ImageChops
from core.fog_chunks import FogChunks
from core.zoom_bitmaps import SCALES
from core.fog_preparation import FogPreparation
from test_camera_frame import Canvas
from test_camera_frame import Scheduler

class FogBitmapTests(unittest.TestCase):
    def setUp(self):
        self.fog=FogChunks(size=32,limit=1);self.canvas=Canvas()
        self.geometry={'p':[[(0,0),(53,0),(40,25),(0,47)]]}
    def refresh(self,zoom=1.5,known=(),visible=()):
        self.fog.refresh(self.canvas,self.geometry,set(known),set(visible),zoom,(0,0),photo_factory=lambda im:im.copy())
    def test_zoom_revisit_uses_lossless_completed_pixels(self):
        self.refresh();expected={k:v[2].copy() for k,v in self.fog.entries.items()}
        self.refresh(3)
        self.fog.cache.clear();self.fog.reset()
        builds=self.fog.bitmap_builds
        with patch('core.geometry_display.polygon_alpha',side_effect=AssertionError('rebuilt cached zoom')):
            self.refresh()
        self.assertEqual(self.fog.bitmap_builds,builds)
        self.assertGreater(self.fog.bitmap_hits,0)
        for key,im in expected.items():
            self.assertIsNone(ImageChops.difference(im.convert('RGB'),self.fog.entries[key][2].convert('RGB')).getbbox())
            self.assertIsNone(ImageChops.difference(im.getchannel('A'),self.fog.entries[key][2].getchannel('A')).getbbox())
    def test_all_supported_zooms_roundtrip_exact_rgba(self):
        for zoom in SCALES:
            self.refresh(zoom,{'p'})
            expected={k:v[2].tobytes() for k,v in self.fog.entries.items()}
            self.fog.cache.clear();self.fog.retained_photos={};self.fog.reset()
            self.refresh(zoom,{'p'})
            self.assertEqual(expected,{k:v[2].tobytes() for k,v in self.fog.entries.items()})
    def test_visibility_revisions_never_restore_stale_fog(self):
        self.refresh();unknown=self.fog.entries[(0,0)][2].tobytes()
        self.refresh(known={'p'});self.assertNotEqual(unknown,self.fog.entries[(0,0)][2].tobytes())
        self.refresh(known={'p'},visible={'p'});self.assertFalse(self.fog.entries)
        self.refresh();self.assertEqual(unknown,self.fog.entries[(0,0)][2].tobytes())
    def test_geometry_replacement_discards_cached_revisions(self):
        self.refresh();old=set(self.fog.bitmaps)
        self.geometry={'p':[[(300,300),(340,300),(300,340)]]};self.refresh()
        self.assertFalse(old.intersection(self.fog.bitmaps))
        self.assertEqual(self.fog.bitmap_bytes,sum(v[2] for v in self.fog.bitmaps.values()))
    def test_byte_budget_eviction_preserves_live_coverage(self):
        self.fog.bitmap_limit=20;self.refresh()
        self.assertLessEqual(self.fog.bitmap_bytes,20)
        self.assertGreater(self.fog.bitmap_evictions,0)
        self.assertTrue(self.fog.entries)
    def test_solid_tiles_use_compact_metadata(self):
        self.geometry={'p':[[(0,0),(128,0),(128,128),(0,128)]]};self.refresh()
        solid=[v for v in self.fog.bitmaps.values() if v[0]=='solid']
        self.assertTrue(solid);self.assertTrue(all(v[2]==4 for v in solid))
    def test_warm_up_has_no_canvas_or_upload_side_effects(self):
        self.refresh();frame=self.fog.frame;ids=self.canvas.find_all();uploads=self.fog.uploads
        self.assertTrue(self.fog.warm_bitmap(set(),set(),2,(0,0)))
        self.assertEqual(self.fog.frame,frame);self.assertEqual(self.canvas.find_all(),ids)
        self.assertEqual(self.fog.uploads,uploads)
        builds=self.fog.bitmap_builds
        self.assertFalse(self.fog.warm_bitmap(set(),set(),2,(0,0)))
        self.assertEqual(builds,self.fog.bitmap_builds)
    def test_excessive_warm_work_is_skipped(self):
        self.fog.geometry={str(i):[[(0,0),(1000,0),(0,1000)]] for i in range(33)}
        self.fog.bounds={p:(0,0,1002,1002) for p in self.fog.geometry}
        self.assertFalse(self.fog.warm_bitmap(set(),set(),4.5,(0,0)))
        self.assertFalse(self.fog.bitmaps)

class WarmupTests(unittest.TestCase):
    def setUp(self):
        self.root=Scheduler();self.prep=FogPreparation(self.root)
        class Fog:
            geometry=object();size=32
            def __init__(self):self.calls=[]
            def warm_bitmap(self,*args):self.calls.append(args);return True
        self.fog=Fog()
    def schedule(self,valid=lambda:True,zoom=2):
        self.prep.schedule(self.fog,{'p'},set(),zoom,(1.5,1.75,2,2.25,2.5),(0,0,100,100),valid)
    def test_four_jobs_one_per_callback_and_no_mutable_sight_snapshot(self):
        self.schedule();self.root.run_one();self.assertEqual(len(self.fog.calls),1)
        self.assertIsInstance(self.fog.calls[0][0],frozenset)
        while self.root.callbacks:self.root.run_one()
        self.assertEqual(len(self.fog.calls),4)
    def test_cancelled_callback_and_new_request(self):
        self.schedule();stale=next(iter(self.root.callbacks.values()))
        self.prep.cancel();stale();self.assertFalse(self.fog.calls)
        self.schedule();self.root.run_one();self.assertEqual(len(self.fog.calls),1)
    def test_visibility_or_geometry_change_skips_stale_job(self):
        valid=[True];self.schedule(lambda:valid[0]);valid[0]=False
        self.root.run_one();self.assertFalse(self.fog.calls)
        self.schedule();self.fog.geometry=object();self.root.run_one();self.assertFalse(self.fog.calls)
    def test_zoom_direction_prioritizes_adjacent_requested_direction(self):
        self.schedule();self.root.run_one();self.assertEqual(self.fog.calls[-1][2],2.25)
        self.schedule(zoom=1.75);self.root.run_one();self.assertEqual(self.fog.calls[-1][2],1.5)
