import unittest
from unittest.mock import patch
from types import SimpleNamespace
from core.army_commands import ArmySelection,merge_armies
from core.movement import dispatch_army,resolve_arrivals
import test_army_identity as identities
from test_movement import DAYS
from army_ui_fixture import army_ui_fixture

class ArmySelectionTests(unittest.TestCase):
    def test_select_toggle_and_foreign_rejection(self):
        state=identities.identified_state();selection=ArmySelection()
        a=state.registry.primary_id('A');b=state.registry.primary_id('B')
        self.assertTrue(selection.select(state.registry,a,1))
        selection.select(state.registry,b,1,add=True);self.assertEqual(selection.ids,[a,b])
        selection.select(state.registry,a,1,add=True);self.assertEqual(selection.ids,[b])
        self.assertFalse(selection.select(state.registry,a,2));self.assertEqual(selection.ids,[b])
    def test_merge_alias_and_destruction_reconcile(self):
        state=identities.identified_state();selection=ArmySelection();a=state.registry.primary_id('A')
        selection.select(state.registry,a,1)
        dispatch_army(state,a,'B',owner=1,turn=0,unit_days=DAYS)
        resolve_arrivals(state,turn=15,unit_days=DAYS,default_owner=1)
        merge_armies(state,list(reversed(state.registry.stationed['B'])),1)
        selection.reconcile(state.registry,1);self.assertEqual(selection.primary,state.registry.primary_id('B'))
        state.armies['B']=0;state.composition['B']=dict(infantry=0,cavalry=0,artillery=0)
        identities.reconcile(state);selection.reconcile(state.registry,1);self.assertFalse(selection.ids)
    def test_moving_army_remains_selectable(self):
        state=identities.identified_state();a=state.registry.primary_id('A')
        dispatch_army(state,a,'B',owner=1,turn=0,unit_days=DAYS)
        selection=ArmySelection();self.assertTrue(selection.select(state.registry,a,1))
        self.assertEqual(selection.primary,a)

class ArmySelectionControllerTests(unittest.TestCase):
    def setUp(self):
        self.env,tmp,self.messages=army_ui_fixture();self.addCleanup(tmp.cleanup)
        self.photos=patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy());self.photos.start();self.addCleanup(self.photos.stop)
        self.env['_draw_map_impl']()
    def test_marker_hit_precedes_province_action_without_base_redraw(self):
        canvas=self.env['canvas'];key=self.env['ARMY_REGISTRY'].primary_id('A')
        box=canvas.bbox(*canvas.find_withtag(f'stationed_army_{key}'))
        base=canvas.find_withtag('province_raster')
        self.env['on_map_click'](SimpleNamespace(x=(box[0]+box[2])/2,y=(box[1]+box[3])/2,state=0,province='B'))
        self.assertEqual(self.env['selected_army_id'],key)
        self.assertEqual(base,canvas.find_withtag('province_raster'))
        self.assertTrue(canvas.find_withtag('selected_army_highlight'))
    def test_escape_clears_only_army_selection(self):
        key=self.env['ARMY_REGISTRY'].primary_id('A');self.env['select_army'](key)
        self.env['clear_army_selection']()
        self.assertFalse(self.env['ARMY_SELECTION'].ids)
        self.assertFalse(self.env['canvas'].find_withtag('selected_army_highlight'))
    def test_colocated_armies_share_expandable_stack_location(self):
        registry=self.env['ARMY_REGISTRY'];first=registry.primary_id('A')
        second=registry.create_army(1,dict(infantry=2),'A')
        registry.project(self.env['TERRITORIES'],self.env['armies'],self.env['army_composition'],self.env['territory_owner'])
        self.env['_draw_map_impl']();canvas=self.env['canvas']
        self.assertEqual(canvas.bbox(*canvas.find_withtag(f'stationed_army_{first}')),
                            canvas.bbox(*canvas.find_withtag(f'stationed_army_{second}')))
    def test_stack_badge_caps_rendered_plaques_and_keeps_all_id_tags(self):
        registry=self.env['ARMY_REGISTRY']
        for _ in range(8):registry.create_army(1,dict(infantry=1),'A')
        registry.project(self.env['TERRITORIES'],self.env['armies'],self.env['army_composition'],self.env['territory_owner'])
        self.env['_draw_map_impl']();canvas=self.env['canvas']
        self.assertEqual(len(canvas.find_withtag('army_stack')),2)
        for key in registry.stationed['A']:self.assertTrue(canvas.find_withtag(f'army_id_{key}'))
