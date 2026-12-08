"""Bounded measurement, exact mask identity and concurrent worker attribution."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from PIL import Image
from core import mask_requests
from core.mask_requests import MaskRequestAudit
from core.geometry_display import polygon_alpha,large_polygon_region
from core.zoom_bitmaps import SCALES

class MaskRequestTests(unittest.TestCase):
    def test_cross_role_exact_requests_and_snapshot_are_independent(self):
        audit=MaskRequestAudit();rings=[[(0,0),(20.3,1.7),(0,18.9)]]
        with patch.object(mask_requests,'ACTIVE',audit):
            first=polygon_alpha(rings,(0,0,23,21),3,requester='province')
            second=polygon_alpha([list(r) for r in rings],(0,0,23,21),3,requester='fog')
        self.assertEqual(first.tobytes(),second.tobytes())
        result=audit.snapshot();self.assertEqual(result['cross_role_unique'],1)
        self.assertEqual(result['duplicate_calls'],1)
        self.assertEqual(result['cross_role_mask_bytes'],first.width*first.height)
        result['roles']['fog']=99
        self.assertEqual(audit.snapshot()['roles']['fog'],1)

    def test_bounds_zoom_geometry_and_region_are_distinct(self):
        audit=MaskRequestAudit();rings=[[(0,0),(20,0),(0,20)]]
        for bounds,zoom,region in [((0,0,22,22),3,None),((0,0,23,22),3,None),((0,0,22,22),3.75,None),((0,0,22,22),3,(0,0,32,32)),((0,0,22,22),3,(1,0,33,32))]:
            token=audit.begin(rings,bounds,zoom,region,'fog');audit.finish(token,Image.new('L',(32,32)))
        other=[[(0,0),(19,0),(0,20)]]
        audit.finish(audit.begin(other,(0,0,22,22),3,None,'fog'),Image.new('L',(32,32)))
        self.assertEqual(audit.snapshot()['unique_requests'],6)
        self.assertEqual(audit.snapshot()['duplicate_calls'],0)

    def test_limits_pin_sources_and_do_not_retain_images(self):
        audit=MaskRequestAudit(source_limit=1,request_limit=1)
        rings=[[(0,0),(1,0),(0,1)]];image=Image.new('L',(10,10))
        audit.finish(audit.begin(rings,(0,0,2,2),3,None,'fog'),image)
        self.assertIs(audit.sources[id(rings)][0],rings)
        self.assertIsNone(audit.begin(rings,(0,0,2,2),4.5,None,'fog'))
        self.assertIsNone(audit.begin([[(0,0),(2,0),(0,2)]],(0,0,3,3),3,None,'fog'))
        self.assertEqual(audit.snapshot()['dropped'],2)
        self.assertTrue(all(not isinstance(v,Image.Image) for r in audit.requests.values() for v in r.values()))

    def test_worker_calls_are_counted_without_affecting_pixels(self):
        audit=MaskRequestAudit();rings=[[(0,0),(20,0),(0,20)]]
        with patch.object(mask_requests,'ACTIVE',audit),ThreadPoolExecutor(max_workers=1,thread_name_prefix='mask-test') as pool:
            actual=list(pool.map(lambda _:polygon_alpha(rings,(0,0,22,22),3,requester='province'),range(5)))
        self.assertEqual(audit.snapshot()['calls'],5)
        self.assertEqual(audit.snapshot()['duplicate_calls'],4)
        self.assertTrue(any(k.startswith('mask-test') for r in audit.requests.values() for k in r['threads']))
        self.assertTrue(all(im.tobytes()==actual[0].tobytes() for im in actual))

    def test_audit_does_not_change_full_or_regional_pixels_at_any_zoom(self):
        rings=[[(0,0),(303.3,7.7),(0,204.9)],[(800,700),(801,700),(801,701)]];bounds=(0,0,803,703)
        for zoom in SCALES:
            full=polygon_alpha(rings,bounds,zoom)
            audit=MaskRequestAudit()
            with patch.object(mask_requests,'ACTIVE',audit):
                self.assertEqual(full.tobytes(),polygon_alpha(rings,bounds,zoom,requester='province').tobytes())
                for region in [(-1,-1,65,65),(500,500,565,565),(10000,10000,10016,10016)]:
                    actual=large_polygon_region(rings,bounds,zoom,region,requester='fog')
                    self.assertEqual(actual.tobytes(),full.crop(region).tobytes())
            self.assertEqual(audit.snapshot()['calls'],4)
            self.assertEqual(audit.snapshot()['full_region_bases'],1)
