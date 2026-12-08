import unittest
from core.movement_visuals import MovementCanvasLayer
from core.tactical_visuals import TacticalCanvasLayer,tactical_contacts
from core.marker_layout import layout_markers
from test_province_refresh import FakeCanvas
from core.army_identity import ArmyRegistry

class TacticalVisualTests(unittest.TestCase):
    def test_building_fort_refreshes_only_tactical_items_on_political_map(self):
        from army_ui_fixture import army_ui_fixture
        from unittest.mock import patch
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);canvas=env['canvas']
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda im:im.copy()):
            env['_draw_map_impl']();base=canvas.find_withtag('province_raster');full=env['_MAP_RENDER_STATS']['full_redraws']
            env['territory_economy']['A']={'buildings':['Fort']};env['_draw_map_impl']()
            self.assertEqual(env['_MAP_RENDER_STATS']['full_redraws'],full);self.assertEqual(canvas.find_withtag('province_raster'),base)
            fort=canvas.find_withtag('fort_marker');self.assertEqual(len(fort),2)
            env['turn_number']=2;env['_draw_map_impl']();self.assertEqual(canvas.find_withtag('fort_marker'),fort)
            env['territory_economy']['A']['buildings']=[];env['_draw_map_impl']()
            self.assertFalse(canvas.find_withtag('fort_marker'));self.assertEqual(canvas.find_withtag('province_raster'),base)
    def test_hostile_transit_is_red_and_nonhostile_foreign_transit_grey(self):
        canvas=FakeCanvas();layer=MovementCanvasLayer();order=dict(army_id='army-000001',owner=2,source='A',target='B',amount=3,departure_turn=0,arrival_turn=10)
        args=(canvas,[order],lambda p:(0,0) if p=='A' else (100,0),1,1,(0,0),['#888','#00f','#0f0'],{'A':2,'B':1},{'B':2},1)
        layer.refresh(*args,at_war=lambda a,b:a!=b);entry=layer.entries['army-000001'];ids=entry['ids'].copy()
        self.assertEqual(canvas.items[ids['marker']]['options']['fill'],'#ef4444')
        self.assertEqual(canvas.items[ids['line']]['options']['fill'],'#ef4444')
        layer.refresh(*args,at_war=lambda a,b:False)
        self.assertEqual(entry['ids'],ids);self.assertEqual(canvas.items[ids['marker']]['options']['fill'],'#9ca3af')
        self.assertEqual(canvas.items[ids['line']]['options']['fill'],'#9ca3af')
        order['owner']=1;layer.refresh(*args,at_war=lambda a,b:False)
        self.assertEqual(canvas.items[ids['marker']]['options']['fill'],'#20d65a')
        self.assertEqual(canvas.items[ids['line']]['options']['fill'],'#20d65a')
        order['owner']=2;photo=object()
        layer.refresh(*args,at_war=lambda a,b:False,is_allied=lambda a,b:True,flag_photos={2:photo})
        self.assertEqual(entry['ids'],ids)
        self.assertEqual(canvas.items[ids['marker']]['options']['fill'],'#20d65a')
        self.assertIs(canvas.items[ids['flag']]['options']['image'],photo)
        self.assertFalse(any(item['kind']=='text' for item in canvas.items.values()))
    def test_forts_battles_and_predictions_are_independent_persistent_items(self):
        canvas=FakeCanvas();layer=TacticalCanvasLayer();center=lambda p:(40,40)
        layer.refresh(canvas,{'A'},{'A'},{'B'},center,1,(0,0));fort=layer.entries[('fort','A')]['ids']
        layer.refresh(canvas,{'A'},set(),set(),center,1,(0,0))
        self.assertEqual(layer.entries[('fort','A')]['ids'],fort)
        self.assertFalse(canvas.find_withtag('battle_marker'));self.assertFalse(canvas.find_withtag('expected_battle_marker'))
        self.assertEqual(len(canvas.find_withtag('fort_marker')),2)
    def test_current_and_expected_battles_require_two_hostile_armies(self):
        registry=ArmyRegistry();a=registry.create_army(1,{'infantry':3},'A');b=registry.create_army(2,{'infantry':3},'B')
        orders=[dict(army_id=a,owner=1,target='B')]
        self.assertEqual(tactical_contacts(registry,orders,lambda a,b:a!=b),(set(),{'B'}))
        registry.depart('A','B',1,registry.records[a].composition,True,army_id=a);orders[0]['status']='engaged'
        self.assertEqual(tactical_contacts(registry,orders,lambda a,b:a!=b),({'B'},set()))
        self.assertEqual(tactical_contacts(registry,orders,lambda a,b:False),(set(),set()))
    def test_layout_displaces_overlaps_and_collapses_multiple_armies(self):
        centers={'A':(10,10),'B':(12,10)}
        anchors,collapsed=layout_markers({'A':1,'B':3},centers.__getitem__,1)
        self.assertNotEqual(anchors['A'],anchors['B']);self.assertIn('B',collapsed)
        self.assertEqual(layout_markers({'A':1,'B':3},centers.__getitem__,1),(anchors,collapsed))
