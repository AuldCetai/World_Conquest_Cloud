import unittest
from core.movement_visuals import MovementCanvasLayer
from test_province_refresh import FakeCanvas
from renderer_fixture import renderer_fixture
from unittest.mock import patch

class MovementVisualTests(unittest.TestCase):
    def setUp(self):
        self.canvas=FakeCanvas(); self.layer=MovementCanvasLayer()
        self.orders=[dict(army_id='army-000001',source='A',target='B',owner=1,amount=3,
                          departure_turn=10,arrival_turn=20)]
    def refresh(self,turn=10,visible=True,view=None):
        return self.layer.refresh(self.canvas,self.orders,lambda name:{'A':(0,0),'B':(100,0)}[name],
            turn,1,(0,0),['#888888','#ff0000'],{'A':1,'B':1},{},1,visible=visible,view=view)
    def test_daily_progress_keeps_all_ids_and_updates_eta(self):
        self.refresh(); ids=self.layer.entries['army-000001']['ids'].copy()
        self.refresh(15)
        self.assertEqual(ids,self.layer.entries['army-000001']['ids'])
        self.assertEqual(self.canvas.coords(ids['marker']),(36, -14, 64, 14))
        self.assertEqual(self.canvas.type(ids['flag']),'image')
        self.assertFalse(any(data['kind']=='text' for data in self.canvas.items.values()))
    def test_unchanged_refresh_makes_no_canvas_calls(self):
        self.refresh(); self.canvas.calls.clear(); self.refresh()
        self.assertFalse(self.canvas.calls)
    def test_two_armies_on_one_route_have_distinct_offset_markers(self):
        self.orders.append(dict(self.orders[0],army_id='army-000002'))
        self.refresh(15)
        first,second=[entry['ids']['marker'] for entry in self.layer.entries.values()]
        self.assertNotEqual(self.canvas.coords(first),self.canvas.coords(second))
    def test_completion_removes_only_departed_army_items(self):
        self.orders.append(dict(self.orders[0],army_id='army-000002'));self.refresh()
        retained=self.layer.entries['army-000002']['ids'].copy()
        self.orders.pop(0);self.refresh()
        self.assertEqual(retained,self.layer.entries['army-000002']['ids'])
        self.assertEqual(len(self.canvas.items),3)
    def test_blocked_label_and_marker_remain_at_endpoint(self):
        self.orders[0]['status']='blocked';self.refresh(30)
        entry=self.layer.entries['army-000001']
        self.assertEqual(entry['display']['marker'],(86,-14,114,14))
    def test_closer_zoom_grows_existing_marker_and_label_without_recreating_ids(self):
        self.refresh();entry=self.layer.entries['army-000001'];ids=entry['ids'].copy()
        self.layer.refresh(self.canvas,self.orders,lambda name:{'A':(0,0),'B':(100,0)}[name],
            10,4,(0,0),['#888888','#ff0000'],{'A':1,'B':1},{},1)
        self.assertEqual(entry['ids'],ids)
        self.assertEqual(self.canvas.coords(ids['marker']),(-28,-28,28,28))
        self.assertEqual(self.canvas.type(ids['flag']),'image')
    def test_hiding_armies_cleans_layer(self):
        self.refresh();self.refresh(visible=False)
        self.assertFalse(self.layer.entries);self.assertFalse(self.canvas.items)
        original=[dict(o) for o in self.orders]
        self.refresh(view=(500,500,600,600));self.assertFalse(self.layer.entries)
        self.refresh(view=(-20,-20,120,20));self.assertTrue(self.layer.entries);self.assertEqual(self.orders,original)
    def test_turn_progress_in_main_does_not_rebuild_province_or_border_items(self):
        env,tmp=renderer_fixture(self.canvas);self.addCleanup(tmp.cleanup)
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']()
            base=self.canvas.find_withtag('province_raster');border=self.canvas.find_withtag('province_raster_borders')
            env['pending_movement_orders']=self.orders
            env['turn_number']=10;env['_draw_map_impl']()
            marker=self.canvas.find_withtag('moving_army_marker')
            env['turn_number']=15;env['_draw_map_impl']()
            self.assertEqual(base,self.canvas.find_withtag('province_raster'))
            self.assertEqual(border,self.canvas.find_withtag('province_raster_borders'))
            self.assertEqual(marker,self.canvas.find_withtag('moving_army_marker'))
            self.assertEqual(env['_MAP_RENDER_STATS']['full_redraws'],1)
