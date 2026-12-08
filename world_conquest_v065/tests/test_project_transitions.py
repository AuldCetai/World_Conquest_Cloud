"""Ownership notifications, three-day projects and older in-flight clocks."""
import ast,copy,unittest
from pathlib import Path
import test_nation_systems as fixtures
from core.nation_systems import NationSystems
from core.nation_runtime import NationRuntime
from core.province_changes import ProvinceChangeFeed

class ProjectTransitionTests(unittest.TestCase):
    def setUp(self):
        self.case=fixtures.NationSystemTests();self.case.setUp()

    def test_conquest_cancels_claim_even_on_already_processed_day(self):
        c=self.case;c.project();c.day(2);gold=dict(c.gold)
        c.owners['B']=0
        self.assertEqual(c.day(2),[('cancelled','B',0)])
        self.assertFalse(c.system.projects);self.assertFalse(c.titles.active('B','claims',2))
        self.assertFalse(c.project()[0]);self.assertEqual(c.gold,gold)
        self.assertEqual(c.day(2),[])

    def test_occupation_preserves_core_progress_then_resumes_for_remaining_days(self):
        c=self.case;c.project('core','A');c.day(2)
        c.controllers['A']=1
        payload=copy.deepcopy(c.system.projects)
        for day in (3,4,5):c.day(day)
        self.assertEqual(c.system.projects,payload)
        c.controllers['A']=0;c.day(6)
        self.assertFalse(c.titles.active('A','cores',6));c.day(7)
        self.assertIn('TAG0',c.titles.active('A','cores',7));self.assertFalse(c.system.projects)

    def test_ownership_loss_cancels_paused_core_without_awarding_title(self):
        c=self.case;c.project('core','A');c.day(2);c.controllers['A']=1;c.day(3)
        c.owners['A']=1
        self.assertEqual(c.system.cancel_invalid_projects(c.owners,'A'),[('cancelled','A',0)])
        self.assertFalse(c.system.projects);self.assertFalse(c.titles.active('A','cores',3))

    def test_occupation_only_does_not_cancel_foreign_claim(self):
        c=self.case;c.project();c.controllers['B']=0
        for day in (2,3,4):c.day(day)
        self.assertIn('TAG0',c.titles.active('B','claims',4))

    def test_live_main_binding_cancels_immediately_without_advancing_other_jobs(self):
        c=self.case;c.project();c.project('core','A');logs=[]
        env=dict(NATION_SYSTEMS=c.system,territory_owner=c.owners,territory_controller=c.controllers,
                 log=logs.append,location_display_name=str,PLAYER_NAMES=['A','B','C','Neutral'])
        env['PROVINCE_CHANGE_FEED']=ProvinceChangeFeed();env['NATION_RUNTIME']=NationRuntime(env)
        tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_bind_province_change_feed')
        exec(compile(ast.Module(body=[fn],type_ignores=[]),'<live bind>','exec'),env)
        env['_bind_province_change_feed']();env['_bind_province_change_feed']()
        self.assertEqual(len(env['PROVINCE_CHANGE_FEED'].listeners),1)
        env['territory_owner']['B']=0
        self.assertNotIn('claim:0:B',c.system.projects)
        self.assertEqual(c.system.projects['core:0:A']['progress'],0)
        self.assertEqual(c.system.last_day,0);self.assertEqual(len(logs),1)
        env['territory_controller']['A']=1
        self.assertIn('core:0:A',c.system.projects)
        env['territory_owner'].update(A=1)
        self.assertFalse(c.system.projects);self.assertEqual(len(logs),2)

    def test_old_active_clocks_load_as_three_days_without_completing_occupied_core(self):
        c=self.case;c.project();c.project('core','A');payload=c.system.to_payload()
        for job in payload['projects'].values():
            job['required_days']=90 if job['kind']=='claim' else 180;job['progress']=50
        original=copy.deepcopy(payload)
        c.system=NationSystems.from_payload(payload,4,c.owners)
        self.assertEqual(payload,original)
        self.assertTrue(all(j['required_days']==3 and j['progress']==2 for j in c.system.projects.values()))
        c.controllers['A']=1;c.day(2)
        self.assertIn('core:0:A',c.system.projects)
        self.assertFalse(c.titles.active('A','cores',2))
        self.assertIn('TAG0',c.titles.active('B','claims',2))
        payload=c.system.to_payload();payload['projects']['core:0:A']['required_days']=77
        with self.assertRaises(ValueError):NationSystems.from_payload(payload,4,c.owners)
