"""Independent fog/TI state changes and adjacent-zoom photo reuse."""
import unittest
from unittest.mock import patch
from PIL import Image
from core.fog_chunks import FogChunks
from core.zoom_photos import ZoomPhotos
from test_province_refresh import FakeCanvas

class FogZoomPhotoTests(unittest.TestCase):
    def geometry(self):
        return {'A':[[(0,0),(57,3),(5,59)]], 'B':[[(58,2),(117,5),(115,60)]]}
    def refresh(self,layer,geometry,known,visible,zoom=3,pan=(0,0)):
        canvas=FakeCanvas();layer.reset()
        layer.refresh(canvas,geometry,known,visible,zoom,pan,photo_factory=lambda image:image.copy())
        return {key:row[2].tobytes() for key,row in layer.entries.items()}
    def test_adjacent_return_reuses_photos_without_bitmap_decode_or_upload(self):
        g=self.geometry();layer=FogChunks(size=64,limit=1);layer.zoom_photos=ZoomPhotos(8*1024*1024,128)
        self.refresh(layer,g,{'A','B'},set());self.refresh(layer,g,{'A','B'},set(),3.75)
        before=(layer.uploads,layer.bitmap_hits,layer.zoom_photos.hits)
        with patch('zlib.decompress',side_effect=AssertionError('mixed fog decoded again')):
            actual=self.refresh(layer,g,{'A','B'},set())
        self.assertGreater(layer.zoom_photos.hits,before[2]);self.assertEqual(layer.uploads,before[0])
        self.assertEqual(actual,self.refresh(FogChunks(size=64),g,{'A','B'},set()))
    def test_visibility_exploration_and_lost_sight_match_cold_reference(self):
        g=self.geometry();layer=FogChunks(size=64,limit=1)
        for known,visible,zoom in [(set(),set(),3),({'A'},set(),3.75),({'A','B'},{'A'},3),({'A','B'},set(),3.75),({'A','B'},{'A','B'},3),({'A','B'},set(),3)]:
            self.assertEqual(self.refresh(layer,g,known,visible,zoom),self.refresh(FogChunks(size=64),g,known,visible,zoom))
    def test_geometry_change_cannot_reuse_old_mask(self):
        layer=FogChunks(size=64,limit=1);g=self.geometry();self.refresh(layer,g,set(),set());self.refresh(layer,g,set(),set(),3.75)
        other={'A':[[(0,0),(20,0),(0,20)]]}
        self.assertEqual(self.refresh(layer,other,set(),set()),self.refresh(FogChunks(size=64),other,set(),set()))
    def test_tiny_budget_and_pan_keep_exact_pixels(self):
        layer=FogChunks(size=32,limit=1);layer.zoom_photos=ZoomPhotos(4096,2);g=self.geometry()
        for zoom in (3,3.75,3,4.5,1.5,3):
            actual=self.refresh(layer,g,{'A'},set(),zoom,(300,-100))
            self.assertEqual(actual,self.refresh(FogChunks(size=32),g,{'A'},set(),zoom,(300,-100)))
            self.assertLessEqual(layer.zoom_photos.bytes,4096);self.assertLessEqual(len(layer.zoom_photos.entries),2)
