"""Neutral transit, demographic circles and border visibility regressions."""
import ast,copy,unittest
from pathlib import Path
from core.movement import dispatch_army,resolve_arrivals,entry_permission
from core.army_routes import find_route
from core.campaign_combat import CampaignCombat
from core.country_borders import CountryBorderLayer,shared_land_segments
from core.pie_chart import draw_pie
import test_foreign_movement as foreign
from test_movement import DAYS,composition
from test_province_refresh import FakeCanvas

class NeutralTransitTests(unittest.TestCase):
    def fixture(self,campaign=False,war=False):
        f=foreign.ForeignMovementTests();f.setUp();s=f.state
        s.neutral_owner=2;s.armies['B']=0;s.composition['B']=composition()
        s.registry.reconcile(s.territories,s.hosts,s.composition,[],1,s.armies)
        s.at_war=lambda a,b:war and a!=b
        if campaign:s.campaign=CampaignCombat()
        return s,f.key
    def arrive(self,s,key):
        ok,result=dispatch_army(s,key,'B',owner=1,turn=100,unit_days=DAYS)
        self.assertTrue(ok,result)
        return resolve_arrivals(s,turn=100+result['travel_days'],unit_days=DAYS,default_owner=1)
    def test_neutral_entry_requires_no_diplomatic_access(self):
        s,key=self.fixture();self.assertTrue(entry_permission(s,'B',1));self.assertEqual(find_route(s,'A','B',1),['A','B'])
    def test_neutral_water_remains_impassable(self):
        for kind in ('Sea Zone','Ocean'):
            s,key=self.fixture();s.territories['B']=(0,0,kind)
            before=copy.deepcopy(s.registry.to_payload());self.assertFalse(dispatch_army(s,key,'B',owner=1,turn=1,unit_days=DAYS)[0]);self.assertEqual(before,s.registry.to_payload())
    def test_both_arrival_services_keep_neutral_sovereignty_and_visiting_army(self):
        for campaign in (False,True):
            for war in (False,True):
                with self.subTest(campaign=campaign,war=war):
                    s,key=self.fixture(campaign,war);arrivals=self.arrive(s,key)
                    self.assertEqual(s.owners['B'],2);self.assertEqual(s.controllers['B'],2)
                    self.assertTrue(arrivals);self.assertTrue(all(a.captured_from is None for a in arrivals))
                    self.assertEqual(s.registry.records[key].status,'visiting');self.assertEqual(s.registry.records[key].province,'B');self.assertFalse(s.orders)
                    self.assertEqual(s.armies['B'],0)
                    self.assertTrue(dispatch_army(s,key,'A',owner=1,turn=150,unit_days=DAYS)[0])
    def test_departure_from_neutral_is_not_cancelled_by_host_diplomacy(self):
        s,key=self.fixture(True,True);self.arrive(s,key)
        ok,result=dispatch_army(s,key,'A',owner=1,turn=150,unit_days=DAYS);self.assertTrue(ok,result)
        resolve_arrivals(s,turn=151,unit_days=DAYS,default_owner=1)
        self.assertEqual(s.registry.records[key].status,'moving');self.assertEqual(len(s.orders),1)
        resolve_arrivals(s,turn=150+result['travel_days'],unit_days=DAYS,default_owner=1)
        self.assertEqual(s.registry.records[key].province,'A');self.assertFalse(s.orders)
    def test_neutral_intermediate_is_legal_even_when_rebels_use_neutral_tag(self):
        s,key=self.fixture(True,True)
        s.territories['D']=(0,0,'Europe');s.owners['D']=s.controllers['D']=1
        s.neighbors['B']=list(s.neighbors['B'])+['D'];s.neighbors['D']=['B']
        self.assertEqual(find_route(s,'A','D',1,safe=True),['A','B','D'])
    def test_neutral_fort_does_not_start_siege(self):
        s,key=self.fixture(True,True);s.fortified=lambda p:True;self.arrive(s,key)
        self.assertFalse(s.campaign.sieges);self.assertEqual(s.controllers['B'],2)
    def test_neutral_hostile_armies_still_fight_without_occupation(self):
        s,key=self.fixture(True,True)
        defender=s.registry.create_army(3,composition(1),'B',visiting=True)
        s.roll=lambda a,b:1;s.terrain=lambda p:{}
        self.arrive(s,key)
        self.assertIn('B',s.campaign.battles);self.assertEqual(s.controllers['B'],2)
        self.assertLess(sum(r['men'] for r in s.registry.records[defender].regiments),200)
    def test_instant_colonisation_has_no_remaining_engine_references(self):
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        self.assertNotIn('claim_neutral_location',source)

class PieTests(unittest.TestCase):
    class Canvas:
        def __init__(self):self.calls=[]
        def delete(self,*args):self.calls=[]
        def create_text(self,*args,**kw):self.calls.append(('text',args,kw))
        def create_polygon(self,*args,**kw):self.calls.append(('polygon',args,kw))
        def create_arc(self,*args,**kw):self.calls.append(('arc',args,kw))
        def create_oval(self,*args,**kw):self.calls.append(('oval',args,kw))
    def draw(self,weights):
        c=self.Canvas();draw_pie(c,weights,(0,0,100,100),'#000','#fff');return c.calls
    def test_single_category_draws_circle_for_any_positive_weight(self):
        for value in (1,100,.001,1e308):self.assertEqual(self.draw({'A':value})[0][0],'oval')
    def test_zero_categories_do_not_turn_a_full_circle_into_an_arc(self):self.assertEqual(self.draw({'A':0,'B':100})[0][0],'oval')
    def test_empty_and_invalid_weights_have_no_data(self):
        for weights in ({},{'A':0},{'A':-1},{'A':float('nan'),'B':float('inf'),'C':'bad'}):self.assertEqual(self.draw(weights)[0][0],'text')
    def test_multiple_categories_cover_complete_circle_and_large_weights(self):
        for weights in ({'A':3,'B':1},{'A':1e308,'B':1e308}):
            calls=self.draw(weights);self.assertEqual(calls[0][0],'oval');self.assertTrue(any(c[0]=='polygon' for c in calls));self.assertFalse(any(c[0]=='arc' for c in calls))
    def test_sidebar_delegates_to_same_drawer(self):
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8');tree=ast.parse(source)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_draw_demographic_pie')
        env=dict(draw_pie=draw_pie,BG='#000',MUTED='#fff');exec(compile(ast.Module(body=[node],type_ignores=[]),'sidebar','exec'),env)
        c=self.Canvas();env['_draw_demographic_pie'](c,{'Single':100});self.assertEqual(c.calls[0][0],'oval')

class BorderVisibilityTests(unittest.TestCase):
    def fixture(self):
        g={'A':[[[0,0],[10,0],[10,10],[0,10]]],'B':[[[10,0],[20,0],[20,10],[10,10]]]}
        return g,{p:(0,0,'Europe') for p in g},{'A':1,'B':2}
    def test_view_culling_includes_stroke_width(self):
        g,t,o=self.fixture();layer=CountryBorderLayer();c=FakeCanvas()
        layer.refresh(c,g,t,o,1,(0,0),view=(10.5,0,20,10));self.assertEqual(len(layer.items),1)
        layer.refresh(c,g,t,o,1,(0,0),view=(12,0,20,10));self.assertFalse(layer.items)
    def test_topology_keeps_short_real_borders_without_rounding_collapse(self):
        g,t,o=self.fixture();g['A']=[[[0,0],[.001,0],[.001,.004],[0,.004]]];g['B']=[[[.001,0],[1,0],[1,.004],[.001,.004]]]
        self.assertEqual(len(shared_land_segments(g,t)),1)
    def test_known_borders_are_above_fog_but_below_terra_incognita(self):
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8');tree=ast.parse(source)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_restore_map_overlay_order')
        class Canvas:
            def __init__(self):self.tags=[]
            def tag_raise(self,tag):self.tags.append(tag)
        c=Canvas();env=dict(canvas=c);exec(compile(ast.Module(body=[node],type_ignores=[]),'order','exec'),env);env['_restore_map_overlay_order']()
        self.assertLess(c.tags.index('fog_of_war'),c.tags.index('country_border'));self.assertLess(c.tags.index('country_border'),c.tags.index('terra_incognita'))


class PrivilegeIconTests(unittest.TestCase):
    def test_all_catalog_entries_have_distinct_real_icons(self):
        from core.nation_systems import RULES
        from PIL import Image
        root=Path(__file__).resolve().parents[1];contents=[]
        for catalog in RULES['estate_privileges'].values():
            for rule in catalog.values():
                path=root/rule['icon_asset'];contents.append(path.read_bytes())
                with Image.open(path) as image:
                    self.assertEqual(image.size,(32,32));self.assertEqual(image.mode,'RGBA');self.assertIsNotNone(image.getbbox())
        self.assertEqual(len(contents),8);self.assertEqual(len(set(contents)),8)
