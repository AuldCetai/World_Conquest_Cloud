"""Real main-program save/load callbacks with active personnel combat state."""
import copy,json,unittest
import test_army_identity as identity_tests
from core.campaign_combat import CampaignCombat
from core.movement import resolve_arrivals
from core.regiments import army_men


class CampaignSaveTests(unittest.TestCase):
    def test_previous_format_rejected_before_live_state_replacement(self):
        fixture=identity_tests.ArmyIdentitySaveLoadTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        env=fixture.env;env['ensure_military_state']();env['save_game']()
        before=env['ARMY_REGISTRY'];owners=env['territory_owner']
        payload=json.loads(fixture.path.read_text());payload['format_version']=35
        fixture.path.write_text(json.dumps(payload));env['load_game']()
        self.assertTrue(fixture.errors);self.assertIs(env['ARMY_REGISTRY'],before)
        self.assertIs(env['territory_owner'],owners)
    def test_queued_waypoints_and_destination_roundtrip(self):
        fixture=identity_tests.ArmyIdentitySaveLoadTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        env=fixture.env;env['NEIGHBORS']={'A':['B'],'B':['A','C'],'C':['B']};env['CONNECTIONS']=[('A','B'),('B','C')]
        env['ensure_military_state']();key=env['ARMY_REGISTRY'].primary_id('A')
        self.assertTrue(env['move_army_by_id'](key,'C')[0]);before=copy.deepcopy(env['pending_movement_orders'])
        env['save_game']();env['load_game']();self.assertFalse(fixture.errors)
        self.assertEqual(env['pending_movement_orders'],before)
        self.assertEqual(before[0]['waypoints'],['C']);self.assertEqual(before[0]['destination'],'C')
    def fixture(self):
        fixture=identity_tests.ArmyIdentitySaveLoadTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        env=fixture.env;env['COMBAT_ENGINE']=CampaignCombat()
        env['territory_owner']['B']=env['territory_controller']['B']=2
        env['at_war']=lambda a,b:a!=b;env['random'].randint=lambda a,b:1
        env['ensure_military_state']()
        return fixture,env
    def test_active_battle_personnel_phase_log_and_dusk_window_roundtrip(self):
        fixture,env=self.fixture();key=env['ARMY_REGISTRY'].primary_id('A')
        self.assertTrue(env['move_army_by_id'](key,'B')[0])
        env['turn_number']=115
        resolve_arrivals(env['_movement_state'](),turn=115,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        self.assertTrue(env['COMBAT_ENGINE'].can_retreat(key,115))
        before=env['COMBAT_ENGINE'].to_payload();registry=env['ARMY_REGISTRY'].to_payload()
        self.assertLess(army_men(env['ARMY_REGISTRY'].records[key]),1400)
        env['save_game']();self.assertFalse(fixture.errors)
        env['COMBAT_ENGINE']=CampaignCombat();env['load_game']();self.assertFalse(fixture.errors)
        self.assertEqual(env['COMBAT_ENGINE'].to_payload(),before)
        self.assertEqual(env['ARMY_REGISTRY'].to_payload(),registry)
        self.assertTrue(env['COMBAT_ENGINE'].can_retreat(key,115))
    def test_garrison_roundtrip_and_corrupt_combat_rejects_without_replacing_live_state(self):
        fixture,env=self.fixture();env['territory_economy']['A']={'buildings':['Fort']}
        key=env['ARMY_REGISTRY'].primary_id('A')
        env['COMBAT_ENGINE'].assign_garrison(env['_movement_state'](),key)
        before=env['COMBAT_ENGINE'].to_payload();env['save_game']();self.assertFalse(fixture.errors)
        env['load_game']();self.assertFalse(fixture.errors)
        self.assertEqual(env['COMBAT_ENGINE'].to_payload(),before)
        live=env['COMBAT_ENGINE'];registry=env['ARMY_REGISTRY'];saved=json.loads(fixture.path.read_text())
        saved['combat_state']['garrisons']['A']['regiments'][0]['regiment_id']=registry.records[key].regiments[0]['regiment_id']
        fixture.path.write_text(json.dumps(saved));env['load_game']()
        self.assertTrue(fixture.errors);self.assertIs(env['COMBAT_ENGINE'],live)
        self.assertIs(env['ARMY_REGISTRY'],registry)
