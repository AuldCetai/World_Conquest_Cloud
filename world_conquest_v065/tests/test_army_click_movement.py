import unittest
from types import SimpleNamespace
from army_ui_fixture import army_ui_fixture


class ArmyClickMovementTests(unittest.TestCase):
    def setUp(self):
        self.env,tmp,self.messages=army_ui_fixture();self.addCleanup(tmp.cleanup)
        self.registry=self.env['ARMY_REGISTRY'];self.key=self.registry.primary_id('A')
        self.env['select_army'](self.key)
    def click(self,province):
        self.env['order_selected_army_to'](province)
    def test_exact_army_moves_with_id_and_selection_until_separate_arrival(self):
        other=self.registry.create_army(1,{'cavalry':1},'A')
        self.registry.project(self.env['TERRITORIES'],self.env['armies'],self.env['army_composition'],self.env['territory_owner'])
        self.env['fortified_this_turn']=True
        self.click('B')
        order=self.env['pending_movement_orders'][0]
        self.assertEqual(order['army_id'],self.key);self.assertEqual(order['travel_days'],10)
        self.assertEqual(self.registry.stationed['A'],[other])
        self.assertEqual(self.env['ARMY_SELECTION'].ids,[self.key])
        self.env['turn_number']=order['arrival_turn'];self.env['process_pending_movement_orders']()
        self.assertEqual(self.registry.records[self.key].status,'stationed')
        self.assertEqual(len(self.registry.stationed['B']),2)
        self.assertEqual(self.env['armies']['B'],5)
    def test_hostile_and_nonadjacent_targets_never_start_combat_or_move(self):
        self.env['territory_controller']['B']=2
        self.click('B');self.click('A')
        self.assertFalse(self.env['pending_movement_orders'])
        self.assertEqual(self.registry.records[self.key].province,'A')
        self.assertEqual(self.env['ARMY_SELECTION'].ids,[self.key])
        self.assertTrue(self.messages)
    def test_moving_and_multi_selection_cannot_dispatch(self):
        self.click('B');self.click('A')
        self.assertEqual(len(self.env['pending_movement_orders']),1)
        self.env['ARMY_SELECTION'].ids.append(self.registry.primary_id('B'))
        self.click('A');self.assertEqual(len(self.env['pending_movement_orders']),1)
    def test_destination_preview_uses_slowest_unit(self):
        label=SimpleNamespace(configure=lambda **opts:setattr(label,'text',opts['text']))
        self.env['army_details_label']=label
        self.registry.records[self.key].composition['artillery']=1
        self.env['_refresh_army_selection']()
        self.assertIn('15 days',label.text);self.assertIn('B',label.text)
