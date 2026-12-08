import copy,json,unittest
from unittest.mock import patch
from core.army_identity import ArmyRegistry
from core.army_commands import split_army,merge_armies
from core.regiments import army_men,army_morale,format_men,regiment_counts
from core.movement import dispatch_army
from army_ui_fixture import army_ui_fixture


class RegimentTests(unittest.TestCase):
    def setUp(self):
        self.env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup)
        self.registry=self.env['ARMY_REGISTRY'];self.key=self.registry.primary_id('A')
    def test_split_merge_preserves_wounded_men_stats_and_regiment_ids(self):
        first=self.registry.records[self.key].regiments[0]
        first.update(men=137,morale=.61,fortitude=1.4)
        ids={r['regiment_id'] for r in self.registry.records[self.key].regiments}
        child=split_army(self.env['_movement_state'](),self.key,{'infantry':1},1)
        self.assertIs(self.registry.records[child].regiments[0],first)
        merge_armies(self.env['_movement_state'](),[self.key,child],1)
        record=self.registry.records[self.key]
        self.assertEqual(army_men(record),537);self.assertEqual(first['morale'],.61)
        self.assertEqual(first['fortitude'],1.4);self.assertEqual({r['regiment_id'] for r in record.regiments},ids)
    def test_strength_morale_and_fortitude_roundtrip(self):
        r=self.registry.records[self.key].regiments[0];r.update(men=99,morale=.3,fortitude=2.)
        self.registry.records[self.key].formation='skirmish'
        payload=self.registry.to_payload();restored=ArmyRegistry.from_payload(json.loads(json.dumps(payload)))
        self.assertEqual(restored.to_payload(),payload)
    def test_movement_lowers_morale_once_and_terrain_changes_cost(self):
        state=self.env['_movement_state']();state.terrain=lambda p:dict(movement_cost=1.6)
        self.assertTrue(dispatch_army(state,self.key,'B',owner=1,turn=1,unit_days=self.env['UNIT_MOVEMENT_DAYS'])[0])
        self.assertAlmostEqual(army_morale(self.registry.records[self.key]),.84)
        self.env['turn_number']=2;self.env['process_pending_movement_orders']()
        self.assertAlmostEqual(army_morale(self.registry.records[self.key]),.84)
    def test_corrupt_personnel_and_duplicate_regiment_ids_are_rejected(self):
        valid=self.registry.to_payload()
        for field,value in [('men',201),('men',-1),('morale',float('nan')),('morale',1.1),('fortitude',0)]:
            payload=copy.deepcopy(valid);payload['records'][self.key]['regiments'][0][field]=value
            with self.assertRaises(ValueError):ArmyRegistry.from_payload(payload)
        payload=copy.deepcopy(valid);rs=payload['records'][self.key]['regiments'];rs[1]['regiment_id']=rs[0]['regiment_id']
        with self.assertRaises(ValueError):ArmyRegistry.from_payload(payload)
    def test_thousands_display_and_actual_personnel(self):
        self.assertEqual(format_men(6400),'6,4k');self.assertEqual(format_men(200),'0,2k')
        self.assertEqual(format_men(137),'0,137k');self.assertEqual(format_men(1000),'1k')
        self.assertEqual(regiment_counts(self.registry.records[self.key].regiments)['infantry'],3)
    def test_formation_command_changes_stationary_armies_and_rejects_moving_armies(self):
        self.env['select_army'](self.key);self.assertTrue(self.env['set_army_formation']('column'))
        self.assertEqual(self.registry.records[self.key].formation,'column')
        self.env['move_army_by_id'](self.key,'B')
        self.assertFalse(self.env['set_army_formation']('wedge'))
    def test_full_and_partial_army_labels_use_actual_men_and_stable_stacking(self):
        env=self.env;canvas=env['canvas'];env['MAP_ZOOM']=.25
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda im:im.copy()):
            env['_draw_map_impl']()
            record=self.registry.records[self.key];record.regiments[0]['men']=137
            self.registry.project(env['TERRITORIES'],env['armies'],env['army_composition'],env['territory_controller'])
            env['_draw_map_impl']()
            def labels():return [canvas.items[i]['options']['text'] for i in canvas.find_withtag('army_A') if canvas.type(i)=='text']
            partial=labels();self.assertIn('0,537k',partial)
            self.assertTrue(any(c[0]=='lower' and c[1]=='army_A' for c in canvas.calls))
            env['_MAP_GLOBAL_RENDER_KEY']=None;env['_draw_map_impl']()
            self.assertEqual(labels(),partial)
