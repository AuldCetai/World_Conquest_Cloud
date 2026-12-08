"""Coastal sight, impassability and bounded presentation work."""
import copy
import json
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from PIL import Image
from core.intelligence import Intelligence, IntelligenceCanvasLayer, RegionCatalog
from core.map_data import read_map_records
from core.movement import MovementState, entry_permission
from core.army_routes import find_route
from core.province_raster_tiles import ProvinceTileCache, prepare_tiles
from tools.build_coastal_seas import digest
import test_intelligence_regions as fixtures

ROOT=Path(__file__).resolve().parents[1]


class CoastalVisibilityTests(unittest.TestCase):
    def test_seas_use_region_exploration_and_one_hop_sight(self):
        t={'A':(0,0,'Europe'),'S':(1,0,'Sea Zone'),'D':(3,0,'Europe'),'Z':(4,0,'Sea Zone')}
        n={'A':['S'],'S':['A'],'D':['Z'],'Z':['D']}
        catalog=RegionCatalog({'regions':{'home':dict(name='Home',color='#123456',provinces=['A','S']),'far':dict(name='Far',color='#123456',provinces=['D','Z'])}},t)
        state=Intelligence();controllers={'A':1,'D':2,'S':0,'Z':0}
        args=(1,t,n,controllers,{},[],lambda a,b:False,{})
        state.update(*args,catalog,'A',True)
        self.assertEqual(state.visible,{'A','S'});self.assertEqual(state.known,{'A','S'})
        controllers['D']=1;state.update(*args,catalog,'A',True)
        self.assertEqual(state.visible,set(t));controllers['D']=2;state.update(*args,catalog,'A',True)
        self.assertEqual(state.visible,{'A','S'});self.assertEqual(state.known,set(t))

    def test_seas_cannot_be_entered_or_used_as_routes_even_when_owned_or_accessible(self):
        t={'A':(0,0,'Europe'),'S':(1,0,'Sea Zone'),'B':(2,0,'Europe')}
        s=MovementState(t,{'A':['S'],'S':['A','B'],'B':['S']},{p:1 for p in t},{},{},[],at_war=lambda a,b:True,military_access=lambda a,b:True)
        self.assertFalse(entry_permission(s,'S',1));self.assertEqual(find_route(s,'A','B',1),[])
        s.owners['S']=2;self.assertFalse(entry_permission(s,'S',1))
        import test_movement as movement
        legacy=movement.state();legacy.territories['B']=(0,0,'Sea Zone')
        self.assertFalse(movement.dispatch(legacy)[0])


    def test_seas_cannot_recruit(self):
        from army_ui_fixture import army_ui_fixture
        from core.army_commands import recruit_army
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup)
        state=env['_movement_state']();state.territories['A']=(0,0,'Sea Zone')
        before=copy.deepcopy(state.registry.to_payload())
        with self.assertRaises(ValueError):recruit_army(state,'A','infantry',1)
        self.assertEqual(state.registry.to_payload(),before)

    def test_fogged_explored_markers_hide_and_reveal_with_retained_ids(self):
        calls=[]
        env=dict(INTELLIGENCE=NS(initialized=True,known={'A','B'},visible={'A'}),TERRITORIES={'A':None,'B':None},_MAP_RENDER_STATS=dict(canvas_clear_all_calls=1),PROVINCE_CANVAS_ITEMS=NS(items={'B':dict(fill=[1],occupation=[2],marker=[3],owner_ring=[4],label=[5])}),canvas=NS(itemconfigure=lambda item,**kw:calls.append((item,kw))))
        fixtures.VisibilityAdapterTests().functions({'_refresh_exploration_metadata'},env)
        env['_refresh_exploration_metadata']();self.assertEqual({p for p,_ in calls},{3,4,5,'capital_province_B'});self.assertTrue(all(k['state']=='hidden' for _,k in calls))
        calls.clear();env['INTELLIGENCE'].visible.add('B');env['_refresh_exploration_metadata']();self.assertTrue(all(k['state']=='normal' for _,k in calls))
        calls.clear();env['INTELLIGENCE'].visible.remove('B');env['_refresh_exploration_metadata']();self.assertTrue(all(k['state']=='hidden' for _,k in calls));self.assertEqual(env['PROVINCE_CANVAS_ITEMS'].items['B']['marker'],[3])

    def test_offscreen_masks_never_create_canvas_items_and_reenter_correctly(self):
        canvas=fixtures.FogCanvasTests.Canvas();layer=IntelligenceCanvasLayer()
        g={'A':[[[0,0],[10,0],[10,10]],[[1000,1000],[1010,1000],[1010,1010]]],'B':[[[100,0],[110,0],[110,10]]]}
        layer.refresh(canvas,g,set(),set(),1,(0,0),view=(-1,-1,11,11));self.assertEqual(set(layer.entries),{'A'});self.assertEqual(len(layer.entries['A'][1]),1)
        ids=copy.deepcopy(layer.entries);canvas.calls.clear();layer.refresh(canvas,g,set(),set(),1,(0,0),view=(-1,-1,11,11));self.assertEqual(canvas.calls,[]);self.assertEqual(layer.entries,ids)
        layer.refresh(canvas,g,{'B'},set(),1,(0,0),view=(99,-1,111,11));self.assertEqual(set(layer.entries),{'B'});self.assertEqual(layer.entries['B'][0],'fog')

    def test_hidden_tiles_allocate_no_photos_and_cached_tiles_survive_culling(self):
        image=Image.new('RGBA',(8,4),'red');mask=Image.new('1',(4,4),1)
        package=dict(fills=image,masks={'A':(mask,(0,0,4,4)),'B':(mask,(4,0,8,4))})
        cache=ProvinceTileCache();photos=[]
        def factory(im):photos.append(im);return im
        def render(provinces):return prepare_tiles(package,image,1,'map',{'A':1,'B':1},{'A':1,'B':1},cache,factory,provinces=provinces)
        a=render({'A'});count=len(photos);self.assertNotIn('B',cache.entries)
        self.assertEqual(render(set()),{});self.assertEqual(len(photos),count);self.assertIs(render({'A'})['A'],a['A'])
        render({'B'});self.assertGreater(len(photos),count)

    def test_hidden_army_arrivals_still_resolve(self):
        import test_movement as movement
        from core.movement import resolve_arrivals
        state=movement.state();ok,result=movement.dispatch(state)
        self.assertTrue(ok,result)
        before=copy.deepcopy((state.owners,state.armies,state.composition,state.orders))
        intelligence=Intelligence()
        intelligence.update(99,state.territories,state.neighbors,state.owners,{},[{**o,'army_id':'hidden'} for o in state.orders],lambda a,b:False,{})
        self.assertFalse(intelligence.visible)
        self.assertEqual(before,(state.owners,state.armies,state.composition,state.orders))
        arrivals=resolve_arrivals(state,turn=100+result['travel_days'],unit_days=movement.DAYS,default_owner=1)
        self.assertTrue(arrivals);self.assertEqual(state.orders,[]);self.assertEqual(state.armies['B'],5)

    def test_shared_borders_skip_unknown_provinces_and_reveal_locally(self):
        from core.country_borders import CountryBorderLayer
        from test_province_refresh import FakeCanvas
        g={p:[[[x,0],[x+10,0],[x+10,10],[x,10]]] for p,x in [('A',0),('B',10),('C',20)]}
        t={p:(0,0,'Europe') for p in g};owners={'A':1,'B':2,'C':3};canvas=FakeCanvas();layer=CountryBorderLayer()
        known={'A','B'};layer.refresh(canvas,g,t,owners,1,(0,0),explored=known)
        self.assertEqual(len(layer.items),1);old=next(iter(layer.items.values()))
        known.add('C');layer.refresh(canvas,g,t,owners,1,(0,0),explored=known,dirty={'C'})
        self.assertEqual(len(layer.items),2);self.assertIn(old,layer.items.values())

    def test_unknown_tiles_are_retained_beneath_fog(self):
        from unittest.mock import patch
        from renderer_fixture import renderer_fixture
        from test_province_refresh import FakeCanvas
        canvas=FakeCanvas();env,tmp=renderer_fixture(canvas);self.addCleanup(tmp.cleanup)
        env['INTELLIGENCE']=NS(initialized=True,known={'A'},visible={'A'})
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']();active=env['RASTER_MAP_LAYER_PHOTO']
            self.assertEqual(set(active['tiles']),{'A','B'})
            ids=copy.deepcopy(env['PROVINCE_CANVAS_ITEMS'].items)
            photos=dict(active['tiles'])
            env['INTELLIGENCE'].known.add('B')
            env['_draw_map_impl']()
            self.assertEqual(env['PROVINCE_CANVAS_ITEMS'].items,ids)
            self.assertEqual(env['RASTER_MAP_LAYER_PHOTO']['tiles'],photos)
            env['map_mode_var'].value='Terrain type';env['_draw_map_impl']()
            self.assertIsNone(env['RASTER_MAP_LAYER_PHOTO']);self.assertEqual(env['_MAP_RENDER_STATS']['tiles_last'],0)

    def test_fractional_sea_anchors_parse_without_changing_land_coordinates(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'map.txt'
            text='[map]\nwidth=200\nheight=200\n[territories]\nA | Europe | 10 | 10 | Neutral | S\nS | Sea Zone | 10.125 | 0.25 | Neutral | A\n'
            path.write_text(text)
            rows=read_map_records(path)[2]
            self.assertIsInstance(rows[0][2],int);self.assertEqual(rows[1][2:4],(10.125,.25))
            path.write_text(text.replace('10.125','nan'))
            with self.assertRaises(ValueError):read_map_records(path)

    def test_raster_fog_batches_parts_and_reuses_photos_across_canvas_resets(self):
        from test_province_refresh import FakeCanvas
        canvas=FakeCanvas();layer=IntelligenceCanvasLayer();built=[]
        g={'A':[[[0,0],[10,0],[10,10],[0,10]],[[20,0],[30,0],[30,10],[20,10]]],
           'B':[[[40,0],[50,0],[50,10],[40,10]]]}
        def factory(bitmap):built.append(bitmap);return bitmap.copy()
        def render():layer.refresh(canvas,g,{'A'},set(),2,(5,7),view=(-1,-1,60,20),photo_factory=factory)
        render();self.assertEqual(len(built),2)
        self.assertTrue(all(len(ids)==1 and canvas.type(ids[0])=='image' for _,ids in layer.entries.values()))
        fog=layer.photos['A','fog'][0];unknown=layer.photos['B','unknown'][0]
        self.assertEqual(fog.getpixel((4,4))[3],128);self.assertEqual(fog.getpixel((30,4))[3],0);self.assertEqual(unknown.getpixel((4,4))[3],255)
        self.assertEqual(unknown.getpixel((0,0))[3],255);self.assertEqual(layer.photos['B','unknown'][1],(79,-1))
        ids=copy.deepcopy(layer.entries);canvas.calls.clear();render();self.assertEqual(layer.entries,ids);self.assertFalse(canvas.calls)
        canvas.delete('all');layer.reset();render();self.assertEqual(len(built),2);self.assertIs(layer.photos['A','fog'][0],fog)
        layer.refresh(canvas,g,{'A','B'},{'A'},2,(5,7),view=(-1,-1,60,20),photo_factory=factory)
        self.assertNotIn('A',layer.entries);self.assertEqual(layer.entries['B'][0],'fog');self.assertEqual(len(built),3)

    def test_preload_suppresses_provisional_paint_and_restores_hidden_states(self):
        import logging,time,tempfile
        from test_province_refresh import FakeCanvas
        from renderer_fixture import Value
        canvas=FakeCanvas();visible=canvas.create_polygon(0,0,10,0,10,10,state='normal');hidden=canvas.create_polygon(20,0,30,0,30,10,state='hidden')
        canvas.find_all=lambda:tuple(canvas.items)
        canvas.itemcget=lambda item,key:canvas.items[item]['options'].get(key,'')
        checks=[]
        def cache(zoom):
            checks.append(zoom);self.assertTrue(all(canvas.itemcget(i,'state')=='hidden' for i in canvas.find_all()))
        with tempfile.TemporaryDirectory() as folder:
            env=dict(canvas=canvas,time=time,logging=logging,MAP_ZOOM=3,MAP_PAN_X=0,MAP_PAN_Y=0,MAP_ZOOM_LEVELS=tuple(2+i*.25 for i in range(17)),map_mode_var=Value('Political'),MAP_FILE=Path(folder)/'map.txt',WORLD_BACKGROUND_RESIZED_CACHE={},draw_map=lambda:None,_get_background_photo=cache,_map_option=lambda *a:True,_map_detail_level=lambda:'Standard',_update_map_zoom_counter=lambda:None)
            fixtures.VisibilityAdapterTests().functions({'preload_map_caches'},env);env['preload_map_caches'](show_progress=False)
        self.assertEqual(checks,[3]);self.assertEqual(canvas.itemcget(visible,'state'),'normal');self.assertEqual(canvas.itemcget(hidden,'state'),'hidden');self.assertEqual(env['MAP_ZOOM'],3)

    def test_every_map_has_coastal_sight_links_and_preserves_land(self):
        manifest=json.loads((ROOT/'data/scenarios/coastal_seas.json').read_text())['maps']
        for scenario,audit in manifest.items():
            rows=read_map_records(ROOT/'maps'/scenario/'wc_world_map.txt')[2]
            land=[r for r in rows if r[1] not in ('Sea Zone','Ocean')];land_ids={r[0] for r in land};seas={r[0]:r for r in rows if r[1]=='Sea Zone'}
            polys=json.loads((ROOT/'maps'/scenario/'province_polygons.json').read_text())['polygons']
            self.assertEqual(len(land),audit['land_count']);self.assertEqual(len(seas),audit['sea_count']);self.assertTrue(seas)
            self.assertEqual(digest([[*r[:5],sorted(set(r[5])&land_ids)] for r in land]),audit['land_rows'])
            self.assertEqual(digest({p:polys[p] for p in sorted(land_ids)}),audit['land_polygons'])
            neighbors={r[0]:set(r[5]) for r in rows}
            for p,r in seas.items():
                self.assertEqual(r[4],'Neutral');self.assertTrue(r[5] or p in audit.get('isolated_impassable_coasts',[]));self.assertEqual(set(r[5])&land_ids,set(audit['sea_links'][p]))
                for n in r[5]:self.assertIn(p,neighbors[n])
            self.assertEqual(set(polys),set(neighbors))
