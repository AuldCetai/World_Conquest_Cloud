import unittest
from types import SimpleNamespace
from unittest.mock import patch
from army_ui_fixture import army_ui_fixture


class MapCommandTests(unittest.TestCase):
    def setUp(self):
        self.env,tmp,self.messages=army_ui_fixture();self.addCleanup(tmp.cleanup)
        self.env['canvas'].configure=lambda **options:None
        self.key=self.env['ARMY_REGISTRY'].primary_id('A')
        self.env['select_army'](self.key)
    def event(self,province,state=0):return SimpleNamespace(x=119,y=89,province=province,state=state)
    def test_inspecting_preserves_army_selection_and_does_not_order_movement(self):
        self.env['on_map_click'](self.event('B'))
        self.assertEqual(self.env['inspected_territory'],'B')
        self.assertEqual(self.env['ARMY_SELECTION'].ids,[self.key])
        self.assertFalse(self.env['pending_movement_orders'])
    def test_right_click_moves_and_shift_right_click_opens_diplomacy(self):
        opened=[];self.env['open_territory_diplomacy']=opened.append
        self.env['on_map_right_release'](self.event('B',1))
        self.assertEqual(opened,['B']);self.assertFalse(self.env['pending_movement_orders'])
        self.env['on_map_right_release'](self.event('B'))
        self.assertEqual(self.env['pending_movement_orders'][0]['army_id'],self.key)
    def test_departure_removes_source_plaque_and_keeps_base_ids(self):
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            self.env['_draw_map_impl']();canvas=self.env['canvas']
            base=canvas.find_withtag('province_raster')
            self.env['order_selected_army_to']('B');self.env['_draw_map_impl']()
            self.assertFalse(canvas.find_withtag(f'stationed_army_{self.key}'))
            self.assertFalse(canvas.find_withtag('army_A'))
            self.assertTrue(canvas.find_withtag('moving_army_marker'))
            self.assertEqual(canvas.find_withtag('province_raster'),base)
    def test_right_drag_pans_without_issuing_an_army_order(self):
        draws=[];self.env['draw_map']=lambda:draws.append(True)
        self.env['_RIGHT_CLICK_ORIGIN']=(0,0)
        self.env['on_map_right_release'](self.event('B'))
        self.assertEqual(draws,[True]);self.assertFalse(self.env['pending_movement_orders'])
