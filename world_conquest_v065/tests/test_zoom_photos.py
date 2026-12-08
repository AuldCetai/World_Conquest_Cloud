"""Photo identity, byte bounds and stale-ownership isolation across zooms."""
import unittest
from PIL import Image
from core.zoom_photos import ZoomPhotos
from core.province_raster_tiles import ProvinceTileCache

class ZoomPhotoTests(unittest.TestCase):
    def tile(self,color='#f00',side=2):
        return (0,0),Image.new('RGBA',(side,side),color),Image.new('RGBA',(1,1))
    def test_adjacent_return_reuses_same_objects_without_upload(self):
        cache=ProvinceTileCache();calls=[]
        def photo(image):calls.append(image.size);return image.copy()
        def get(zoom,revision=1,color='#f00'):
            return cache.local('map','A',revision,Image.new('L',(8,8),255),(0,0,8,8),zoom,color,None,photo)
        first=get(3);get(3.75);before=len(calls);again=get(3)
        self.assertIs(first[1],again[1]);self.assertEqual(len(calls),before)
        changed=get(3,2,'#00f');self.assertIsNot(first[1],changed[1]);self.assertEqual(changed[1].getpixel((5,5)),(0,0,255,255))
        before=len(calls);get(3.75,2,'#00f');self.assertGreater(len(calls),before)
        self.assertTrue(all(k[2]==2 for k in cache.zoom_photos.entries))
    def test_byte_count_bounds_oversize_context_and_ti_pruning(self):
        cache=ZoomPhotos(limit=80,count=2)
        for p in ('A','B','C'):
            key=cache.observe('map',p,1,3);cache.put(key,self.tile())
            self.assertLessEqual(cache.bytes,80);self.assertLessEqual(len(cache.entries),2)
        key=cache.observe('map','big',1,3);cache.put(key,self.tile(side=50));self.assertNotIn(key,cache.entries)
        cache.prune({'A'});self.assertTrue(all(k[0]=='A' for k in cache.entries))
        cache.observe('new','A',1,3);self.assertFalse(cache.entries);self.assertEqual(cache.bytes,0)
    def test_partial_working_set_survives_scan_larger_than_cache(self):
        cache=ZoomPhotos(limit=200,count=4)
        def render(zoom):
            hits=0
            for p in range(12):
                key=cache.observe('map',p,1,zoom)
                if cache.get(key) is not None:hits+=1
                else:cache.put(key,self.tile())
            return hits
        render(3);render(3.75)
        self.assertGreater(render(3),0)
        self.assertLessEqual(cache.bytes,200);self.assertLessEqual(len(cache.entries),4)
    def test_nonadjacent_zoom_releases_distant_photos(self):
        cache=ZoomPhotos();key=cache.observe('map','A',1,1.5);cache.put(key,self.tile())
        cache.observe('map','A',1,4.5);self.assertFalse(cache.entries)

    def test_shared_empty_water_photos_do_not_displace_real_tiles(self):
        cache=ProvinceTileCache();photo=lambda image:image.copy();mask=Image.new('L',(8,8),255)
        cache.local('map','land',1,mask,(0,0,8,8),3,'#f00',None,photo)
        for i in range(400):cache.local('map',f'water{i}',1,mask,(0,0,8,8),3,None,None,photo)
        self.assertEqual(len(cache.zoom_photos.entries),1)
        self.assertEqual(next(iter(cache.zoom_photos.entries))[0],'land')

    def test_latest_camera_request_prioritizes_cpu_queue_without_losing_jobs(self):
        from core.zoom_bitmaps import ZoomBitmaps
        cache=ZoomBitmaps();spec=dict(mask=Image.new('L',(2,2),255),bounds=(0,0,2,2),colors=('#f00',None),rings=None,relief=None)
        cache.register('map','A',1,spec);original=set(cache.pending)
        cache.prioritize(4.5);self.assertEqual(next(iter(cache.pending))[2],4.5)
        cache.prioritize(1.5);self.assertEqual(next(iter(cache.pending))[2],1.5)
        self.assertEqual(set(cache.pending),original)
        cache.register('map','A',2,spec);cache.prioritize(3)
        self.assertTrue(all(k[3]==2 for k in cache.pending));self.assertEqual(next(iter(cache.pending))[2],3)
