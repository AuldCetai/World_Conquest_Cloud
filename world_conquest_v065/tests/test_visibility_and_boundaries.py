"""Focused developer visibility and shared-curves/water-border regressions."""
import copy,json,unittest
from dataclasses import replace
from core.developer_visibility import presentation_intelligence,RevealedIntelligence
from core.intelligence import Intelligence
from renderer_next.adapter import game_snapshot
from renderer_next.contracts import Province,MapGeometry,Snapshot,Appearance
from renderer_next.geometry import prepare
from renderer_next.gl_backend import Palette
from test_renderer_visibility import game_fixture
from tools.naturalize_boundaries import naturalize

class VisibilityTests(unittest.TestCase):
    def test_reveal_and_restore_do_not_pollute_exploration_or_saved_observations(self):
        geometry,g,own,foreign=game_fixture();base=g['INTELLIGENCE'];before=copy.deepcopy(base.to_payload())
        g['INTELLIGENCE']=presentation_intelligence(base,g['TERRITORIES'],True)
        g['map_observed_owner']=lambda p:g['INTELLIGENCE'].displayed_owner(p,g['territory_owner'])
        g['map_observed_controller']=lambda p,owner:g['INTELLIGENCE'].displayed_controller(p,g['territory_controller'],g['territory_owner'])
        g['army_is_visible']=lambda key:g['INTELLIGENCE'].army_visible(g['ARMY_REGISTRY'].records[key],0,{},lambda a,b:False,{})
        revealed=game_snapshot(g,'r1',1)
        self.assertEqual(set(revealed.visibility.values()),{2})
        self.assertTrue(any(foreign.army_id in o.army_ids for o in revealed.overlays))
        self.assertEqual(revealed.appearances['B'].owner,'RED')
        self.assertEqual(g['INTELLIGENCE'].to_payload(),before)
        g['INTELLIGENCE']=presentation_intelligence(g['INTELLIGENCE'],g['TERRITORIES'],False)
        self.assertIs(g['INTELLIGENCE'],base)
        hidden=game_snapshot(g,'r1',2)
        self.assertEqual(hidden.visibility['Sea'],0);self.assertEqual(hidden.appearances['B'].owner,'BLUE')
        self.assertFalse(any(foreign.army_id in o.army_ids for o in hidden.overlays))
        self.assertEqual(base.to_payload(),before)

    def test_legitimate_sight_continues_advancing_under_developer_view(self):
        base=Intelligence();base.initialized=True;base.known={'A'}
        territories={'A':(0,0,'Land'),'B':(1,0,'Land'),'C':(2,0,'Land')}
        wrapper=presentation_intelligence(base,territories,True)
        args=(0,territories,{'A':['B'],'B':['A','C'],'C':['B']},{'A':0,'B':1,'C':1},{},[],lambda a,b:False,{})
        wrapper.update(*args,terra_incognita=True)
        self.assertEqual(base.visible,{'A','B'});self.assertNotIn('C',base.known)
        self.assertEqual(wrapper.visible,set(territories))
        self.assertIs(presentation_intelligence(wrapper,territories,True),wrapper)
        replacement=dict(territories)
        self.assertIsNot(presentation_intelligence(wrapper,replacement,True),wrapper)

class BoundaryTests(unittest.TestCase):
    def fixture(self):
        # Two land provinces above two water locations, including a filled-part
        # decomposition cut inside C that must never become a visible border.
        rings={'A':[[[0,0],[40,0],[40,40],[0,40]]], 'B':[[[40,0],[80,0],[80,40],[40,40]]],
               'C':[[[0,40],[40,40],[40,60],[0,60]],[[0,60],[40,60],[40,80],[0,80]]],
               'D':[[[40,40],[80,40],[80,80],[40,80]]]}
        t={p:(20 if p in ('A','C') else 60,20 if p in ('A','B') else 60,'Land' if p in ('A','B') else 'Sea Zone') for p in rings}
        return rings,t

    def test_curves_are_shared_coasts_and_coverage_are_fixed(self):
        from tools.australia_testing import geometry_tools
        Polygon,_,union=geometry_tools();rings,t=self.fixture();curved,report=naturalize(rings,t)
        self.assertGreater(report['land_curves'],0);self.assertGreater(report['water_curves'],0)
        shape=lambda p:union([Polygon(r) for r in curved[p]])
        self.assertLess(shape('A').intersection(shape('B')).area,1e-7)
        self.assertLess(shape('C').intersection(shape('D')).area,1e-7)
        self.assertAlmostEqual(union([shape(p) for p in rings]).area,6400.,places=5)
        self.assertEqual(report['coast_hausdorff'],0.)
        self.assertTrue(any(x!=40. for ring in curved['A'] for x,y in ring if 0<y<40 and x>30))

    def test_water_boundary_owned_once_and_decomposition_line_absent(self):
        rings,t=self.fixture()
        geometry=MapGeometry('fixture',(80,80),'r1',tuple(Province(p,t[p][2],rs,t[p][:2]) for p,rs in rings.items()))
        prepared=prepare(geometry);names=[p.id for p in geometry.provinces]
        water=[e for e in prepared.borders if int(e[5])>=0 and names[int(e[4])] in ('C','D') and names[int(e[5])] in ('C','D')]
        self.assertTrue(water);self.assertTrue(all(e[0]==e[2]==40 for e in water))
        self.assertFalse(any(e[1]==e[3]==60 for e in prepared.borders))
        appearance=Appearance('Neutral','Neutral',(0,0,0,0),(0,0,0,0))
        palette=Palette(geometry,Snapshot('r1',0,{p:appearance for p in names}))
        self.assertEqual(list(palette.data[2,:,3]),[0.,0.,1.,1.])

if __name__=='__main__':unittest.main()
