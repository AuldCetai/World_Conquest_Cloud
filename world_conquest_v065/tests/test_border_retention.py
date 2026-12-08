"""Stable border identity, revision isolation and exact retained chunk pixels."""
import unittest
from unittest.mock import patch
from PIL import Image,ImageChops
from core.raster_chunks import BackgroundChunks
from core.border_retention import explored_source
from core.geometry_display import GeometryBorderSource
from core.zoom_photos import ZoomPhotos
from core.zoom_bitmaps import SCALES

class BorderRetentionTests(unittest.TestCase):
    def fixture(self):
        geometry={'A':[[(1.3,2.7),(110,5.3),(95,95),(5,91)],[(111,97),(112,97),(112,98)]], 'B':[[(130,20),(220,30),(200,100)]], 'sea':[[(0,0),(240,0),(240,120),(0,120)]]}
        territories={p:(0,0,'Sea Zone' if p=='sea' else 'Land') for p in geometry}
        base=GeometryBorderSource(geometry,territories,(240,120))
        return {'precise_borders':base},territories
    def test_filtered_source_stable_and_invalidates_exploration_toggle_geometry(self):
        package,territories=self.fixture();a=explored_source(package,{'A'},True,territories,(240,120))
        self.assertIs(a,explored_source(package,{'A'},True,territories,(240,120)))
        b=explored_source(package,{'A','B'},True,territories,(240,120));self.assertIsNot(a,b)
        off=explored_source(package,{'A','B'},False,territories,(240,120));self.assertFalse(off.geometry)
        self.assertIsNot(off,explored_source(package,{'A','B'},True,territories,(240,120)))
        other,_=self.fixture();package['precise_borders']=other['precise_borders']
        self.assertIsNot(b,explored_source(package,{'A','B'},True,territories,(240,120)))
    def test_adjacent_return_skips_render_split_and_upload(self):
        source=Image.new('RGBA',(32,32),(40,70,90,128));cache=BackgroundChunks(size=32,limit=1,role='border',upload_size=16)
        photo=lambda image:image.copy()
        first=cache.prepare(source,3,(0,0,32,32),photo);cache.prepare(source,3.75,(0,0,32,32),photo)
        before=(cache.sample_calls,cache.uploads,cache.split_ms)
        again=cache.prepare(source,3,(0,0,32,32),photo)
        self.assertEqual((cache.sample_calls,cache.uploads,cache.split_ms),before)
        self.assertEqual([id(p) for _,p in first],[id(p) for _,p in again]);self.assertGreater(cache.zoom_photos.hits,0)
    def test_retention_matches_uncached_canonical_pixels_at_six_zooms(self):
        package,territories=self.fixture();source=explored_source(package,{'A','B'},True,territories,(240,120))
        cache=BackgroundChunks(size=256,limit=1,role='border')
        for zoom in (*SCALES,3,3.75,3):
            actual=cache.prepare(source,zoom,(0,0,240,120),lambda image:image.copy())
            fresh=BackgroundChunks(size=256,limit=1,role='border').prepare(source,zoom,(0,0,240,120),lambda image:image.copy())
            for color in ('black','white'):
                a=Image.new('RGBA',(round(240*zoom),round(120*zoom)),color);b=a.copy()
                for origin,image in actual:a.alpha_composite(image,origin)
                for origin,image in fresh:b.alpha_composite(image,origin)
                self.assertIsNone(ImageChops.difference(a.convert('RGB'),b.convert('RGB')).getbbox())
    def test_source_upload_size_and_logical_size_cannot_restore_old_images(self):
        cache=BackgroundChunks(size=32,limit=1,role='border',upload_size=16);red=Image.new('RGBA',(32,32),'red');blue=Image.new('RGBA',(32,32),'blue');photo=lambda image:image.copy()
        cache.prepare(red,3,(0,0,32,32),photo);cache.prepare(red,3.75,(0,0,32,32),photo)
        actual=cache.prepare(blue,3,(0,0,32,32),photo)
        self.assertTrue(all(image.getpixel((0,0))==(0,0,255,255) for _,image in actual))
        uploads=cache.uploads;cache.upload_size=8;cache.prepare(blue,3,(0,0,32,32),photo);self.assertGreater(cache.uploads,uploads)
        uploads=cache.uploads;cache.prepare(blue,3,(0,0,32,32),photo,logical_size=(64,64));self.assertGreater(cache.uploads,uploads)
    def test_tiny_budget_and_failed_source_keep_foreground_valid(self):
        cache=BackgroundChunks(size=32,limit=1,role='border');cache.zoom_photos=ZoomPhotos(1,1)
        red=Image.new('RGBA',(32,32),'red');blue=Image.new('RGBA',(32,32),'blue');photo=lambda image:image.copy()
        cache.prepare(red,3,(0,0,32,32),photo);self.assertEqual(cache.zoom_photos.bytes,0)
        active=dict(cache.active)
        with self.assertRaisesRegex(RuntimeError,'injected'):
            cache.prepare(blue,3,(0,0,32,32),lambda image:(_ for _ in ()).throw(RuntimeError('injected')))
        self.assertEqual(cache.active,active);self.assertIs(cache.border_source,red)
    def test_exploration_changes_drop_ti_edges(self):
        package,territories=self.fixture();cache=BackgroundChunks(size=256,role='border')
        for known in ({'A'},{'A','B'},{'A'}):
            source=explored_source(package,known,True,territories,(240,120))
            actual=cache.prepare(source,3,(0,0,240,120),lambda image:image.copy())
            cold=BackgroundChunks(size=256,role='border').prepare(source,3,(0,0,240,120),lambda image:image.copy())
            self.assertEqual([(p,im.tobytes()) for p,im in actual],[(p,im.tobytes()) for p,im in cold])

    def test_actual_main_border_path_reuses_source_and_invalidates_exploration(self):
        import ast,logging,time
        from pathlib import Path
        from core.province_raster_tiles import ProvinceTileCache,prepare_tiles
        root=Path(__file__).resolve().parents[1];tree=ast.parse((root/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('_get_rasterized_province_layer',)]
        known={'A'};geometry={'A':[[(0,0),(6,0),(6,6),(0,6)]], 'B':[[(10,0),(16,0),(16,6),(10,6)]]}
        env=dict(Path=Path,MAP_FILE=root/'tests/nonexistent/map.txt',WIDTH=20,HEIGHT=10,COLORS=['#000000','#ff0000'],PLAYER_NAMES=['Neutral','A'],TERRITORIES={p:(0,0,'Europe') for p in geometry},MAP_ZOOM=3.,time=time,logging=logging,_MAP_RENDER_STATS={"raster_cache_hits":0},CAMERA_FRAME=object(),PROVINCE_TILE_CACHE=ProvinceTileCache(),prepare_tiles=prepare_tiles,province_explored=lambda p:p in known,map_observed_owner=lambda p,default=None:1,map_observed_controller=lambda p,default=None:1,_atlas_revision=lambda:(),_province_relief=lambda:None,_boost_hex_saturation=lambda c,f:c,territory_map_color=lambda p,m:'#f00',_polygon_owner_fill=lambda p,n:'#f00',_province_raster_colors=lambda p,m:('#f00',None))
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<main border path>','exec'),env)
        flat={p:[tuple(v for point in rings[0] for v in point)] for p,rings in geometry.items()}
        def draw(zoom):
            env['MAP_ZOOM']=zoom
            result=env['_get_rasterized_province_layer']('Political',geometry,flat,[],(0,0,20,10),1,True)
            self.assertIsNotNone(result)
            return next(iter(env['RASTER_MAP_PACKAGE_CACHE'].values()))['explored_border_source'][1]
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            first=draw(3);self.assertIs(draw(3.75),first);self.assertIs(draw(3),first)
            self.assertEqual(set(first.index.bounds),{'A'})
            known.add('B');second=draw(3);self.assertIsNot(first,second);self.assertEqual(set(second.index.bounds),{'A','B'})
