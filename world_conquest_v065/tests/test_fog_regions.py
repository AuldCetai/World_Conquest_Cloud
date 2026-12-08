"""Independent full-mask references for bounded ocean fog rendering."""
import unittest
from PIL import ImageChops
from core.geometry_display import polygon_alpha,large_polygon_region
from core.fog_chunks import FogChunks
from core.zoom_bitmaps import SCALES
from test_province_refresh import FakeCanvas

class FogRegionTests(unittest.TestCase):
    def test_owner_profile_preserves_results_and_exceptions(self):
        import ast,time,logging
        from pathlib import Path
        tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_profile_call')
        env=dict(time=time,logging=logging,PERFORMANCE_STATS={})
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<profile>','exec'),env)
        wrapped=env['_profile_call']('ai_market_turn',lambda owner:owner+2)
        self.assertEqual(wrapped(7),9);self.assertEqual(wrapped(8),10)
        self.assertEqual(set(env['PERFORMANCE_STATS']),{'ai_market_turn:7','ai_market_turn:8'})
        def fail(owner):raise ValueError('injected')
        with self.assertRaisesRegex(ValueError,'injected'):env['_profile_call']('ai_market_turn',fail)(7)
        self.assertEqual(env['PERFORMANCE_STATS']['ai_market_turn:7']['calls'],2)

    def test_regions_match_full_raster_at_all_supported_zooms(self):
        rings=[[(0,0),(2400.3,83.7),(2100.8,1500.5),(2,1400)],[(2600,800),(2601,800),(2601,801)]]
        bounds=(0,0,2603,1503)
        for zoom in SCALES:
            reference=polygon_alpha(rings,bounds,zoom)
            for region in [(-1,-1,513,513),(500,0,1014,514),(3000,2000,3514,2514),(round(2603*zoom)-2,0,round(2603*zoom)+2,514)]:
                with self.subTest(zoom=zoom,region=region):
                    self.assertIsNone(ImageChops.difference(reference.crop(region),large_polygon_region(rings,bounds,zoom,region)).getbbox())

    def test_antialiased_regions_match_full_source_edges_and_interior(self):
        for width,height in [(303,203),(503,303),(1003,603)]:
            rings=[[(0,0),(width-.7,83.7),(width-.8,height-.5),(2,height-100)],[(150,150),(151,150),(151,151)]]
            bounds=(0,0,width,height)
            for zoom in SCALES:
                reference=polygon_alpha(rings,bounds,zoom)
                for region in [(-1,-1,513,513),(500,0,1014,514),(round(width*zoom)-200,0,round(width*zoom)+2,514)]:
                    with self.subTest(bounds=bounds,zoom=zoom,region=region):
                        self.assertIsNone(ImageChops.difference(reference.crop(region),large_polygon_region(rings,bounds,zoom,region)).getbbox())

    def test_ocean_pixels_and_sight_invalidation(self):
        geometry={'ocean':[[(0,0),(4000,0),(4000,3000),(0,3000)]]}
        layer=FogChunks(size=32);canvas=FakeCanvas()
        def refresh(known,visible):
            layer.refresh(canvas,geometry,known,visible,1.5,(0,0),view=(100,100,120,120),photo_factory=lambda im:im.copy())
        refresh(set(),set());self.assertGreater(layer.region_builds,0)
        self.assertLessEqual(layer.region_peak_pixels,34**2)
        self.assertFalse(layer.scaled_masks);self.assertFalse(layer.source_masks)
        self.assertEqual(next(iter(layer.entries.values()))[2].getpixel((16,16)),(8,15,24,255))
        uploads=layer.uploads;refresh(set(),set());self.assertEqual(layer.uploads,uploads)
        refresh({'ocean'},set())
        self.assertEqual(next(iter(layer.entries.values()))[2].getpixel((16,16)),(57,67,74,128))
        refresh({'ocean'},{'ocean'});self.assertFalse(layer.entries)
        refresh(set(),set());self.assertTrue(layer.entries)

    def test_geometry_reload_invalidates_ocean_pixels(self):
        layer=FogChunks(size=32);canvas=FakeCanvas()
        for geometry,expected in [({'a':[[(0,0),(4000,0),(4000,3000),(0,3000)]]},True),({'a':[[(2000,2000),(4000,2000),(4000,3000)]]},False)]:
            layer.refresh(canvas,geometry,set(),set(),2,(0,0),view=(10,10,20,20),photo_factory=lambda im:im.copy())
            self.assertEqual(bool(layer.entries),expected)
