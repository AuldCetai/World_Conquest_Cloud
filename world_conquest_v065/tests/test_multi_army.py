import copy,json,unittest
from unittest.mock import patch
from core.army_identity import ArmyRegistry
from core.movement import dispatch_army,dispatch_stack,resolve_arrivals
import test_army_identity as legacy
from test_movement import composition,DAYS
from renderer_fixture import renderer_fixture
from test_province_refresh import FakeCanvas


def multi():
    current=legacy.identified_state()
    first=current.registry.primary_id('A')
    second=current.registry.create_army(1,composition(2),'A',name='Reserve')
    current.registry.project(current.territories,current.armies,current.composition,current.owners)
    return current,first,second


class MultiArmyTests(unittest.TestCase):
    def test_colocated_records_remain_distinct_and_project_exact_totals(self):
        current,first,second=multi()
        self.assertEqual(current.registry.stationed['A'],[first,second])
        self.assertEqual(current.armies['A'],9)
        for _ in range(3): legacy.reconcile(current)
        self.assertEqual(current.registry.stationed['A'],[first,second])
        self.assertEqual(current.registry.records[second].name,'Reserve')
        self.assertEqual(current.registry.records[first].composition,composition(4,2,1))

    def test_entity_edits_project_without_reimporting_old_aggregate(self):
        current,first,second=multi()
        current.registry.records[second].composition['infantry']+=3
        legacy.reconcile(current)
        self.assertEqual(current.armies['A'],12)
        self.assertEqual(current.registry.records[second].composition,composition(5))

    def test_legacy_gain_and_loss_are_applied_once_without_collapsing_groups(self):
        current,first,second=multi()
        current.composition['A']['infantry']+=1;current.armies['A']+=1;legacy.reconcile(current)
        self.assertEqual(current.registry.records[first].composition['infantry'],5)
        self.assertEqual(current.registry.records[second].composition['infantry'],2)
        current.composition['A']['infantry']-=6;current.armies['A']-=6;legacy.reconcile(current)
        self.assertEqual(current.registry.records[first].composition['infantry'],0)
        self.assertEqual(current.registry.records[second].composition['infantry'],1)
        legacy.reconcile(current)
        self.assertEqual(current.armies['A'],4)
        self.assertEqual(current.registry.stationed['A'],[first,second])

    def test_missing_derived_composition_is_repaired_from_entities(self):
        current,first,second=multi();current.composition.pop('A');legacy.reconcile(current)
        self.assertEqual(current.armies['A'],9)
        self.assertEqual(current.composition['A'],composition(6,2,1))

    def test_specific_army_dispatch_keeps_other_army_stationed(self):
        current,first,second=multi()
        ok,result=dispatch_army(current,second,'B',owner=1,turn=100,unit_days=DAYS)
        self.assertTrue(ok);self.assertEqual(result['travel_days'],10)
        self.assertEqual(current.registry.stationed['A'],[first])
        self.assertEqual(current.orders[0]['army_id'],second)
        self.assertEqual(current.armies['A'],7)
        self.assertEqual(current.registry.records[second].composition,composition(2))

    def test_ambiguous_province_dispatch_is_rejected_without_unit_loss(self):
        current,first,second=multi();before=current.registry.to_payload()
        ok,message=dispatch_stack(current,'A','B',3,owner=1,turn=100,unit_days=DAYS)
        self.assertFalse(ok);self.assertIn('specific army',message)
        self.assertEqual(current.registry.to_payload(),before)
        self.assertFalse(current.orders);self.assertEqual(current.armies['A'],9)

    def test_arrival_keeps_every_destination_army_independent(self):
        current,first,second=multi();origin=current.registry.primary_id('B')
        dispatch_army(current,origin,'A',owner=1,turn=100,unit_days=DAYS)
        resolve_arrivals(current,turn=110,unit_days=DAYS,default_owner=1)
        self.assertEqual(current.registry.stationed['A'],[first,origin,second])
        self.assertEqual(current.registry.records[first].composition,composition(4,2,1))
        self.assertEqual(current.registry.records[second].composition,composition(2))
        self.assertEqual(current.armies['A'],11)

    def test_backend_can_land_separately_for_future_explicit_merge_ui(self):
        current,first,second=multi();origin=current.registry.primary_id('B')
        current.registry.depart('B','A',1,composition(2),True,army_id=origin)
        current.registry.land(origin,'A',1,merge=False)
        current.registry.project(current.territories,current.armies,current.composition,current.owners)
        self.assertEqual(current.registry.stationed['A'],[first,origin,second])
        self.assertEqual(current.armies['A'],11)

    def test_schema_two_roundtrip_preserves_colocated_ids_and_names(self):
        current,first,second=multi();payload=json.loads(json.dumps(current.registry.to_payload()))
        self.assertEqual(payload['schema_version'],4)
        restored=ArmyRegistry.from_payload(payload)
        self.assertEqual(restored.stationed['A'],[first,second])
        restored.reconcile(current.territories,current.owners,current.composition,current.orders,1,armies=current.armies)
        self.assertEqual(restored.to_payload(),current.registry.to_payload())


    def test_invalid_entity_input_cannot_allocate_or_mutate(self):
        current,first,second=multi();before=current.registry.to_payload()
        for counts in (composition(),{'infantry':-1},{'infantry':True},{'unknown':1}):
            with self.assertRaises(ValueError):current.registry.create_army(1,counts,'A')
        self.assertEqual(current.registry.to_payload(),before)

    def test_owner_change_retires_all_previous_owner_identities(self):
        current,first,second=multi();current.owners['A']=2;legacy.reconcile(current)
        self.assertEqual(current.registry.records[first].status,'disbanded')
        self.assertEqual(current.registry.records[second].status,'disbanded')
        self.assertEqual(len(current.registry.stationed['A']),1)
        self.assertEqual(current.armies['A'],9)

    def test_identity_only_change_refreshes_plaque_tags_without_map_redraw(self):
        current,first,second=multi();canvas=FakeCanvas();env,tmp=renderer_fixture(canvas);self.addCleanup(tmp.cleanup)
        env['ARMY_REGISTRY']=current.registry;env['armies'].update(A=9,B=2)
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']();base=canvas.find_withtag('province_raster')
            current.registry.records[first].composition['infantry']-=1
            third=current.registry.create_army(1,composition(1),'A')
            current.registry.project(current.territories,env['armies'],current.composition,current.owners)
            env['_draw_map_impl']()
            self.assertEqual(base,canvas.find_withtag('province_raster'))
            self.assertTrue(canvas.find_withtag(f'army_id_{third}'))
            self.assertEqual(env['_MAP_RENDER_STATS']['full_redraws'],1)

    def test_projection_rejects_wrong_owner_before_changing_legacy_views(self):
        registry=ArmyRegistry();registry.create_army(2,composition(1),'A')
        counts={'A':5};views={'A':composition(5)}
        with self.assertRaises(ValueError):registry.project({'A':{}},counts,views,{'A':1})
        self.assertEqual(counts,{'A':5});self.assertEqual(views,{'A':composition(5)})
        compatible=ArmyRegistry();compatible.create_army(1,composition(1),'A')
        compatible.project({'A':{}},{},{})
        compatible.create_army(1,composition(1),'A')
        self.assertEqual(len(compatible.stationed['A']),2)


class MultiArmyFileTests(unittest.TestCase):
    def setUp(self):
        self.fixture=legacy.ArmyIdentitySaveLoadTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups);self.env=self.fixture.env
    def prepare(self):
        self.env['ensure_military_state']();registry=self.env['ARMY_REGISTRY']
        extra=registry.create_army(1,composition(2),'A',name='Reserve')
        registry.project(self.env['TERRITORIES'],self.env['armies'],self.env['army_composition'],self.env['territory_owner'])
        return extra
    def test_actual_save_load_keeps_two_armies_and_typed_references(self):
        self.prepare();before=copy.deepcopy(self.env['ARMY_REGISTRY'].to_payload())
        self.env['save_game']();self.env['load_game']();self.assertFalse(self.fixture.errors)
        self.assertEqual(self.env['ARMY_REGISTRY'].to_payload(),before)
        self.assertEqual(len(self.env['ARMY_REGISTRY'].stationed['A']),2)
        self.assertIs(self.env['GAME_STATE'].army_registry,self.env['ARMY_REGISTRY'])
        self.assertEqual(self.env['armies']['A'],9)
    def test_schema_two_aggregate_mismatch_rejected_before_live_replacement(self):
        self.prepare();self.env['save_game']();before=self.env['ARMY_REGISTRY']
        saved=json.loads(self.fixture.path.read_text());saved['armies']['A']+=1
        self.fixture.path.write_text(json.dumps(saved));self.env['load_game']()
        self.assertEqual(len(self.fixture.errors),1)
        self.assertIs(self.env['ARMY_REGISTRY'],before)
    def test_actual_id_dispatch_uses_exact_army(self):
        extra=self.prepare();ok,result=self.env['move_army_by_id'](extra,'B')
        self.assertTrue(ok);self.assertEqual(result['travel_days'],10)
        self.assertEqual(self.env['pending_movement_orders'][0]['army_id'],extra)
        self.assertEqual(self.env['armies']['A'],7)
        self.env['turn_number']=110;self.env['process_pending_movement_orders']()
        self.assertFalse(self.env['pending_movement_orders']);self.assertEqual(self.env['armies']['B'],4)
