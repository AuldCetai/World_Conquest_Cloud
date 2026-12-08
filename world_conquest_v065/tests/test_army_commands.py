import unittest
from types import SimpleNamespace
from army_ui_fixture import army_ui_fixture
from core.army_commands import merge_armies, split_army, command_availability


class ArmyCommandTests(unittest.TestCase):
    def setUp(self):
        self.env,tmp,self.messages=army_ui_fixture();self.addCleanup(tmp.cleanup)
        self.env['messagebox']=SimpleNamespace(showwarning=lambda *a,**k:None)
        self.registry=self.env['ARMY_REGISTRY'];self.first=self.registry.primary_id('A')
    def test_actual_split_merge_callbacks_conserve_totals_and_identity(self):
        self.env['select_army'](self.first)
        self.assertTrue(self.env['split_selected_army']({'infantry':1}))
        child=self.env['ARMY_SELECTION'].ids[1]
        self.assertEqual(self.registry.records[child].parent_id,self.first)
        self.assertEqual(self.env['armies']['A'],3)
        self.assertEqual(self.registry.records[self.first].composition['infantry'],2)
        self.assertTrue(self.env['merge_selected_armies']())
        self.assertEqual(self.env['ARMY_SELECTION'].ids,[self.first])
        self.assertEqual(self.registry.resolve_id(child),self.first)
        self.assertEqual(self.registry.records[self.first].composition['infantry'],3)
    def test_invalid_split_is_atomic(self):
        for picked in ({},{'infantry':3},{'infantry':4},{'infantry':-1},{'infantry':True},{'boats':1}):
            before=self.registry.to_payload()
            with self.assertRaises(ValueError):split_army(self.env['_movement_state'](),self.first,picked,1)
            self.assertEqual(self.registry.to_payload(),before)
    def test_merge_rejects_different_locations_owners_and_duplicate_ids(self):
        second=self.registry.primary_id('B')
        for ids in ([self.first,second],[self.first,self.first]):
            before=self.registry.to_payload()
            with self.assertRaises(ValueError):merge_armies(self.env['_movement_state'](),ids,1)
            self.assertEqual(self.registry.to_payload(),before)
        self.env['territory_controller']['A']=2
        self.assertEqual(command_availability(self.env['_movement_state'](),[self.first],1),(False,False))
    def test_split_preserves_each_unit_type(self):
        record=self.registry.records[self.first];record.composition.update(infantry=2,cavalry=2,artillery=2)
        self.registry.project(self.env['TERRITORIES'],self.env['armies'],self.env['army_composition'],self.env['territory_owner'])
        child=split_army(self.env['_movement_state'](),self.first,dict(infantry=1,cavalry=1,artillery=1),1)
        self.assertEqual(record.composition,self.registry.records[child].composition)
        self.assertEqual(self.env['armies']['A'],6)

