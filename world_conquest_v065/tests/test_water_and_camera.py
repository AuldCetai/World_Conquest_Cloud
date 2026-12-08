"""Current water, rendering rollback, obsolete rules and camera contracts."""
import ast
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from core.intelligence import Intelligence, RegionCatalog
from core.map_background import apply_background_exclusions
from core.map_data import is_sea_zone, parse_location_coordinates, read_map_records
from core.movement import MovementState, entry_permission

ROOT=Path(__file__).resolve().parents[1]


class WaterAndCameraTests(unittest.TestCase):
    def test_render_diagnostics_and_army_mode_read_live_intelligence(self):
        import time
        from types import SimpleNamespace as NS
        from renderer_fixture import renderer_fixture
        from test_province_refresh import FakeCanvas
        env,tmp=renderer_fixture(FakeCanvas());self.addCleanup(tmp.cleanup)
        env['INTELLIGENCE']=NS(initialized=True,known={'A','B'},visible={'A'})
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        color_node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='territory_map_color')
        exec(compile(ast.Module(body=[color_node],type_ignores=[]),'<real thematic color>','exec'),env)
        self.assertEqual(env['territory_map_color']('B','Army strength'),'#596579')
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='draw_map')
        stats=dict(full_redraws=0,calls=0,total_ms=0,max_ms=0)
        scope=dict(time=time,MAP_PAN_X=-.5,MAP_PAN_Y=-256.5,_MAP_RENDER_STATS=stats,_draw_map_impl=lambda:'drawn',_render_stage_mark=lambda *a:None,INTELLIGENCE=env['INTELLIGENCE'],TERRITORIES=env['TERRITORIES'])
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<real draw wrapper>','exec'),scope)
        self.assertEqual(scope['draw_map'](),'drawn')
        self.assertEqual((scope['MAP_PAN_X'],scope['MAP_PAN_Y']),(0,-256))
        self.assertEqual(stats['visible_provinces_last'],1);self.assertEqual(stats['explored_provinces_last'],2)

    def test_ocean_starts_unknown_on_both_exploration_policies(self):
        territories={'A':(0,0,'Europe'),'S':(1,0,'Sea Zone'),'O':(2,0,'Ocean'),'B':(3,0,'Europe')}
        catalog=RegionCatalog({'regions':{'home':dict(name='Home',color='#123456',provinces=list(territories))}},territories)
        for ti in (True,False):
            with self.subTest(ti=ti):
                state=Intelligence();owners={'A':1,'S':0,'O':0,'B':2}
                args=(1,territories,{'A':['S'],'S':['A','O'],'O':['S','B'],'B':['O']},owners,{},[],lambda a,b:False,{},catalog,'A',ti)
                state.update(*args)
                self.assertNotIn('O',state.known);self.assertEqual(state.visible,{'A','S'})
                # The same adjacency rules reveal an ocean when a real sight
                # source becomes adjacent; seas themselves never relay sight.
                owners['B']=1;state.update(*args)
                self.assertIn('O',state.known);self.assertIn('O',state.visible)
                owners['B']=2;state.update(*args)
                self.assertIn('O',state.known);self.assertNotIn('O',state.visible)
                loaded=Intelligence.from_payload(state.to_payload(),territories)
                self.assertEqual(loaded.known,state.known)

    def test_ocean_is_impassable_even_if_owned_and_allied(self):
        territories={'A':(0,0,'Europe'),'O':(1,0,'Ocean')}
        state=MovementState(territories,{'A':['O'],'O':['A']},{'A':1,'O':1},{},{},[],at_war=lambda *a:True,military_access=lambda *a:True)
        self.assertTrue(is_sea_zone(territories,'O'));self.assertFalse(entry_permission(state,'O',1))
        self.assertEqual(parse_location_coordinates('Ocean','1.125','0.25'),(1.125,.25))

    def test_background_omission_preserves_source_and_other_pixels(self):
        source=Image.new('RGB',(20,20),'#334455')
        changed=apply_background_exclusions(source,[dict(polygons=[[[5,5],[10,5],[10,10],[5,10]]],fill='#112738')])
        self.assertEqual(changed.getpixel((7,7)),(17,39,56))
        self.assertEqual(changed.getpixel((0,0)),source.getpixel((0,0)))
        self.assertEqual(source.getpixel((7,7)),(51,68,85))
        self.assertIs(apply_background_exclusions(source,[]),source)
        config=json.loads((ROOT/'data/scenarios/background_exclusions.json').read_text())
        self.assertEqual(set(config['maps']),{'world_1401_1350'})

    def test_full_renderer_uses_background_omissions_on_first_load(self):
        from renderer_fixture import renderer_fixture
        from test_province_refresh import FakeCanvas
        env,tmp=renderer_fixture(FakeCanvas());self.addCleanup(tmp.cleanup)
        folder=env['MAP_FILE'].parent;asset=env['WORLD_BACKGROUND_FILE']
        Image.new('RGB',(120,90),'#334455').save(asset)
        config=folder/'data/scenarios/background_exclusions.json';config.parent.mkdir(parents=True)
        config.write_text(json.dumps({'maps':{folder.name:[dict(polygons=[[[10,10],[50,10],[50,50],[10,50]]],fill='#112738')]}}))
        env['__file__']=str(folder/'game.py')
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']()
        self.assertEqual(env['WORLD_BACKGROUND_BASE'].getpixel((30,30)),(17,39,56))
        self.assertEqual(env['WORLD_BACKGROUND_BASE'].getpixel((0,0)),(51,68,85))

    def test_zoom_range_and_no_continent_bonus_executable_references(self):
        source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8');tree=ast.parse(source)
        env={}
        for node in tree.body:
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id.startswith('MAP_ZOOM') for t in node.targets):
                exec(compile(ast.Module(body=[node],type_ignores=[]),'<zoom constants>','exec'),env)
        self.assertEqual((env['MAP_ZOOM_MIN'],env['MAP_ZOOM_MAX'],env['MAP_ZOOM']),(1.5,4.5,3.))
        self.assertEqual(env['MAP_ZOOM_LEVELS'],tuple(1.5+i*.25 for i in range(13)))
        self.assertNotIn('USE_CONTINENT_BONUSES',source);self.assertNotIn('CONTINENT_BONUSES',source)
        self.assertNotIn('Continent bonus:',source);self.assertNotIn('_reveal_province_tiles',source)

    def test_camera_clamps_snaps_and_preserves_anchor_location(self):
        from types import SimpleNamespace as NS
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='set_map_zoom')
        calls=[];scope=dict(MAP_ZOOM=3.,MAP_ZOOM_MIN=1.5,MAP_ZOOM_MAX=4.5,MAP_ZOOM_LEVELS=tuple(1.5+i*.25 for i in range(13)),MAP_PAN_X=10.,MAP_PAN_Y=20.,canvas=NS(winfo_width=lambda:900,winfo_height=lambda:600,update_idletasks=lambda:None),_update_map_zoom_counter=lambda:None,draw_map=lambda:calls.append(True))
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<real zoom>','exec'),scope)
        for requested,expected in ((.25,1.5),(12.,4.5),(3.13,3.25)):
            before=((450-scope['MAP_PAN_X'])/scope['MAP_ZOOM'],(300-scope['MAP_PAN_Y'])/scope['MAP_ZOOM'])
            scope['set_map_zoom'](requested);self.assertEqual(scope['MAP_ZOOM'],expected)
            self.assertAlmostEqual((450-scope['MAP_PAN_X'])/expected,before[0]);self.assertAlmostEqual((300-scope['MAP_PAN_Y'])/expected,before[1])
        self.assertEqual(len(calls),3)

    def test_water_boundaries_do_not_draw_fill_cuts(self):
        from renderer_fixture import renderer_fixture
        from test_province_refresh import FakeCanvas
        env,tmp=renderer_fixture(FakeCanvas());self.addCleanup(tmp.cleanup)
        # Two fill pieces share an artificial vertical seam. Actual geographic
        # boundary is only the exterior square.
        geometry={'A':[[[10,10],[30,10],[30,50],[10,50]],[[30,10],[50,10],[50,50],[30,50]]]}
        flat={'A':[tuple(v for point in r for v in point) for r in geometry['A']]}
        env['_WATER_BOUNDARIES']={'A':[[[10,10],[50,10],[50,50],[10,50]]]}
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            raster=env['_get_rasterized_province_layer']('Political',geometry,flat,[],(0,0,120,90),1,True)
        self.assertEqual(raster['borders'].getpixel((30,30))[3],0)
        self.assertEqual(raster['borders'].getpixel((10,30))[3],255)

    def test_maintained_maps_cover_oceans_and_frozen_maps_are_flagged(self):
        registry=json.loads((ROOT/'data/content/wc_map_registry.json').read_text())['maps']
        for entry in registry:
            active=entry['id'] in ('world_1401_1350','japan_1400')
            self.assertEqual(entry['maintained'],active)
            if not active:continue
            rows=read_map_records(ROOT/entry['map_file'])[2]
            self.assertEqual(sum(r[1]=='Ocean' for r in rows),entry['ocean_location_count'])
            self.assertGreater(entry['ocean_location_count'],0)
            water={r[0] for r in rows if r[1] in ('Ocean','Sea Zone')}
            geom=json.loads((ROOT/entry['map_file']).with_name('province_polygons.json').read_text())
            self.assertEqual(set(geom['water_boundaries']),water)
            neighbors={r[0]:set(r[5]) for r in rows}
            for p in water:
                for n in neighbors[p]:self.assertIn(p,neighbors[n])

    def test_australia_locations_removed_and_remaining_land_connected(self):
        changes=json.loads((ROOT/'data/scenarios/geography_changes_v111.json').read_text())
        removed=set(changes['removed_provinces']);self.assertEqual(len(removed),46)
        rows=read_map_records(ROOT/'maps/world_1401_1350/wc_world_map.txt')[2]
        neighbors={r[0]:set(r[5]) for r in rows}
        self.assertFalse(removed&neighbors.keys())
        self.assertTrue(all(not removed&ns for ns in neighbors.values()))
        land={r[0] for r in rows if r[1] not in ('Sea Zone','Ocean')}
        redesign=json.loads((ROOT/'data/scenarios/geography_changes_v127.json').read_text())['maps']['world_1401_1350']
        current=json.loads((ROOT/'data/scenarios/geography_changes_v128.json').read_text())['maps']['world_1401_1350']
        self.assertEqual(len(land),current['land'])
        blocked=set(redesign['impassable'])
        self.assertTrue(all(not neighbors[p] for p in blocked))
        self.assertTrue(all(not blocked&ns for ns in neighbors.values()))
        types=json.loads((ROOT/'data/content/wc_connection_types.json').read_text())
        for a,b in changes['replacement_crossings']:
            if a not in neighbors or b not in neighbors:continue
            self.assertIn(b,neighbors[a]);self.assertEqual(types['|'.join(sorted((a,b)))],'sea')
        regions=json.loads((ROOT/'data/scenarios/regions.json').read_text())['maps']['world_1401_1350']['regions']
        self.assertTrue(all(not removed&set(r['provinces']) for r in regions.values()))
