"""Cross-system contracts: war calls, peace, real rebels and finite industry."""
import unittest
from types import SimpleNamespace as NS
from core.nation_runtime import NationRuntime
from core.nation_systems import NationSystems
from core.location_titles import LocationTitles
from core.army_identity import ArmyRegistry
from core.regiments import army_men

class NationRuntimeTests(unittest.TestCase):
    def fixture(self):
        owners={'A':0,'B':1,'C':2,'D':3};relations={};treaties={};penalties=[]
        system=NationSystems(5)
        titles=LocationTitles({p:dict(cores={},claims={},controller=dict(tag=f'TAG{o}',since_day=1)) for p,o in owners.items()},{},{})
        e=dict(NATION_SYSTEMS=system,LOCATION_TITLES=titles,territory_owner=owners,
            territory_controller=dict(owners),PLAYER_NAMES=['A','B','C','D','Neutral'],turn_number=2,
            STABILITY_WAR_PENALTY=5,_nation_tag=lambda o:f'TAG{o}',log=lambda *a:None,
            relation_between=lambda a,b:relations.get(tuple(sorted((a,b))),'neutral'),
            set_relation=lambda a,b,s:relations.__setitem__(tuple(sorted((a,b))),s),truce_active=lambda a,b:False,
            treaty_record=lambda a,b:treaties.setdefault(tuple(sorted((a,b))),{}),
            change_stability=lambda a,n,why:penalties.append((a,n)),market_month=lambda:1)
        return NationRuntime(e),e,relations,penalties

    def test_vassals_join_both_sides_tributaries_do_not_and_peace_returns_occupations(self):
        r,e,relations,penalties=self.fixture();s=e['NATION_SYSTEMS']
        s.establish(0,1,'vassal',1);s.establish(2,3,'tributary',1)
        self.assertTrue(r.declare(0,2));self.assertEqual(set(relations),{(0,2),(1,2)})
        self.assertEqual(penalties,[(0,-25)]);self.assertFalse(r.declare(1,2))
        e['territory_controller']['A']=2;e['territory_controller']['B']=2
        r.end_subject_war(0,2)
        self.assertTrue(all(v=='neutral' for v in relations.values()))
        self.assertEqual(e['territory_controller'],e['territory_owner'])
        self.assertEqual(e['treaty_record'](1,2)['truce_until'],732)

    def test_claims_reduce_penalty_and_expanded_truce_is_atomic(self):
        r,e,relations,penalties=self.fixture();s=e['NATION_SYSTEMS'];s.establish(2,3,'vassal',1)
        e['LOCATION_TITLES'].records['C']['claims']['TAG0']=dict(since_day=1,expires_day=100)
        e['truce_active']=lambda a,b:b==3
        self.assertFalse(r.declare(0,2));self.assertFalse(relations);self.assertFalse(penalties)
        e['truce_active']=lambda a,b:False
        self.assertTrue(r.declare(0,3));self.assertEqual(penalties,[(0,-5)])
        self.assertEqual(set(relations),{(0,2),(0,3)})

    def test_rebellion_creates_real_army_preserves_title_and_restores_control_after_defeat(self):
        r,e,_,_=self.fixture();s=e['NATION_SYSTEMS'];registry=ArmyRegistry()
        e.update(ARMY_REGISTRY=registry,TERRITORIES={p:(0,0,'Land') for p in e['territory_owner']},
            territory_economy={p:dict(resource='food',unrest=100,development={}) for p in e['territory_owner']},
            ensure_economy_state=lambda:None,ensure_military_state=lambda:None,
            WAR_CAMPAIGN=NS(exhaustion={}),COMBAT_ENGINE=NS(statistics={},last_turn=0),
            player_stability={},player_budgets={},armies={},army_composition={},rebellion_history=[],location_display_name=lambda p:p)
        garrison=registry.create_army(0,{'infantry':3},'A')
        registry.project(e['TERRITORIES'],e['armies'],e['army_composition'],e['territory_controller'])
        s.rebel_progress['A']=100;r.advance()
        key=s.rebellions['A']['army_id'];self.assertIsInstance(key,str)
        self.assertEqual(e['territory_owner']['A'],0);self.assertEqual(e['territory_controller']['A'],0)
        self.assertEqual(registry.records[key].status,'visiting')
        self.assertEqual(army_men(registry.records[garrison]),600)
        self.assertGreaterEqual(army_men(registry.records[key]),600)
        from core.movement import MovementState
        from core.campaign_combat import CampaignCombat
        state=MovementState(e['TERRITORIES'],{p:[] for p in e['TERRITORIES']},e['territory_owner'],e['armies'],e['army_composition'],[],
            registry=registry,controllers=e['territory_controller'],at_war=lambda a,b:a!=b,
            terrain=lambda p:{},fortified=lambda p:False,roll=lambda a,b:1)
        combat=CampaignCombat();combat.process(state,turn=3,unit_days={'infantry':10},default_owner=0)
        self.assertIn('A',combat.battles);self.assertLess(army_men(registry.records[garrison]),600)
        self.assertLess(army_men(registry.records[key]),600)
        registry._retire(registry.records[key]);e['turn_number']=3;r.advance()
        self.assertNotIn('A',s.rebellions);self.assertEqual(e['territory_controller']['A'],0)
        e['COMBAT_ENGINE'].statistics={0:{'combat_rounds':3}};e['COMBAT_ENGINE'].last_turn=3
        e['turn_number']=4;r.advance();tradition=s.tradition['0'];self.assertGreater(tradition,0)
        e['COMBAT_ENGINE'].statistics={};e['COMBAT_ENGINE'].last_turn=4;e['turn_number']=5;r.advance()
        self.assertEqual(s.tradition['0'],tradition,'Quiet days must not reward old combat again')
        e['COMBAT_ENGINE'].statistics={0:{'combat_rounds':3}};e['COMBAT_ENGINE'].last_turn=5;e['turn_number']=6;r.advance()
        self.assertGreater(s.tradition['0'],tradition)

    def test_production_only_controlled_buildings_once_per_month(self):
        r,e,_,_=self.fixture();calls=[]
        market=NS(assignment={'A':'M'},markets={'M':{'owner':0}},craft=lambda *a:calls.append(a))
        e.update(ensure_market_state=lambda:market,owned_by=lambda owner:['A'],
            territory_economy={'A':{'buildings':['Smithy']}},player_treasury={},player_resources={})
        e['territory_controller']['A']=2;r.production(0);self.assertFalse(calls)
        e['territory_controller']['A']=0;r.production(0);r.production(0);self.assertEqual(len(calls),1)
        e['market_month']=lambda:2;r.production(0);self.assertEqual(len(calls),2)

    def test_breakaway_requires_full_continuous_occupation_not_age_of_uprising(self):
        r,e,_,_=self.fixture();registry=ArmyRegistry();s=e['NATION_SYSTEMS']
        key=registry.create_army(4,{'infantry':3},'A',visiting=True)
        e.update(ARMY_REGISTRY=registry,TERRITORIES={p:(0,0,'Land') for p in e['territory_owner']},
            territory_economy={p:dict(resource='food',unrest=0,development={}) for p in e['territory_owner']},
            ensure_economy_state=lambda:None,ensure_military_state=lambda:None,
            WAR_CAMPAIGN=NS(exhaustion={}),COMBAT_ENGINE=NS(statistics={},last_turn=0),
            player_stability={},player_budgets={},armies={},army_composition={},rebellion_history=[],location_display_name=lambda p:p)
        s.rebellions['A']=dict(owner=0,start_day=1,army_id=key)
        e['territory_controller']['A']=4;e['turn_number']=400;r.advance()
        self.assertEqual(e['territory_owner']['A'],0)
        e['territory_controller']['A']=0;e['turn_number']=500;r.advance()
        e['territory_controller']['A']=4;e['turn_number']=600;r.advance()
        e['turn_number']=959;r.advance();self.assertEqual(e['territory_owner']['A'],0)
        e['turn_number']=960;r.advance();self.assertEqual(e['territory_owner']['A'],4)
        self.assertNotIn('A',s.rebellions);self.assertEqual(army_men(registry.records[key]),0)

if __name__=='__main__':unittest.main()
