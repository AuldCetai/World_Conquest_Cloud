import unittest
from PIL import Image
from core.province_raster_tiles import clipped_tile, prepare_tiles, ProvinceTileCache, draw_tiles
from core.province_canvas_items import ProvinceCanvasItems


class RasterTileTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new('RGBA', (8, 8), 'red')
        self.mask = Image.new('1', (4, 4), 1)
        self.mask.putpixel((1, 1), 0)
        self.package = {'fills': self.image, 'masks': {'A': (self.mask, (0, 0, 4, 4)),
            'B': (self.mask, (4, 4, 8, 8))}}
        self.overlay = Image.new('RGBA', (8, 8), (0, 255, 0, 220))
        self.cache = ProvinceTileCache()

    def prepare(self, owners=None, zoom=1, context='map'):
        return prepare_tiles(self.package, self.overlay, zoom, context,
            owners or {'A': 1, 'B': 1}, {'A': 2, 'B': 1}, self.cache, lambda x: x)

    def test_exact_mask_holes_and_opacity(self):
        tile, origin = clipped_tile(self.overlay, self.mask, (4, 4, 8, 8), 1)
        self.assertEqual(origin, (4, 4))
        self.assertEqual(tile.getpixel((1, 1))[3], 0)
        self.assertEqual(tile.getpixel((0, 0))[3], 220)

    def test_owner_change_reuses_unrelated_province(self):
        first = self.prepare()
        second = self.prepare({'A': 3, 'B': 1})
        self.assertIs(first['B'], second['B'])
        self.assertIsNot(first['A'], second['A'])

    def test_zoom_and_scenario_invalidate(self):
        first = self.prepare()
        zoomed = self.prepare(zoom=2)
        self.assertEqual(zoomed['B'][0], (8, 8))
        self.assertEqual(zoomed['B'][1].size, (8, 8))
        other = self.prepare(context='other')
        self.assertIsNot(first['A'], other['A'])
        self.assertEqual(len(self.cache.entries), 2)

    def test_controller_change_rebuilds_only_affected_tile(self):
        first = self.prepare()
        second = prepare_tiles(self.package, self.overlay, 1, 'map', {'A': 1, 'B': 1},
            {'A': 1, 'B': 1}, self.cache, lambda x: x)
        self.assertIsNot(first['A'], second['A'])
        self.assertIs(first['B'], second['B'])

    def test_canvas_roles_and_border_order(self):
        class Canvas:
            def __init__(self): self.calls = []
            def create_image(self, *coords, **options):
                self.calls.append((coords, options))
                return len(self.calls)
        canvas = Canvas()
        registry = ProvinceCanvasItems()
        anchors = draw_tiles(canvas, registry, dict(reversed(list(self.prepare().items()))), 'border',border_origin=(3,5))
        self.assertEqual(registry.items['A'], {'fill': [1], 'occupation': [2]})
        self.assertEqual(registry.items['B'], {'fill': [3], 'occupation': [4]})
        self.assertEqual(canvas.calls[-1][1]['tags'], ('province_raster_borders',))
        self.assertEqual(anchors[2], (3, (4, 4)))
        self.assertEqual(canvas.calls[-1][0],(3,5));self.assertEqual(anchors[-1],(5,(3,5)))

    def test_transparent_neutral_and_no_occupation(self):
        self.package['fills'] = Image.new('RGBA', (8, 8))
        self.overlay = Image.new('RGBA', (8, 8))
        result = self.prepare()
        self.assertIsNone(result['A'][1].getbbox())
        self.assertIsNone(result['A'][2].getbbox())

    def test_real_raster_pipeline_with_headless_photo_factory(self):
        import ast
        import logging
        import time
        from pathlib import Path
        from unittest.mock import patch
        source = (Path(__file__).resolve().parents[1] / 'world_conquest_v065_game.py').read_text(encoding='utf-8')
        node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                    and n.name == '_get_rasterized_province_layer')
        namespace = dict(province_explored=lambda p:True,Path=Path, MAP_FILE=Path('tests/nonexistent/map.txt'), WIDTH=8, HEIGHT=8,
            COLORS=['#000000', '#ff0000', '#00ff00'], PLAYER_NAMES=['Neutral', 'A', 'B'],
            TERRITORIES={'A':(1,1,'Europe'),'B':(5,5,'Europe')},
            territory_owner={'A': 1, 'B': 1}, territory_controller={'A': 2, 'B': 1},
            MAP_ZOOM=1, time=time, logging=logging, _MAP_RENDER_STATS={'raster_cache_hits': 0},
            _boost_hex_saturation=lambda color, strength: color,
            _polygon_owner_fill=lambda province, neutral: '#ff0000',
            territory_map_color=lambda province, mode: '#ff0000',
            prepare_tiles=prepare_tiles, PROVINCE_TILE_CACHE=ProvinceTileCache())
        color_node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                          and n.name == '_province_raster_colors')
        namespace['map_observed_owner']=lambda p,default=None:namespace['territory_owner'].get(p,default)
        namespace['_atlas_revision']=lambda:()
        namespace['_province_relief']=lambda:None
        namespace['map_observed_controller']=lambda p,default=None:namespace['territory_controller'].get(p,default)
        exec(compile(ast.Module(body=[node, color_node], type_ignores=[]), '<renderer>', 'exec'), namespace)
        geometry = {'A': [[(0, 0), (3, 0), (3, 3), (0, 3)]],
                    'B': [[(4, 4), (7, 4), (7, 7), (4, 7)]]}
        flat = {name: [tuple(c for point in parts[0] for c in point)] for name, parts in geometry.items()}
        with patch('PIL.ImageTk.PhotoImage', side_effect=lambda image: image.copy()):
            first = namespace['_get_rasterized_province_layer']('Political', geometry, flat, [], (0,0,8,8), 1, True)
            self.assertIsInstance(first, dict)
            namespace['territory_controller']['A'] = 1
            second = namespace['_get_rasterized_province_layer']('Political', geometry, flat, [], (0,0,8,8), 1, True)
        self.assertIs(first['tiles']['B'], second['tiles']['B'])
        self.assertIsNot(first['tiles']['A'], second['tiles']['A'])
        self.assertIsNone(second['tiles']['A'][2].getbbox())
        self.assertIs(first['borders'], second['borders'])
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            cropped=namespace['_get_rasterized_province_layer']('Political',geometry,flat,[],(6,6,8,8),1,True)
        self.assertEqual(cropped['border_origin'],(6,6));self.assertEqual(cropped['borders'].size,(2,2))
        self.assertEqual(set(cropped['tiles']),{'A','B'});self.assertIs(cropped['tiles']['B'],second['tiles']['B'])
        self.assertIs(cropped['tiles']['A'],second['tiles']['A'])
        namespace['province_explored']=lambda province:province=='B'
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            unknown=namespace['_get_rasterized_province_layer']('Political',geometry,flat,[],(0,0,8,8),1,True)
        self.assertEqual(set(unknown['tiles']),{'B'})
        namespace['province_explored']=lambda province:True
        from types import SimpleNamespace
        namespace['INTELLIGENCE']=SimpleNamespace(initialized=True,known={'A'})
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            unknown_border=namespace['_get_rasterized_province_layer']('Political',geometry,flat,[],(0,0,8,8),1,True)
            self.assertEqual(unknown_border['borders'].getpixel((7,4))[3],255)
            self.assertEqual(set(unknown_border['tiles']),{'A','B'})
            namespace['INTELLIGENCE'].known.add('B')
            revealed_border=namespace['_get_rasterized_province_layer']('Political',geometry,flat,[],(0,0,8,8),1,True)
        self.assertEqual(revealed_border['borders'].getpixel((7,4))[3],255)
        self.assertIs(unknown_border['borders'],revealed_border['borders'])
        # A water location with a straight partition and an island ring must
        # not contribute either artificial border; land coastlines remain.
        namespace['TERRITORIES']['B']=(5,5,'Sea Zone')
        namespace['_WATER_BOUNDARIES']={'B':geometry['B']}
        namespace['RASTER_MAP_PACKAGE_CACHE'].clear()
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            water=namespace['_get_rasterized_province_layer']('Political',geometry,flat,[],(0,0,8,8),1,True)
        self.assertEqual(water['borders'].getpixel((7,4))[3],0)
        self.assertEqual(water['borders'].getpixel((0,0))[3],255)

    def test_full_tiles_do_not_inherit_neighbor_pixels_from_shared_raster(self):
        colors = {'A': ('#0000ff',None), 'B': ('#ff0000',None)}
        tiles = prepare_tiles(self.package,self.overlay,1,'new',{'A':2,'B':1},
            {'A':2,'B':1},self.cache,lambda image:image,colors=colors)
        self.assertEqual(tiles['A'][1].getpixel((0,0)),(0,0,255,255))
        self.assertEqual(tiles['A'][1].getpixel((1,1))[3],0)
        self.assertIsNone(tiles['A'][2].getbbox())

    def test_market_membership_colour_change_keeps_unaffected_cached_tile(self):
        colors={'A':('#ff0000',None),'B':('#00ff00',None)}
        args=(self.package,self.overlay,1,'markets',{'A':1,'B':1},{'A':1,'B':1},self.cache,lambda image:image)
        first=prepare_tiles(*args,colors=colors);colors['A']=('#0000ff',None)
        second=prepare_tiles(*args,colors=colors)
        self.assertIs(first['B'],second['B']);self.assertIsNot(first['A'],second['A'])
        self.assertEqual(second['A'][1].getpixel((0,0)),(0,0,255,255))


class SmoothTileTests(unittest.TestCase):
    def test_filtered_edge_retains_source_and_matches_local_refresh(self):
        from core.province_raster_tiles import build_local_tiles
        mask=Image.new('1',(8,8))
        for y in range(8):
            for x in range(y+1):mask.putpixel((x,y),1)
        original=mask.tobytes();source=Image.new('RGBA',(8,8),'red')
        for zoom in (1.5,3.,4.5):
            tile,origin=clipped_tile(source,mask,(0,0,8,8),zoom)
            local=build_local_tiles(mask,(0,0,8,8),zoom,'red',None,lambda im:im)
            self.assertEqual(tile.tobytes(),local[1].tobytes())
            self.assertTrue(any(0<a<255 for a in tile.getchannel('A').getdata()))
        self.assertEqual(mask.tobytes(),original)

    def test_vector_fallback_omits_water_partition_and_keeps_land_outline(self):
        from renderer_fixture import renderer_fixture
        from test_province_refresh import FakeCanvas
        canvas=FakeCanvas();env,tmp=renderer_fixture(canvas);self.addCleanup(tmp.cleanup)
        env['map_mode_var'].value='Relations'
        env['TERRITORIES']['B']=(75,30,'Sea Zone')
        env['_draw_map_impl']()
        self.assertTrue(canvas.find_withtag('province_border_A'))
        self.assertFalse(canvas.find_withtag('province_border_B'))
