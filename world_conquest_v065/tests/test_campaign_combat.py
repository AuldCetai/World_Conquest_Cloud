"""Personnel conservation and daily campaign combat through the live adapter."""
import copy,json,unittest
from core.campaign_combat import CampaignCombat
from core.army_identity import ArmyRegistry
from core.regiments import army_men,regiment_counts
from core.movement import dispatch_army,resolve_arrivals
from army_ui_fixture import army_ui_fixture


class CampaignCombatTests(unittest.TestCase):
    def fixture(self,attack=3,defense=2,die=1):
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup)
        env['territory_owner']['B']=env['territory_controller']['B']=2
        env['army_composition']['A']['infantry']=attack;env['armies']['A']=attack
        env['army_composition']['B']['infantry']=defense;env['armies']['B']=defense
        env['ensure_military_state']()
        for record in env['ARMY_REGISTRY'].records.values():
            record.regiments=[r for r in record.regiments if r['men']>0]
        state=env['_movement_state']();state.campaign=CampaignCombat()
        state.at_war=lambda a,b:a!=b;state.roll=lambda a,b:die
        state.terrain=lambda p:{};state.fortified=lambda p:False
        return env,state,state.registry.primary_id('A'),state.registry.primary_id('B')
    def dispatch(self,state,key):
        ok,result=dispatch_army(state,key,'B',owner=1,turn=1,unit_days={'infantry':10,'cavalry':5,'artillery':15})
        self.assertTrue(ok,result)
    def day(self,state,turn=11):
        return resolve_arrivals(state,turn=turn,unit_days={'infantry':10,'cavalry':5,'artillery':15},default_owner=1)
    def test_three_daily_phases_and_continuation_without_healing(self):
        _,s,a,b=self.fixture();self.dispatch(s,a);self.day(s)
        battle=s.campaign.battles['B'];self.assertEqual(len(battle['history']),3)
        self.assertEqual([(h['round'],h['phase']) for h in battle['history']],
            [(p,p) for p in ('Morning','Noon','Dusk')])
        before=army_men(s.registry.records[b]);self.assertLess(before,400)
        self.assertEqual(s.controllers['B'],2);self.assertTrue(s.campaign.can_retreat(a,11))
        self.day(s,12);self.assertLess(army_men(s.registry.records[b]),before)
        self.assertEqual(len(battle['history']),6)
    def test_duplicate_processing_does_not_repeat_damage_or_phase_rolls(self):
        _,s,a,b=self.fixture();self.dispatch(s,a);self.day(s)
        payload=s.registry.to_payload();history=copy.deepcopy(s.campaign.battles['B']['history'])
        self.day(s);self.assertEqual(s.registry.to_payload(),payload)
        self.assertEqual(s.campaign.battles['B']['history'],history)
    def damage(self,morale=1.,fortitude=1.,terrain=0.,formation='line'):
        _,s,a,b=self.fixture(1,1)
        s.registry.records[a].regiments[0]['morale']=morale
        s.registry.records[b].regiments[0]['fortitude']=fortitude
        s.registry.records[a].formation=formation
        s.terrain=lambda p:dict(defense_bonus=terrain)
        self.dispatch(s,a);self.day(s)
        return 200-army_men(s.registry.records[b])
    def test_morale_scales_outgoing_damage(self):self.assertLess(self.damage(.3),self.damage(1.))
    def test_general_shock_increases_automated_melee_damage(self):
        _,state,attacker,defender=self.fixture(1,1)
        state.campaign.leader_for=lambda key:{'fire':0,'shock':6,'maneuver':0,'siege':0} if key==attacker else {}
        self.dispatch(state,attacker);self.day(state)
        self.assertGreater(200-army_men(state.registry.records[defender]),self.damage())
    def test_fortitude_reduces_incoming_damage(self):self.assertLess(self.damage(fortitude=2.),self.damage())
    def test_terrain_protects_controller(self):self.assertLess(self.damage(terrain=.5),self.damage())
    def test_column_formation_changes_melee_damage(self):self.assertGreater(self.damage(formation='column'),self.damage())
    def test_all_unit_specialties_roll_once_in_each_daily_phase(self):
        _,s,a,b=self.fixture(1,1)
        r=s.registry.records[a];r.regiments[0]['unit']='artillery';r.composition=regiment_counts(r.regiments)
        s.registry.project(s.territories,s.armies,s.composition,s.hosts)
        self.dispatch(s,a);self.day(s,16)
        hist=s.campaign.battles['B']['history']
        self.assertEqual([h['rolls'] for h in hist],[2,2,2])
    def test_simultaneous_last_man_casualties_do_not_capture(self):
        _,s,a,b=self.fixture(1,1,10)
        for key in (a,b):s.registry.records[key].regiments[0]['men']=1
        self.dispatch(s,a);self.day(s)
        self.assertEqual(army_men(s.registry.records[a])+army_men(s.registry.records[b]),0)
        self.assertEqual(s.controllers['B'],2);self.assertFalse(s.orders)
    def test_retreat_only_after_dusk_and_returns_over_time(self):
        _,s,a,b=self.fixture();self.dispatch(s,a)
        self.assertFalse(s.campaign.retreat(s,a,1,10,{'infantry':10})[0])
        self.day(s);battle=s.campaign.battles['B'];battle['last_round']='Noon'
        self.assertFalse(s.campaign.retreat(s,a,1,11,{'infantry':10})[0])
        battle['last_round']='Dusk';men=army_men(s.registry.records[a])
        self.assertTrue(s.campaign.retreat(s,a,1,11,{'infantry':10})[0])
        self.assertEqual(s.orders[0]['arrival_turn'],21);self.assertEqual(s.orders[0]['status'],'returning')
        self.assertEqual(army_men(s.registry.records[a]),men)
        self.assertFalse(s.campaign.retreat(s,a,1,11,{'infantry':10})[0])
        self.day(s,21);self.assertEqual(s.registry.records[a].province,'A')
        self.assertEqual(army_men(s.registry.records[a]),men)
    def test_siege_requires_actual_1000_men_not_five_regiments(self):
        _,s,a,_=self.fixture(5,0);s.fortified=lambda p:p=='B'
        s.registry.records[a].regiments[0]['men']=199
        self.dispatch(s,a);self.day(s)
        siege=s.campaign.sieges['B'];self.assertEqual(siege['men'],999)
        self.assertEqual(siege['progress'],0);self.assertEqual(siege['status'],'insufficient_manpower')
        self.assertEqual(s.controllers['B'],2)
        s.registry.records[a].regiments[0]['men']=200;self.day(s,12)
        self.assertGreater(siege['progress'],0);self.assertEqual(siege['men'],1000)
        for day in range(13,24):self.day(s,day)
        self.assertEqual(s.controllers['B'],1);self.assertEqual(s.owners['B'],2)
        self.assertFalse(s.campaign.sieges)
    def test_garrison_transfers_real_regiment_without_healing_or_duplicate_ids(self):
        _,s,a,_=self.fixture();s.fortified=lambda p:True
        r=s.registry.records[a].regiments[0];r.update(men=113,morale=.4,fortitude=1.7)
        before=army_men(s.registry.records[a]);rid=s.campaign.assign_garrison(s,a)
        self.assertEqual(rid,r['regiment_id']);self.assertEqual(s.campaign._garrison_men('A'),113)
        self.assertEqual(army_men(s.registry.records[a])+113,before)
        child=s.campaign.release_garrison(s,'A',1)
        self.assertIs(s.registry.records[child].regiments[0],r)
        self.assertEqual(r['men'],113);self.assertEqual(r['morale'],.4)
    def test_siege_supply_blockade_and_garrison_surrender(self):
        _,s,a,b=self.fixture(5,1);s.fortified=lambda p:p=='B'
        s.campaign.assign_garrison(s,b);self.dispatch(s,a);self.day(s)
        self.assertTrue(s.campaign.sieges['B']['blockaded'])
        self.assertEqual(s.campaign.sieges['B']['supply'],90)
        for day in range(12,20):self.day(s,day)
        self.assertEqual(s.controllers['B'],1);self.assertEqual(s.campaign._garrison_men('B'),0)
        self.assertEqual(s.campaign.garrisons['B']['regiments'][0]['men'],0)
    def test_battle_and_personnel_roundtrip_preserves_continuation(self):
        _,s,a,b=self.fixture();self.dispatch(s,a);self.day(s)
        registry=ArmyRegistry.from_payload(json.loads(json.dumps(s.registry.to_payload())))
        engine=CampaignCombat.from_payload(json.loads(json.dumps(s.campaign.to_payload())),registry,s.territories)
        self.assertEqual(engine.to_payload(),s.campaign.to_payload())
        original=s.campaign;original_registry=s.registry
        self.day(s,12);expected=original_registry.to_payload()
        s.registry=registry;s.campaign=engine
        # Orders are unchanged while both sides remain engaged.
        self.day(s,12);self.assertEqual(registry.to_payload(),expected)
    def test_duplicate_garrison_regiment_ids_rejected(self):
        _,s,a,_=self.fixture();s.fortified=lambda p:True;s.campaign.assign_garrison(s,a)
        payload=s.campaign.to_payload()
        payload['garrisons']['A']['regiments'][0]['regiment_id']=s.registry.records[a].regiments[0]['regiment_id']
        with self.assertRaises(ValueError):CampaignCombat.from_payload(payload,s.registry,s.territories)
    def test_revoked_entry_returns_without_occupying(self):
        _,s,a,_=self.fixture();self.dispatch(s,a);s.at_war=lambda a,b:False
        self.day(s);self.assertEqual(s.orders[0]['status'],'returning')
        self.assertEqual(s.controllers['B'],2);self.assertFalse(s.campaign.battles)
    def test_reinforcements_join_one_battle_and_losses_update_statistics_once(self):
        _,s,a,b=self.fixture();self.dispatch(s,a);self.day(s)
        battle=s.campaign.battles['B'];identity=battle['battle_id']
        child=s.registry.create_army(1,dict(infantry=2,cavalry=0,artillery=0),'A')
        s.registry.project(s.territories,s.armies,s.composition,s.hosts)
        self.dispatch(s,child);self.day(s,12)
        self.assertEqual(s.campaign.battles['B']['battle_id'],identity)
        self.assertIn(child,battle['participants'])
        self.assertEqual(s.campaign.statistics[1]['combat_rounds'],3)
        self.assertNotIn('battles_started',s.campaign.statistics[1])
        self.assertGreater(s.campaign.losses[2],0)
        self.day(s,12);self.assertFalse(s.campaign.losses);self.assertFalse(s.campaign.statistics)
    def test_siege_roundtrip_and_corrupt_saved_phase_rejected(self):
        _,s,a,_=self.fixture(5,0);s.fortified=lambda p:p=='B';self.dispatch(s,a);self.day(s)
        payload=s.campaign.to_payload()
        self.assertEqual(CampaignCombat.from_payload(payload,s.registry,s.territories).to_payload(),payload)
        payload['sieges']['B']['army_ids']=['army-999999']
        with self.assertRaises(ValueError):CampaignCombat.from_payload(payload,s.registry,s.territories)
        _,s,a,_=self.fixture();self.dispatch(s,a);self.day(s)
        payload=s.campaign.to_payload();payload['battles']['B']['history'][0]['phase']='Night'
        with self.assertRaises(ValueError):CampaignCombat.from_payload(payload,s.registry,s.territories)
    def test_duplicate_daily_phase_in_save_rejected(self):
        _,s,a,_=self.fixture();self.dispatch(s,a);self.day(s)
        payload=s.campaign.to_payload();payload['battles']['B']['history'].append(copy.deepcopy(payload['battles']['B']['history'][0]))
        with self.assertRaises(ValueError):CampaignCombat.from_payload(payload,s.registry,s.territories)
    def test_garrison_payload_preserves_unique_ids_and_future_counter(self):
        _,s,a,_=self.fixture();s.fortified=lambda p:True;s.campaign.assign_garrison(s,a)
        registry=ArmyRegistry.from_payload(s.registry.to_payload())
        restored=CampaignCombat.from_payload(s.campaign.to_payload(),registry,s.territories)
        self.assertEqual(restored.garrisons,s.campaign.garrisons)
        key=registry.create_army(1,dict(infantry=1,cavalry=0,artillery=0),'A')
        self.assertNotIn(registry.records[key].regiments[0]['regiment_id'],
            {r['regiment_id'] for g in restored.garrisons.values() for r in g['regiments']})

