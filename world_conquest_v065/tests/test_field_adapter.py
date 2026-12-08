import ast,unittest
from pathlib import Path
from types import SimpleNamespace
from test_separate_recruitment import recruitment_fixture
from core.campaign_combat import CampaignCombat
from core.regiments import army_men


class FieldAdapterTests(unittest.TestCase):
    def fixture(self):
        env,tmp,warnings=recruitment_fixture();self.addCleanup(tmp.cleanup)
        env.update(random=SimpleNamespace(randint=lambda a,b:10),at_war=lambda a,b:a!=b,
            record_combat_round=lambda *a:None,record_stat=lambda *a:None,adjust_war_score=lambda *a,**kw:None,
            change_stability=lambda *a:None,STABILITY_CAPTURE_PENALTY=1)
        env['territory_owner']['B']=2;env['territory_controller']['B']=2
        env['ensure_military_state']()
        env['COMBAT_ENGINE']=CampaignCombat()
        return env
    def test_actual_arrival_adapter_rolls_units_then_occupies(self):
        env=self.fixture();key=env['ARMY_REGISTRY'].primary_id('A')
        self.assertTrue(env['move_army_by_id'](key,'B')[0])
        env['turn_number']=11;env['process_pending_movement_orders']()
        self.assertEqual(env['territory_owner']['B'],2);self.assertEqual(env['territory_controller']['B'],1)
        self.assertGreater(army_men(env['ARMY_REGISTRY'].records[key]),0)
        self.assertLess(army_men(env['ARMY_REGISTRY'].records[key]),600)
        self.assertEqual(env['armies']['B'],env['ARMY_REGISTRY'].records[key].composition['infantry'])
    def test_peace_restoration_retains_occupying_army_as_visitor(self):
        env=self.fixture();key=env['ARMY_REGISTRY'].primary_id('A')
        env['move_army_by_id'](key,'B');env['turn_number']=11;env['process_pending_movement_orders']()
        env['territory_controller']['B']=2
        env['ensure_military_state']()
        self.assertEqual(env['ARMY_REGISTRY'].records[key].status,'visiting')
        self.assertGreater(army_men(env['ARMY_REGISTRY'].records[key]),0)
        self.assertLess(army_men(env['ARMY_REGISTRY'].records[key]),600)
        self.assertEqual(env['armies']['B'],0)
        self.assertEqual(sum(sum(record.composition.values()) for record in env['ARMY_REGISTRY'].records.values()),env['ARMY_REGISTRY'].records[key].composition['infantry'])
    def test_access_treaty_lasts_long_enough_for_slowest_army(self):
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='offer_access_agreement')
        treaty={};env=dict(selected_diplomacy_target=lambda:2,relation_between=lambda *a:'neutral',at_war=lambda *a:False,PLAYER=1,
            PLAYER_NAMES=['Neutral','Red','Green'],turn_number=100,opinion_between=lambda *a:100,
            random=SimpleNamespace(random=lambda:0),treaty_record=lambda *a:treaty,
            log=lambda *a:None,refresh_diplomacy_panel=lambda:None,update_ui=lambda:None)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual treaty>','exec'),env)
        env['offer_access_agreement']();self.assertEqual(treaty['access_until'],130)

    def test_overseas_and_moving_regiments_stay_in_their_owners_total(self):
        env=self.fixture()
        tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='military_regiments')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual military totals>','exec'),env)
        key=env['ARMY_REGISTRY'].primary_id('A')
        self.assertEqual(env['military_regiments'](1),3);self.assertEqual(env['military_regiments'](2),2)
        env['move_army_by_id'](key,'B');self.assertEqual(env['military_regiments'](1),3)
        env['turn_number']=11;env['process_pending_movement_orders']()
        self.assertEqual(env['military_regiments'](1),env['ARMY_REGISTRY'].records[key].composition['infantry']);self.assertEqual(env['military_regiments'](2),0)
