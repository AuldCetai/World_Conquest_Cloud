"""Upload-role costs, frame retention, independent border pixels and invalidation."""
import ast,unittest
from pathlib import Path
from PIL import Image,ImageChops
from core.image_uploads import STATS,upload_factory,snapshot,difference
from core.raster_chunks import BackgroundChunks
from core.zoom_bitmaps import SCALES

class UploadTests(unittest.TestCase):
    def test_role_counters_results_failure_and_snapshot_isolation(self):
        before=snapshot();image=Image.new('RGBA',(7,9))
        factory=upload_factory('test-role',lambda im:im)
        self.assertIs(factory(image),image)
        delta=difference(before,snapshot())['test-role']
        self.assertEqual((delta['calls'],delta['pixels'],delta['failures']),(1,63,0))
        copied=snapshot();copied['test-role']['modes']['RGBA']=-100
        self.assertGreater(STATS['test-role']['modes']['RGBA'],0)
        def fail(im):raise ValueError('injected')
        with self.assertRaisesRegex(ValueError,'injected'):upload_factory('test-role',fail)(image)
        self.assertEqual(difference(before,snapshot())['test-role']['failures'],1)

    def test_active_overlap_survives_lru_eviction_and_idle_warming(self):
        source=Image.new('RGB',(160,16),'red');cache=BackgroundChunks(size=16,limit=1)
        photo=lambda im:im.copy()
        first=cache.prepare(source,1,(0,0,64,16),photo);active=dict(cache.active)
        cache.prepare(source,1,(128,0,144,16),photo,retain_frame=False)
        self.assertEqual(cache.active,active)
        uploads=cache.uploads
        second=cache.prepare(source,1,(16,0,80,16),photo)
        self.assertEqual(cache.uploads-uploads,1)
        self.assertIs(first[1][1],second[0][1]);self.assertGreater(cache.active_hits,0)
        self.assertEqual(len(cache.cache),1);self.assertEqual(len(cache.active),4)

    def test_source_zoom_and_logical_size_invalidate_active_entries(self):
        cache=BackgroundChunks(size=16,limit=1);photo=lambda im:im.copy()
        a=Image.new('RGB',(32,32),'red');b=Image.new('RGB',(32,32),'blue')
        first=cache.prepare(a,1,(0,0,16,16),photo)[0][1]
        second=cache.prepare(b,1,(0,0,16,16),photo)[0][1]
        self.assertIsNot(first,second);self.assertEqual(second.getpixel((0,0)),(0,0,255))
        uploads=cache.uploads;cache.prepare(b,2,(0,0,8,8),photo)
        self.assertGreater(cache.uploads,uploads)
        uploads=cache.uploads;cache.prepare(b,2,(0,0,8,8),photo,logical_size=(64,64))
        self.assertGreater(cache.uploads,uploads)

    def test_border_crops_equal_independent_full_pixels_and_share_empty_photo(self):
        source=Image.new('RGBA',(64,32));source.putpixel((7,9),(200,100,30,127))
        source.putpixel((18,19),(70,80,90,255))
        cache=BackgroundChunks(size=16,limit=2,role='border');photos=[]
        def photo(im):photos.append(im.copy());return photos[-1]
        tiles=cache.prepare(source,1,(0,0,64,32),photo)
        for color in ('black','white'):
            expected=Image.new('RGBA',source.size,color);expected.alpha_composite(source)
            actual=Image.new('RGBA',source.size,color)
            for origin,image in tiles:actual.alpha_composite(image,origin)
            self.assertIsNone(ImageChops.difference(actual.convert('RGB'),expected.convert('RGB')).getbbox())
        self.assertEqual(len(photos),3) # two nonempty crops, one shared empty
        self.assertTrue(all(image.size==(1,1) for image in photos))
        old_uploads=cache.uploads;cache.prepare(source,1,(0,0,64,32),photo)
        self.assertEqual(cache.uploads,old_uploads)

    def test_failed_foreground_prepare_does_not_replace_active_frame(self):
        source=Image.new('RGB',(64,16));cache=BackgroundChunks(size=16,limit=1)
        cache.prepare(source,1,(0,0,16,16),lambda im:im.copy());active=dict(cache.active)
        def fail(im):raise RuntimeError('injected')
        with self.assertRaisesRegex(RuntimeError,'injected'):cache.prepare(source,1,(32,0,48,16),fail)
        self.assertEqual(cache.active,active)

    def test_split_border_uploads_match_canonical_geometry_at_all_zooms(self):
        from core.geometry_display import GeometryBorderSource
        geometry={'land':[[(1.3,2.7),(287.3,33.8),(160.6,197.2),(11.4,91.1)],[(130.3,90.2),(131.4,90.1),(131.2,91.4)]]}
        source=GeometryBorderSource(geometry,{'land':(0,0,'Plains')},(300,210))
        for zoom in SCALES:
            expected_tiles=BackgroundChunks(size=256).prepare(source,zoom,(0,0,300,210),lambda im:im.copy())
            images=[]
            def photo(im):images.append(im.copy());return images[-1]
            actual_tiles=BackgroundChunks(size=256,role='border',upload_size=128).prepare(source,zoom,(0,0,300,210),photo)
            self.assertTrue(all(im.width<=128 and im.height<=128 for im in images))
            for color in ('black','white'):
                size=(round(300*zoom),round(210*zoom))
                expected=Image.new('RGBA',size,color);actual=expected.copy()
                for origin,image in expected_tiles:expected.alpha_composite(image,origin)
                for origin,image in actual_tiles:actual.alpha_composite(image,origin)
                self.assertIsNone(ImageChops.difference(actual.convert('RGB'),expected.convert('RGB')).getbbox(),zoom)

    def test_changed_upload_size_invalidates_cached_border_tiles(self):
        source=Image.new('RGBA',(256,256),(20,40,60,127));cache=BackgroundChunks(size=256,role='border',upload_size=128)
        first=cache.prepare(source,1,(0,0,256,256),lambda im:im.copy())
        self.assertEqual(len(first),4)
        uploads=cache.uploads;cache.upload_size=64
        second=cache.prepare(source,1,(0,0,256,256),lambda im:im.copy())
        self.assertEqual(len(second),16);self.assertEqual(cache.uploads-uploads,16)

    def test_nation_systems_has_explicit_startup_definition(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        declarations=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='NATION_SYSTEMS' for t in n.targets)]
        self.assertEqual(len(declarations),1)
        namespace={};exec(compile(ast.Module(body=declarations,type_ignores=[]),'<startup sentinel>','exec'),namespace)
        self.assertIsNone(namespace['NATION_SYSTEMS'])

if __name__=='__main__':unittest.main()
