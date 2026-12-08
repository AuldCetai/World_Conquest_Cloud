"""Independent edge-fill retention, transient layout and uninhabited passage regressions."""
import ast,json,tempfile,unittest
from pathlib import Path
from core.camera_frame import ViewportLayout,ProvinceRetention,CanvasReconciler
from core.map_data import read_map_records,read_location_properties,read_produced_goods
from core.movement import MovementState,entry_permission
from core.province_raster_tiles import draw_tiles
from core.province_canvas_items import ProvinceCanvasItems
from test_camera_frame import Canvas
ROOT=Path(__file__).resolve().parents[1]

class Widget:
    def __init__(self):self.dimensions=(640,1);self.jobs=[]
    def winfo_width(self):return self.dimensions[0]
    def winfo_height(self):return self.dimensions[1]
    def after_idle(self,job):self.jobs.append(job);return len(self.jobs)

class ViewportTests(unittest.TestCase):
    def test_degenerate_canvas_does_not_clear_publish_or_acknowledge_dirty_state(self):
        widget=Widget();layout=ViewportLayout(widget,lambda:None);tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='draw_map')
        env=dict(_MAP_VIEWPORT_LAYOUT=layout,_MAP_RENDER_STATS={},_DIRTY_PROVINCES={'A'},_MAP_GLOBAL_RENDER_KEY=('valid',))
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<real draw guard>','exec'),env);env['draw_map']()
        self.assertEqual(env['_DIRTY_PROVINCES'],{'A'});self.assertEqual(env['_MAP_GLOBAL_RENDER_KEY'],('valid',));self.assertEqual(env['_MAP_RENDER_STATS']['degenerate_canvas_draws_skipped'],1)
    def test_resize_coalesces_latest_valid_size_and_skips_already_painted(self):
        w=Widget();calls=[];layout=ViewportLayout(w,lambda:(calls.append(w.dimensions),layout.painted()))
        self.assertFalse(layout.ready());layout.request();self.assertEqual(w.jobs,[])
        w.dimensions=(640,480);layout.request();w.dimensions=(800,600);layout.request();self.assertEqual(len(w.jobs),1)
        w.jobs.pop()();self.assertEqual(calls,[(800,600)]);layout.request();self.assertEqual(w.jobs,[])
        w.dimensions=(800,1);layout.request();self.assertEqual(w.jobs,[]);self.assertEqual(layout.painted_size,(800,600))
    def test_unstarted_resize_does_not_paint_setup_screen(self):
        w=Widget();w.dimensions=(800,600);layout=ViewportLayout(w,lambda:self.fail('setup resize must not draw'))
        layout.request();self.assertEqual(w.jobs,[])
    def test_viewport_crossing_fill_has_no_image_replay_while_marker_reconciles(self):
        c=Canvas();fill=c.create_image(1,2,image='fill',tags=('province_raster','edge'));occ=c.create_image(1,2,image='occupation',tags=('province_raster','occ'));marker=c.create_oval(0,0,2,2,tags=('territory','edge'))
        roles={'edge':{'fill':[fill],'occupation':[occ],'marker':[marker]}};tiles={'edge':((1,2),'fill','occupation')}
        scene=ProvinceRetention(c,roles,tiles,['edge'],lambda p:(-10,50),(0,0,100,100),(20,0,120,100),tile_bounds={'edge':(-30,10,40,90)})
        self.assertEqual(scene.provinces,set());self.assertEqual(scene.ids,{fill,occ});self.assertEqual(set(scene.roles['edge']),{'fill','occupation'})
        registry=ProvinceCanvasItems();registry.items=scene.roles
        with CanvasReconciler(c,scene.ids) as replay:
            c.delete('all');draw_tiles(c,registry,tiles,[],retained=scene)
        self.assertEqual(replay.replay_by_kind,{});self.assertEqual(c.find_all(),(fill,occ))
    def test_dirty_and_departing_fills_are_not_retained(self):
        c=Canvas();item=c.create_image(0,0,tags=('fill',));roles={'A':{'fill':[item]}};tiles={'A':((0,0),'fill','occupation')}
        for dirty,bounds in (({'A'},(10,10,40,40)),(set(),(-20,10,-5,40))):
            scene=ProvinceRetention(c,roles,tiles,['A'],lambda p:(-10,50),(0,0,100,100),(20,0,120,100),dirty,tile_bounds={'A':bounds})
            self.assertFalse(scene.tiles);self.assertFalse(scene.ids)

class CameraPixelTests(unittest.TestCase):
    def test_drag_uses_one_integer_camera_grid_for_images_and_overlays(self):
        from types import SimpleNamespace as NS
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='on_map_pan_motion')
        class C:
            def move(self,*args):self.moved=args
            def configure(self,**kw):pass
        canvas=C();frame=NS(rendered_pan=None);scope=dict(_MAP_DRAG_START=(0,0,10,20),MAP_PAN_X=10,MAP_PAN_Y=20,canvas=canvas,CAMERA_FRAME=frame)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<real drag>','exec'),scope)
        scope['on_map_pan_motion'](NS(x=-266.5,y=-532.5))
        self.assertEqual((scope['MAP_PAN_X'],scope['MAP_PAN_Y']),(-256,-512));self.assertEqual(frame.rendered_pan,(-256,-512));self.assertEqual(canvas.moved,('all',-266,-532))

class UninhabitedTests(unittest.TestCase):
    def fixture(self,owner='Neutral',uninhabited=True,good='none'):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name)/'map.txt'
        p.write_text('[map]\nwidth=200\nheight=200\n[territories]\nPassage | Africa | 10 | 10 | '+owner+' | Town | '+good+' | Desert | None | {} | {"tag":"Neutral","since_day":1} | {} | '+json.dumps(dict(uninhabited=uninhabited))+'\nTown | Africa | 50 | 10 | TAG0 | Passage | food\n')
        return p
    def test_uninhabited_land_has_no_goods_but_keeps_connections_and_open_transit(self):
        p=self.fixture();self.assertEqual(read_produced_goods(p)['Passage'],'none');self.assertEqual(read_map_records(p)[2][0][5],('Town',))
        s=MovementState({'Passage':(10,10,'Africa')},{'Passage':['Town']},{'Passage':1},{},{},[],neutral_owner=1)
        self.assertTrue(entry_permission(s,'Passage',0))
    def test_uninhabited_schema_rejects_invalid_bool_ownership_and_production(self):
        for options in (dict(uninhabited=1),dict(owner='TAG0'),dict(good='iron')):
            with self.assertRaises(ValueError):read_location_properties(self.fixture(**options))
    def test_uninhabited_economy_is_zero_even_with_stale_buildings(self):
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'));names={'_province_economy_record','territory_supply_limit','territory_income'};nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
        env=dict(_UNINHABITED_PROVINCES={'passage'},territory_economy={'passage':dict(base_income=999,buildings=['Mine'])})
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<real uninhabited economy>','exec'),env)
        self.assertEqual(env['_province_economy_record']('passage'),dict(income=0,resources={}));self.assertEqual(env['territory_income']('passage'),0);self.assertEqual(env['territory_supply_limit']('passage'),0)
    def test_authored_sahara_is_neutral_empty_and_reaches_new_south_border(self):
        path=ROOT/'maps/world_1401_1350/wc_world_map.txt';rows={r[0]:r for r in read_map_records(path)[2]};p='Sahara Hub 01-01';props=read_location_properties(path)
        self.assertTrue(props[p]['uninhabited']);self.assertEqual(rows[p][4],'Neutral');self.assertEqual(read_produced_goods(path)[p],'none')
        routes=json.loads((ROOT/'data/scenarios/geography_changes_v128.json').read_text())['routes']
        self.assertEqual(set(rows[p][5]),set(routes[p]))
        self.assertTrue(any('Province 1401-1034' in ends for ends in routes.values()))
        d=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text())['maps']['world_1401_1350'][p]
        self.assertEqual(d['cultures'],{'Uninhabited':100})
        edits=json.loads((ROOT/'data/scenarios/geography_changes_v127.json').read_text())['v127']
        for deleted in edits['removed_ids']:self.assertNotIn(deleted,rows)
        for row in rows.values():self.assertFalse(set(row[5])&set(edits['removed_ids']))

    def test_ai_fabrication_skips_uninhabited_passages_but_keeps_normal_targets(self):
        from test_nation_runtime import NationRuntimeTests
        runtime,e,_,_=NationRuntimeTests().fixture();system=e['NATION_SYSTEMS']
        e.update(owned_by=lambda o:['A'],territory_income=lambda p:1,player_treasury={'0':150},NEIGHBORS={'A':['B','C']},TERRITORIES={p:(0,0,'Africa') for p in ('A','B','C')},_UNINHABITED_PROVINCES={'B'})
        e['LOCATION_TITLES'].add('A','cores','TAG0',1,None)
        runtime.ai_month(0)
        self.assertEqual([j['province'] for j in system.projects.values()],['C'])

    def test_uninhabited_location_provides_no_manpower(self):
        from core.manpower import manpower_limits
        self.assertEqual(manpower_limits(0,{'Passage':0},{'Passage':0},{'Passage':dict(resource='none',development={'Infrastructure':10})}),(0,0))
    def test_old_abstract_links_cannot_jump_new_impassable_regions(self):
        path=ROOT/'maps/world_1401_1350/wc_world_map.txt';rows={r[0]:r for r in read_map_records(path)[2]}
        report=json.loads((ROOT/'data/scenarios/geography_changes_v127.json').read_text())['v127']
        expected={frozenset(('Province 1401-0852','Province 1401-0885')),frozenset(('Province 1401-0885','Province 1401-0892'))}
        self.assertEqual({frozenset(edge) for edge in report['invalid_crossings_removed']},expected)
        for edge in expected:
            a,b=sorted(edge);self.assertNotIn(b,rows[a][5]);self.assertNotIn(a,rows[b][5])
