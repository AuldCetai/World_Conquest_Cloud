"""Current movement/queue/construction/privacy contracts; no historical map suite."""
import ast,copy,unittest
from pathlib import Path
from dataclasses import replace
from core.construction import Construction,duration
from core.army_routes import order_route
from renderer_next.adapter import game_snapshot
from renderer_next.route_paths import smooth_path
from renderer_next.contracts import Overlay

class ControlsTests(unittest.TestCase):
    def test_construction_cost_time_pause_capture_and_roundtrip(self):
        c=Construction();o={'P':0};control=dict(o);e={'P':dict(buildings=[])};gold={'0':1000};cost={'Fort':50,'Farm':10}
        self.assertTrue(c.start('P','Fort',0,1,o,control,e,gold,cost)[0]);self.assertEqual(gold['0'],950)
        self.assertEqual(duration('Fort'),120);self.assertEqual(duration('Farm'),30)
        self.assertFalse(c.start('P','Fort',0,1,o,control,e,gold,cost)[0])
        for day in range(2,12):c.advance(day,o,control,e)
        self.assertFalse(e['P']['buildings']);self.assertEqual(c.pending('P','Fort')['progress'],10)
        control['P']=1;c.advance(12,o,control,e);self.assertEqual(c.pending('P','Fort')['progress'],10)
        c=Construction.from_payload(c.to_payload(),o,cost,2);control['P']=0
        for day in range(13,123):c.advance(day,o,control,e)
        self.assertEqual(e['P']['buildings'],['Fort']);self.assertFalse(c.jobs)
        c.start('P','Farm',0,123,o,control,e,gold,cost);o['P']=1
        self.assertEqual(c.advance(124,o,control,e),[('cancelled','P','Farm')]);self.assertEqual(gold['0'],940)
        with self.assertRaises(ValueError):Construction.from_payload({'missing':{}},o,cost,2)

    def test_movement_override_resets_duration_and_invalid_target_keeps_order(self):
        from test_routes_strategy_and_reserves import RoutesStrategyReserveTests
        f=RoutesStrategyReserveTests();env,s,key=f.fixture();self.addCleanup(f.doCleanups)
        days=env['UNIT_MOVEMENT_DAYS'];self.assertTrue(order_route(s,key,'C',1,1,days)[0]);original=copy.deepcopy(s.orders)
        self.assertFalse(order_route(s,key,'missing',1,3,days)[0]);self.assertEqual(s.orders,original)
        self.assertTrue(order_route(s,key,'B',1,4,days,progress_turn=4.9)[0])
        self.assertEqual(len(s.orders),1);self.assertEqual(s.orders[0]['source'],'A')
        self.assertEqual(s.orders[0]['departure_turn'],4);self.assertEqual(s.orders[0]['arrival_turn'],14)
        before=copy.deepcopy(s.orders)
        self.assertFalse(order_route(s,key,'C',1,9,days,progress_turn=9)[0]);self.assertEqual(s.orders,before)

    def test_queue_uses_normal_buttons_and_limits_total_to_five(self):
        from test_separate_recruitment import recruitment_fixture
        e,tmp,warnings=recruitment_fixture();self.addCleanup(tmp.cleanup)
        for unit in ('Infantry','Cavalry','Artillery','Infantry','Cavalry'):e['recruit_unit'](unit)
        self.assertEqual(sum(j['remaining'] for j in e['recruitment_queues']['1']),5)
        e['recruit_unit']('Infantry');self.assertEqual(sum(j['remaining'] for j in e['recruitment_queues']['1']),5)
        self.assertTrue(warnings)

    def test_province_inspection_clears_army_selection(self):
        from army_ui_fixture import army_ui_fixture
        e,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup)
        source=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
        node=next(n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='inspect_map_province')
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),e)
        e['province_explored']=lambda p:True;e['ARMY_SELECTION'].ids=[e['ARMY_REGISTRY'].primary_id('A')]
        e['selected_army_id']=e['ARMY_SELECTION'].primary;e['inspect_map_province']('B')
        self.assertFalse(e['ARMY_SELECTION'].ids);self.assertIsNone(e['selected_army_id'])

    def test_one_curved_route_and_centered_moving_strength_plaque(self):
        from test_renderer_visibility import game_fixture
        _,g,own,foreign=game_fixture();g['INTELLIGENCE'].known.add('Sea');g['INTELLIGENCE'].visible.add('B')
        order=dict(army_id=own.army_id,owner=0,source='A',target='B',waypoints=['Sea'],departure_turn=1,arrival_turn=11)
        g['pending_movement_orders']=[order];g['_visible_movement_orders']=lambda:[order]
        own.status='moving';own.source='A';own.target='B'
        scene=game_snapshot(g,'r1',1);routes=[o for o in scene.overlays if o.kind=='route']
        self.assertEqual(len(routes),1);self.assertEqual(len(routes[0].points),3)
        self.assertFalse(any(o.kind in ('arrow','flag') for o in scene.overlays))
        army=next(o for o in scene.overlays if o.id=='army:'+own.army_id)
        self.assertEqual(army.text,'0,6k');self.assertEqual(army.offset,(0.,0.));self.assertTrue(army.moving)
        path=smooth_path(((0.,0.),(100.,0.)))
        self.assertEqual(path[0],(0.,0.));self.assertEqual(path[-1],(100.,0.));self.assertGreater(path[4][1],0)
        self.assertEqual(smooth_path(routes[0].points)[-1],routes[0].end)

    def test_foreign_visible_counts_are_unknown_and_neutral_has_no_country_label(self):
        from test_renderer_visibility import game_fixture
        _,g,own,foreign=game_fixture();g['INTELLIGENCE'].visible.add('B')
        g['PLAYER_NAMES']=['Own','Foreign','Neutral'];g['COUNTRY_BY_INDEX'][2]={'tag':'NEUT'}
        g['map_observed_owner']=lambda p:2 if p=='B' else 0
        scene=game_snapshot(g,'r1',1)
        army=next(o for o in scene.overlays if o.id=='army:'+foreign.army_id)
        self.assertEqual(army.text,'??');self.assertEqual(scene.appearances['B'].owner,'Neutral')
        g['is_allied']=lambda a,b:a!=b
        army=next(o for o in game_snapshot(g,'r1',2).overlays if o.id=='army:'+foreign.army_id)
        self.assertEqual(army.text,'0,6k')

    def test_route_transport_preserves_curve_and_moving_role(self):
        from test_renderer_next import fixture
        from renderer_next.stream import Encoder,Decoder
        geometry,s=fixture();o=Overlay('route:army','route','A',(5,5),end=(15,5),points=((5,5),(15,5)),moving=True)
        result=Decoder(geometry).apply(Encoder().encode(replace(s,overlays=(o,))))
        self.assertEqual(result.overlays,(o,))

    def test_new_game_guard_preserves_projects_during_active_day(self):
        source=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
        node=next(n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='setup_game')
        projects=Construction();env=dict(TURN_RESOLUTION_ACTIVE=True,BUILDING_PROJECTS=projects)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),env)
        env['setup_game']();self.assertIs(env['BUILDING_PROJECTS'],projects)

if __name__=='__main__':unittest.main()
