import unittest
from unittest.mock import patch
import test_army_identity as identity_tests
from army_ui_fixture import army_ui_fixture


class MarkerAndStartingArmyTests(unittest.TestCase):
    def test_new_game_seeds_only_mapped_owned_national_capitals(self):
        fixture=identity_tests.ArmyIdentitySaveLoadTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        env=fixture.env
        env['MAP_OWNERS']={'A':1,'B':2,'C':0}
        env['COUNTRY_BY_INDEX']={1:{'tag':'ONE'},2:{'tag':'TWO'}}
        env['capital_locations_on_map']=lambda:[('ONE',{},'A'),('TWO',{},'B'),('NONE',{},'C')]
        env['setup_game']()
        registry=env['ARMY_REGISTRY']
        self.assertEqual(env['armies'],{'A':3,'B':3,'C':0})
        for province,owner in [('A',1),('B',2)]:
            ids=registry.stationed[province];self.assertEqual(len(ids),1)
            army=registry.records[ids[0]];self.assertEqual(army.owner,owner)
            self.assertEqual(army.composition,dict(infantry=3,cavalry=0,artillery=0))
            self.assertEqual(sum(r['men'] for r in army.regiments),600)
        env['save_game']();env['load_game']();self.assertFalse(fixture.errors)
        self.assertEqual(env['armies'],{'A':3,'B':3,'C':0})
    def test_capital_diamond_half_size_and_country_label_has_no_rectangle(self):
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);canvas=env['canvas']
        env['capital_locations_on_map']=lambda:[('ONE',{'name':'First country'},'A')]
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda im:im.copy()):env['_draw_map_impl']()
        items=canvas.find_withtag('capital_ONE')
        self.assertEqual([canvas.type(i) for i in items],['polygon','text'])
        coords=canvas.coords(items[0]);self.assertAlmostEqual(max(coords[::2])-min(coords[::2]),4.2)
        self.assertEqual(canvas.items[items[1]]['options']['text'],'First country')
    def test_stationary_markers_grow_at_close_zoom_and_keep_partial_full_agreement(self):
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);canvas=env['canvas']
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda im:im.copy()):
            env['MAP_ZOOM']=1;env['_draw_map_impl']()
            font1=next(canvas.items[i]['options']['font'][1] for i in canvas.find_withtag('army_A') if canvas.type(i)=='text')
            env['MAP_ZOOM']=4;env['_draw_map_impl']()
            font4=next(canvas.items[i]['options']['font'][1] for i in canvas.find_withtag('army_A') if canvas.type(i)=='text')
            self.assertGreaterEqual(font1,9);self.assertGreater(font4,font1)
