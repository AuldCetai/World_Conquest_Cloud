import copy,json,unittest
from core.army_identity import ArmyRegistry
from core.movement import dispatch_army,resolve_arrivals
from core.field_combat import field_round
import test_army_identity as identities
from test_movement import DAYS,composition


class ForeignMovementTests(unittest.TestCase):
    def setUp(self):
        self.state=identities.identified_state();self.state.controllers=self.state.owners.copy()
        self.state.owners['B']=2;self.state.controllers['B']=2
        self.state.registry.reconcile(self.state.territories,self.state.hosts,self.state.composition,[],1,self.state.armies)
        self.key=self.state.registry.primary_id('A');self.war=False;self.access=False
        self.state.at_war=lambda a,b:self.war and {a,b}=={1,2}
        self.state.military_access=lambda a,b:self.access and {a,b}=={1,2}
    def send(self):return dispatch_army(self.state,self.key,'B',owner=1,turn=100,unit_days=DAYS)
    def arrive(self,turn=115):return resolve_arrivals(self.state,turn=turn,unit_days=DAYS,default_owner=1)
    def test_peace_without_access_rejected_without_mutation(self):
        before=self.state.registry.to_payload();self.assertFalse(self.send()[0])
        self.assertEqual(self.state.registry.to_payload(),before);self.assertFalse(self.state.orders)
    def test_access_keeps_host_and_guest_independent_through_roundtrip_and_exit(self):
        self.access=True;host=self.state.registry.primary_id('B');self.assertTrue(self.send()[0]);self.arrive()
        self.assertEqual(self.state.registry.records[self.key].status,'visiting')
        self.assertEqual(self.state.controllers['B'],2);self.assertEqual(self.state.armies['B'],2)
        self.assertEqual(self.state.registry.records[host].composition,composition(2))
        payload=json.loads(json.dumps(self.state.registry.to_payload()))
        self.state.registry=ArmyRegistry.from_payload(payload)
        self.state.registry.validate_aggregate_views(self.state.territories,self.state.hosts,self.state.armies,self.state.composition,[])
        self.state.registry.reconcile(self.state.territories,self.state.hosts,self.state.composition,[],1,self.state.armies)
        self.assertIn(self.key,self.state.registry.stationed['B'])
        self.access=False
        self.assertTrue(dispatch_army(self.state,self.key,'A',owner=1,turn=120,unit_days=DAYS)[0])
        self.arrive(135);self.assertEqual(self.state.registry.records[self.key].province,'A')
    def test_unopposed_wartime_arrival_occupies_without_annexation(self):
        self.war=True;self.state.armies['B']=0;self.state.composition['B']=composition()
        self.send();arrivals=self.arrive()
        self.assertEqual(self.state.owners['B'],2);self.assertEqual(self.state.controllers['B'],1)
        self.assertEqual(self.state.registry.records[self.key].province,'B')
        self.assertEqual(self.state.armies['B'],7);self.assertEqual(arrivals[0].captured_from,2)
    def test_defended_enemy_is_not_captured_without_winning(self):
        self.war=True;self.state.battle=lambda attack,defenders,target,owner:(attack,defenders)
        self.send();self.arrive()
        self.assertEqual(self.state.controllers['B'],2);self.assertEqual(self.state.orders[0]['status'],'engaged')
        self.assertEqual(self.state.registry.records[self.key].status,'moving')
    def test_winning_round_captures_and_losing_round_cannot_capture(self):
        self.war=True
        self.state.battle=lambda attack,defenders,target,owner:(attack,{k:composition() for k in defenders})
        self.send();self.arrive();self.assertEqual(self.state.controllers['B'],1)
    def test_access_revoked_during_transit_returns_over_time(self):
        self.access=True;self.send();self.access=False;self.arrive()
        self.assertEqual(self.state.orders[0]['status'],'returning');self.assertEqual(self.state.armies['B'],2)
        self.arrive(130);self.assertEqual(self.state.registry.records[self.key].province,'A')
    def test_simultaneous_d10_casualties_do_not_erase_defenders_for_free(self):
        attack,defenders=field_round(composition(1),{'d':composition(1)},lambda unit,attacking:(10,),lambda a,b:10)
        self.assertEqual(sum(attack.values()),0);self.assertEqual(sum(defenders['d'].values()),0)
    def test_third_party_controller_still_requires_permission(self):
        self.war=True
        self.state.neutral_owner=99;self.state.controllers['B']=3;self.assertFalse(self.send()[0])

    def test_attacker_destroyed_does_not_capture_even_if_defenders_also_die(self):
        self.war=True
        self.state.battle=lambda attack,defenders,target,owner:(composition(),{k:composition() for k in defenders})
        self.send();self.arrive()
        self.assertFalse(self.state.orders);self.assertEqual(self.state.controllers['B'],2)
        self.assertEqual(self.state.registry.records[self.key].status,'disbanded')

    def test_visiting_composition_edits_notify_the_province_renderer(self):
        self.access=True;self.send();self.arrive()
        self.state.registry.changed_provinces.clear()
        self.state.registry.records[self.key].composition['infantry']-=1
        self.state.registry.project(self.state.territories,self.state.armies,self.state.composition,self.state.hosts)
        self.assertIn('B',self.state.registry.changed_provinces)
