"""Independent intelligence/adaptation and exact-picking regression fixtures."""
import unittest,copy
from types import SimpleNamespace
from dataclasses import replace
from renderer_next.contracts import Overlay,Snapshot
from renderer_next.adapter import game_snapshot
from renderer_next.geometry import prepare
from core.intelligence import Intelligence
from core.army_identity import ArmyRegistry
from test_renderer_next import fixture

def game_fixture():
    g,s=fixture();intel=Intelligence();intel.initialized=True
    intel.known={'A','B'};intel.visible={'A'}
    intel.seen_owners={'A':0,'B':1};intel.seen_controllers={'A':0,'B':1}
    owners={'A':0,'B':0,'Sea':2};controllers=dict(owners)
    registry=ArmyRegistry();own=registry._new(0,{'infantry':3},'stationed',province='A')
    hostile=registry._new(1,{'infantry':3},'stationed',province='B')
    values=dict(TERRITORIES={p.id:(*p.center,p.kind) for p in g.provinces},INTELLIGENCE=intel,PLAYER=0,
                COUNTRY_BY_INDEX={0:{'tag':'RED'},1:{'tag':'BLUE'},2:{'tag':'Neutral'}},
                territory_owner=owners,territory_controller=controllers,
                map_observed_owner=lambda p:intel.displayed_owner(p,owners),
                map_observed_controller=lambda p,default:intel.displayed_controller(p,controllers,owners),
                _map_option=lambda name,default:name!='map_labels_var',map_mode_var=SimpleNamespace(get=lambda:'Political'),
                _owner_marker_color=lambda p:'#ff0000',location_display_name=lambda p:p,
                capital_locations_on_map=lambda:[('RED',{'name':'Red Country'},'A'),('BLUE',{'name':'Blue Country'},'B')],
                ARMY_REGISTRY=registry,pending_movement_orders=[],_visible_movement_orders=lambda:[],
                ARMY_SELECTION=SimpleNamespace(ids=(own.army_id,)),is_allied=lambda a,b:False,SUBJECTS={},
                at_war=lambda a,b:a!=b and 2 not in (a,b),turn_number=1,
                army_is_visible=lambda key:intel.army_visible(registry.records[key],0,{},lambda a,b:False,{}),
                territory_economy={'A':{'buildings':['Fort']},'B':{'buildings':['Fort']}},COMBAT_ENGINE=None)
    values['_province_raster_colors']=lambda p,mode:('#ff0000' if values['map_observed_owner'](p)==0 else '#0000ff',None)
    return g,values,own,hostile

class VisibilityTests(unittest.TestCase):
    def test_hidden_owner_is_last_seen_and_unknown_owner_is_redacted(self):
        geometry,g,own,hostile=game_fixture();snapshot=game_snapshot(g,'r1',0)
        self.assertEqual(snapshot.visibility,{'A':2,'B':1,'Sea':0})
        self.assertEqual(snapshot.appearances['B'].owner,'BLUE')
        self.assertEqual(snapshot.appearances['Sea'].owner,'Unknown')
        self.assertEqual(snapshot.appearances['Sea'].color[3],0)
        self.assertEqual(snapshot.appearances['B'].color[:3],(0,0,1))

    def test_no_hidden_location_capital_fort_or_hostile_army_overlay(self):
        geometry,g,own,hostile=game_fixture();snapshot=game_snapshot(g,'r1',0)
        self.assertTrue(all(o.province=='A' for o in snapshot.overlays))
        kinds={o.kind for o in snapshot.overlays}
        self.assertTrue({'capital','army','fort','selection','location'}<=kinds)
        self.assertFalse(any(hostile.army_id in o.army_ids for o in snapshot.overlays))
        self.assertFalse(any(o.id.startswith('capital-name:') for o in snapshot.overlays))
        self.assertTrue(any(o.id=='capital:RED' for o in snapshot.overlays))

    def test_capturing_snapshot_does_not_advance_or_mutate_simulation(self):
        geometry,g,own,hostile=game_fixture()
        before=copy.deepcopy((g['territory_owner'],g['territory_controller'],g['territory_economy'],own,hostile,g['INTELLIGENCE'].to_payload()))
        game_snapshot(g,'r1',1);game_snapshot(g,'r1',2)
        self.assertEqual(before,(g['territory_owner'],g['territory_controller'],g['territory_economy'],own,hostile,g['INTELLIGENCE'].to_payload()))
        self.assertEqual(g['turn_number'],1)

    def test_revealed_owner_updates_then_stays_remembered_under_fog(self):
        geometry,g,own,hostile=game_fixture();intel=g['INTELLIGENCE']
        intel.visible.add('B');intel.observe_ownership(g['territory_owner'],g['territory_controller'])
        self.assertEqual(game_snapshot(g,'r1',1).appearances['B'].owner,'RED')
        intel.visible.remove('B');g['territory_owner']['B']=1
        intel.observe_ownership(g['territory_owner'],g['territory_controller'])
        self.assertEqual(game_snapshot(g,'r1',2).appearances['B'].owner,'RED')

    def test_authoritative_picking_land_water_edges_and_unknown(self):
        geometry,s=fixture();prepared=prepare(geometry)
        self.assertEqual(prepared.pick((5,5)),'A')
        self.assertEqual(prepared.pick((15,5)),'B')
        self.assertEqual(prepared.pick((5,15)),'Sea')
        self.assertEqual(prepared.pick((5,10)),'A')
        self.assertIsNone(prepared.pick((15,5),{'A'}))
        self.assertIsNone(prepared.pick((50,50)))

    def test_partial_or_invalid_visibility_and_duplicate_roles_rejected(self):
        geometry,s=fixture()
        for values in ({'A':1},{'A':0,'B':3,'Sea':1}):
            with self.assertRaises(ValueError):replace(s,visibility=values)
        item=Overlay('one','army','A',(5,5))
        with self.assertRaises(ValueError):replace(s,overlays=(item,item))
        with self.assertRaises(ValueError):replace(s,overlays=(replace(item,province='absent'),))

    def test_default_status_moving_army_retains_strength_plaque_and_identity(self):
        geometry,g,own,hostile=game_fixture();intel=g['INTELLIGENCE'];intel.visible.add('B')
        order=dict(army_id=own.army_id,owner=0,source='A',target='B',departure_turn=0,arrival_turn=10)
        g['pending_movement_orders'].append(order);g['_visible_movement_orders']=lambda:[order]
        own.status='moving';own.source='A';own.target='B'
        snapshot=game_snapshot(g,'r1',1);roles={o.id:o for o in snapshot.overlays}
        self.assertEqual(roles['army:'+own.army_id].text,'0,6k')
        self.assertNotIn('flag:'+own.army_id,roles)
        self.assertTrue(roles['army:'+own.army_id].moving)
        self.assertEqual(roles['army:'+own.army_id].army_ids,(own.army_id,))
        self.assertEqual(roles['army:'+own.army_id].point,(5.,5.))
        self.assertTrue(any(o.kind=='route' for o in snapshot.overlays))

    def test_border_and_label_presentation_options_follow_existing_controls(self):
        geometry,g,own,hostile=game_fixture()
        g['_map_option']=lambda name,default:name not in ('map_borders_var','map_labels_var')
        snapshot=game_snapshot(g,'r1',1)
        self.assertFalse(snapshot.options['borders'])
        self.assertFalse(any(o.id.startswith('label:') for o in snapshot.overlays))

    def test_connections_are_known_only_and_cannot_promote_tactical_roles_below_fog(self):
        geometry,g,own,hostile=game_fixture()
        g['map_mode_var']=SimpleNamespace(get=lambda:'Connections')
        g['territory_map_color']=lambda p,mode:'#ff0000'
        g['NEIGHBORS']={'A':['B','Sea'],'B':['A'],'Sea':['A']}
        snapshot=game_snapshot(g,'r1',1)
        connections=[o for o in snapshot.overlays if o.kind=='connection']
        self.assertEqual(len(connections),1)
        self.assertLess(connections[0].layer,0)
        with self.assertRaises(ValueError):Overlay('bad','army','B',(15,5),layer=-10)
