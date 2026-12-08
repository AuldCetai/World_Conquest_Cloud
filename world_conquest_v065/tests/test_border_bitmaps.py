"""Lossless border CPU pixels, eviction fallback and source isolation."""
import unittest
from unittest.mock import patch
from PIL import Image,ImageChops
from core.border_bitmaps import BorderBitmaps
from core.raster_chunks import BackgroundChunks
from core.geometry_display import GeometryBorderSource
from core.zoom_bitmaps import SCALES
from core.zoom_photos import ZoomPhotos

class BorderBitmapTests(unittest.TestCase):
    def source(self):
        g={'A':[[(1.3,2.7),(88.1,5.2),(91.6,67.3),(5,78)],[(60,60),(61,60),(61,61)]]}
        return GeometryBorderSource(g,{'A':(0,0,'Land')},(96,80))
    def test_cpu_revisit_skips_geometry_after_both_photo_caches_are_evicted(self):
        cache=BackgroundChunks(size=64,role='border',limit=1);source=self.source();photo=lambda im:im.copy()
        original=cache.prepare(source,3,(0,0,96,80),photo)
        cache.prepare(source,1.5,(0,0,96,80),photo)
        cache.cache.clear();cache.active={};cache.zoom_photos=ZoomPhotos(1,1)
        before=cache.sample_calls
        with patch.object(source,'sample_chunk',side_effect=AssertionError('geometry sampled again')):
            returned=cache.prepare(source,3,(0,0,96,80),photo)
        self.assertEqual(cache.sample_calls,before);self.assertGreater(cache.bitmaps.hits,0)
        self.assertEqual([(p,im.tobytes()) for p,im in returned],[(p,im.tobytes()) for p,im in original])
    def test_independent_exact_pixels_at_all_six_scales_and_partial_edge_chunks(self):
        source=self.source();cache=BackgroundChunks(size=64,role='border',limit=1);photo=lambda im:im.copy()
        for zoom in (*SCALES,3):
            cache.cache.clear();cache.active={};cache.zoom_photos=ZoomPhotos(1,1)
            actual=cache.prepare(source,zoom,(0,0,96,80),photo)
            fresh=BackgroundChunks(size=64,role='border');fresh.bitmaps.limit=0
            expected=fresh.prepare(source,zoom,(0,0,96,80),photo)
            self.assertEqual([(p,im.tobytes()) for p,im in actual],[(p,im.tobytes()) for p,im in expected])
    def test_source_changes_do_not_restore_old_pixels(self):
        cache=BackgroundChunks(size=32,role='border',limit=1);photo=lambda im:im.copy()
        red=Image.new('RGBA',(32,32),'red');blue=Image.new('RGBA',(32,32),'blue')
        cache.prepare(red,3,(0,0,32,32),photo);cache.prepare(red,1.5,(0,0,32,32),photo)
        actual=cache.prepare(blue,3,(0,0,32,32),photo)
        self.assertTrue(all(im.getpixel((0,0))==(0,0,255,255) for _,im in actual))
    def test_payload_and_entry_bounds_oversize_fallback_and_clear_counters(self):
        cache=BorderBitmaps(limit=8,count=1)
        cache.put('red',Image.new('RGBA',(8,8),'red'));cache.put('blue',Image.new('RGBA',(8,8),'blue'))
        self.assertLessEqual(cache.bytes,8);self.assertEqual(len(cache.entries),1)
        self.assertEqual(cache.get('blue').getpixel((0,0)),(0,0,255,255));hits=cache.hits
        cache.clear();self.assertEqual(cache.bytes,0);self.assertEqual(cache.hits,hits)
        image=Image.frombytes('RGBA',(16,16),bytes(range(256))*4);cache.put('noise',image)
        self.assertIsNone(cache.get('noise'));self.assertEqual(cache.bytes,0)
    def test_decoded_images_cannot_mutate_stored_pixels_and_empty_metadata_is_exact(self):
        cache=BorderBitmaps();source=Image.new('RGBA',(9,7));source.putpixel((4,3),(18,19,20,127));cache.put('mixed',source)
        first=cache.get('mixed');first.putpixel((4,3),(0,0,0,0))
        self.assertEqual(cache.get('mixed').tobytes(),source.tobytes())
        cache.put('empty',Image.new('RGBA',(13,17)));self.assertEqual(cache.entries['empty'][1],'solid')
        self.assertEqual(cache.get('empty').size,(13,17));self.assertIsNone(cache.get('empty').getbbox())
    def test_upload_split_changes_reuse_canonical_pixels_but_logical_size_does_not(self):
        source=self.source();cache=BackgroundChunks(size=64,role='border',limit=1);photo=lambda im:im.copy()
        cache.prepare(source,3,(0,0,96,80),photo);before=cache.sample_calls;cache.upload_size=32
        cache.prepare(source,3,(0,0,96,80),photo);self.assertEqual(cache.sample_calls,before)
        cache.prepare(source,3,(0,0,96,80),photo,logical_size=(192,160));self.assertGreater(cache.sample_calls,before)
