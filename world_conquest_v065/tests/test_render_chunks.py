"""Independent pixel references, bounded caches and paint transaction behavior."""
import copy
import unittest
from PIL import Image,ImageChops
from core.raster_chunks import BackgroundChunks
from core.fog_chunks import FogChunks
from core.intelligence import IntelligenceCanvasLayer
from core.paint_coalescer import PaintCoalescer
from core.drawing_geometry import DrawingGeometry,simplify_path
from test_province_refresh import FakeCanvas


class ChunkTests(unittest.TestCase):
    def test_native_high_resolution_pixels_are_sampled_in_logical_map_space(self):
        source=Image.new('RGB',(48,32));source.putdata([((x*41)%256,(y*43)%256,(x+y)%256) for y in range(32) for x in range(48)])
        cache=BackgroundChunks(size=13,limit=100)
        for zoom in (1.5,3,4.5):
            expected=source.resize((round(12*zoom),round(8*zoom)),Image.Resampling.BILINEAR)
            actual=Image.new('RGB',expected.size)
            for origin,photo in cache.prepare(source,zoom,(0,0,12,8),lambda im:im.copy(),logical_size=(12,8)):actual.paste(photo,origin)
            # Fractional downsampling coefficients differ by at most two8-bit
            # levels from a full resize; no intermediate map-sized image exists.
            self.assertLessEqual(max(hi for lo,hi in ImageChops.difference(actual,expected).getextrema()),2)
        self.assertEqual(source.size,(48,32))
    def test_background_stays_within_one_channel_level_of_full_resize_at_all_zooms(self):
        source=Image.new('RGB',(137,93));source.putdata([((x*17+y*3)%256,(x+y*9)%256,(x*7+y*11)%256) for y in range(93) for x in range(137)])
        cache=BackgroundChunks(size=32,limit=800)
        for zoom in [1.5+i*.25 for i in range(13)]:
            with self.subTest(zoom=zoom):
                expected=source.resize((round(137*zoom),round(93*zoom)),Image.Resampling.BILINEAR)
                actual=Image.new('RGB',expected.size)
                for origin,photo in cache.prepare(source,zoom,(0,0,137,93),lambda im:im.copy()):actual.paste(photo,origin)
                # Pillow's partial resize uses float crop boxes, with at most
                # one8-bit rounding level difference from full-image resizing.
                self.assertLessEqual(max(high for low,high in ImageChops.difference(actual,expected).getextrema()),1)

    def test_background_camera_reuses_chunks_and_bounds_cache(self):
        source=Image.new('RGB',(300,200),'red');cache=BackgroundChunks(size=32,limit=24)
        first=cache.prepare(source,2,(0,0,40,40),lambda im:im.copy());count=cache.uploads
        second=cache.prepare(source,2,(1,1,39,39),lambda im:im.copy())
        self.assertEqual(cache.uploads,count);self.assertIs(first[0][1],second[0][1])
        for x in range(0,250,20):cache.prepare(source,6,(x,0,x+20,20),lambda im:im.copy())
        self.assertLessEqual(len(cache.cache),24);self.assertLessEqual(cache.bytes,24*32*32*4)
        self.assertEqual(source.getpixel((0,0)),(255,0,0))

    def test_background_frame_remains_complete_when_view_exceeds_cache_budget(self):
        source=Image.new('RGB',(100,100),'blue');cache=BackgroundChunks(size=16,limit=2)
        frame=cache.prepare(source,2,(0,0,100,100),lambda im:im.copy())
        actual=Image.new('RGB',(200,200))
        for origin,photo in frame:actual.paste(photo,origin)
        self.assertGreater(len(frame),len(cache.cache));self.assertEqual(len(cache.cache),2)
        self.assertIsNone(ImageChops.difference(actual,Image.new('RGB',(200,200),'blue')).getbbox())

    def test_fog_chunks_match_independent_legacy_reference(self):
        geometry={'Z':[[[5.25,1.75],[24,1],[24,25],[5,25]]],
                  'A':[[[0,0],[10,0],[10,20],[0,20]],[[31,2],[40,2],[40,7],[31,7]]],
                  'B':[[[22,3],[30,3],[30,15],[22,15]]]}
        for zoom in [1.5+i*.25 for i in range(13)]:
            legacy=IntelligenceCanvasLayer();canvas=FakeCanvas();legacy.refresh(canvas,geometry,{'Z','B'},set(),zoom,(0,0),photo_factory=lambda im:im.copy())
            expected=Image.new('RGBA',(280,180))
            for p in sorted(legacy.entries):
                photo,origin=legacy.photos[p,legacy.entries[p][0]];expected.alpha_composite(photo,origin)
            new=FogChunks(size=32,limit=200);c=FakeCanvas();new.refresh(c,geometry,{'Z','B'},set(),zoom,(0,0),view=(0,0,45,30),photo_factory=lambda im:im.copy())
            actual=Image.new('RGBA',expected.size)
            for key,(_,_,photo) in new.entries.items():actual.alpha_composite(photo,(key[0]*32,key[1]*32))
            # The legacy mask extends one pixel beyond map bounds; compare the
            # map interior, independently of Canvas clipping at negative pixels.
            diff=ImageChops.difference(actual,expected).crop((0,0,round(45*zoom),round(30*zoom)))
            self.assertFalse(any(band.getbbox() for band in diff.split()),f'zoom={zoom}: RGBA mismatch')

    def test_local_fog_revision_preserves_unaffected_items_and_cache(self):
        geometry={'A':[[[1,1],[10,1],[10,10],[1,10]]],'B':[[[50,1],[60,1],[60,10],[50,10]]]}
        canvas=FakeCanvas();layer=FogChunks(size=32,limit=16)
        args=(canvas,geometry,set(),set(),2,(0,0))
        layer.refresh(*args,view=(0,0,64,16),photo_factory=lambda im:im.copy())
        before=dict(layer.entries);count=layer.uploads;canvas.calls.clear()
        layer.refresh(*args,view=(0,0,64,16),photo_factory=lambda im:im.copy())
        self.assertFalse(canvas.calls);self.assertEqual(layer.uploads,count)
        layer.refresh(canvas,geometry,{'A'},{'A'},2,(0,0),view=(0,0,64,16),photo_factory=lambda im:im.copy())
        self.assertEqual(layer.entries[(3,0)],before[(3,0)])
        self.assertFalse(any(call[:2]==('delete','all') for call in canvas.calls))
        canvas.delete('all');layer.reset();count=layer.uploads
        indexes=layer.index_builds
        layer.refresh(canvas,geometry,{'A'},{'A'},2,(0,0),view=(0,0,64,16),photo_factory=lambda im:im.copy())
        self.assertEqual(layer.uploads,count)
        self.assertEqual(layer.index_builds,indexes)


class PaintAndGeometryTests(unittest.TestCase):
    def test_deferred_map_paint_refreshes_sight_and_markets_before_sidebar_text(self):
        import ast,copy
        from pathlib import Path
        from types import SimpleNamespace as NS
        tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=copy.deepcopy(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='update_ui'))
        branch=next(i for i,n in enumerate(node.body) if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=='selection_only')
        node.body=node.body[:branch+1]
        events=[];queue=PaintCoalescer()
        scope=dict(armies={'A':1},territory_owner={'A':1},refresh_management_flag=lambda:None,
            ensure_military_state=lambda:events.append('military'),ensure_intelligence=lambda:events.append('sight'),
            ensure_market_state=lambda:events.append('markets'),MARKET_ENGINE=NS(),map_mode_var=NS(get=lambda:'Markets'),
            draw_map=lambda:queue.request('map',lambda:events.append('paint')),
            update_location_sidebar=lambda:events.append('sidebar'),update_economy_sidebar=lambda:None,
            refresh_diplomacy_panel=lambda:None,refresh_management_window=lambda:None)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<real UI data/paint ordering>','exec'),scope)
        with queue.batch():
            scope['update_ui']();self.assertEqual(events,['military','sight','markets','sidebar'])
        self.assertEqual(events[-1],'paint')

    def test_standard_vector_avoids_lod_preparation_low_detail_enables_it(self):
        from unittest.mock import patch
        from renderer_fixture import renderer_fixture,Value
        canvas=FakeCanvas();env,tmp=renderer_fixture(canvas);self.addCleanup(tmp.cleanup)
        env['map_mode_var'].value='Relations'
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda im:im.copy()):
            env['_draw_map_impl']();self.assertNotIn('_DRAWING_GEOMETRY',env)
            geometry=next(iter(env['PROVINCE_GEOMETRY_CACHE'].values()))[0]
            env['map_detail_var']=Value('Low');env['_draw_map_impl']()
        self.assertIs(env['_DRAWING_GEOMETRY'].source,geometry)

    def test_turn_model_runs_immediately_and_ui_map_are_coalesced(self):
        queue=PaintCoalescer();events=[]
        def draw():events.append('map')
        def ui(selection_only=False):events.append(('ui',selection_only));queue.request('map',draw)
        with queue.batch():
            events.append('movement');queue.ui(ui,True);queue.request('map',draw)
            with queue.batch():events.append('combat');queue.ui(ui,False);queue.ui(ui,True)
            self.assertEqual(events,['movement','combat'])
        self.assertEqual(events,['movement','combat',('ui',False),'map'])
        self.assertFalse(queue.pending);self.assertEqual(queue.depth,0)

    def test_failed_paint_can_be_retried_without_poisoned_batch(self):
        queue=PaintCoalescer();events=[]
        with self.assertRaises(ValueError):
            with queue.batch():queue.request('bad',lambda:(_ for _ in ()).throw(ValueError('paint')))
        self.assertFalse(queue.flushing);self.assertEqual(queue.depth,0)
        queue.request('good',lambda:events.append('paint'));self.assertEqual(events,['paint'])

    def test_paint_failure_does_not_hide_simulation_failure(self):
        queue=PaintCoalescer()
        with self.assertRaisesRegex(RuntimeError,'simulation'):
            with queue.batch():
                queue.request('bad',lambda:(_ for _ in ()).throw(ValueError('paint')))
                raise RuntimeError('simulation')
        self.assertEqual(queue.depth,0);self.assertFalse(queue.pending)

    def test_drawing_lod_retains_shared_vertices_and_tiny_islands(self):
        geometry={'A':[[[0,0],[1,.02],[2,0],[4,0],[4,1],[4,2],[0,2]]],
                  'B':[[[4,0],[6,0],[6,2],[4,2],[4,1]]],
                  'Island':[[[10,10],[10.001,10],[10.001,10.001],[10,10.001]]]}
        original=copy.deepcopy(geometry);cache=DrawingGeometry();low=cache.prepare(geometry,2)
        self.assertLess(len(low['A'][0]),len(geometry['A'][0])*2)
        for point in ((4,0),(4,1),(4,2)):
            for p in ('A','B'):self.assertIn(point,list(zip(low[p][0][::2],low[p][0][1::2])))
        self.assertEqual(low['Island'][0],tuple(v for point in geometry['Island'][0] for v in point))
        self.assertEqual(geometry,original);self.assertIs(cache.prepare(geometry,2),low)
        high=cache.prepare(geometry,6);self.assertGreaterEqual(len(high['A'][0]),len(low['A'][0]))

    def test_lod_prepares_camera_provinces_lazily_and_water_stays_exact(self):
        geometry={'A':[[[0,0],[1,.01],[2,0],[2,2],[0,2]]],
                  'B':[[[5,0],[6,.01],[7,0],[7,2],[5,2]]]}
        cache=DrawingGeometry();first=cache.prepare(geometry,2,provinces={'A'})
        self.assertEqual(set(first),{'A'});a=first['A']
        second=cache.prepare(geometry,2,provinces={'B'})
        self.assertIs(second['A'],a);self.assertEqual(set(second),{'A','B'})
        water=cache.prepare(geometry,2,excluded={'A'},provinces={'A'})
        self.assertEqual(water['A'][0],tuple(v for point in geometry['A'][0] for v in point))

    def test_chunked_canvas_adapter_retains_vector_fallback(self):
        geometry={'A':[[[0,0],[5,0],[5,5],[0,5]]]};canvas=FakeCanvas()
        layer=IntelligenceCanvasLayer(chunked=True)
        layer.refresh(canvas,geometry,set(),set(),2,(0,0),view=(0,0,6,6),photo_factory=lambda im:im.copy())
        self.assertTrue(canvas.find_withtag('intelligence_chunk'))
        canvas.delete('all');layer.reset()
        layer.refresh(canvas,geometry,set(),set(),2,(0,0))
        self.assertTrue(canvas.find_withtag('terra_incognita'))
        self.assertFalse(canvas.find_withtag('intelligence_chunk'))
