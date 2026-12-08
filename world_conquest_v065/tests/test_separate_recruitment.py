import ast,unittest
from pathlib import Path
from types import SimpleNamespace
from core.army_commands import recruit_army
from core.military_logistics import UNITS,training_day
from core.simulation_services import calculate_recruitment_cost,calculate_recruitment_shortage,validate_recruitment_queue
from army_ui_fixture import army_ui_fixture


def recruitment_fixture(canvas=None):
    env,tmp,messages=army_ui_fixture(canvas);tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
    env['UNIT_RULES']=ast.literal_eval(next(node.value for node in tree.body if isinstance(node,ast.Assign)
        and any(isinstance(t,ast.Name) and t.id=='UNIT_RULES' for t in node.targets)))
    warnings=[]
    env.update(MILITARY_UNIT_RULES=UNITS,training_day=training_day,recruit_army=recruit_army,calculate_recruitment_cost=calculate_recruitment_cost,
        calculate_recruitment_shortage=calculate_recruitment_shortage,validate_recruitment_queue=validate_recruitment_queue,
        player_technology_effect=lambda owner,effect:0,player_treasury={'1':100,'2':100},
        player_manpower={'1':2000,'2':2000},player_resources={'1':dict(food=10,iron=10),'2':dict(food=10,iron=10)},
        recruitment_queues={},RECRUIT_QUEUE_MAX_ORDERS=20,RECRUIT_QUEUE_MAX_PER_ORDER=20,
        messagebox=SimpleNamespace(showwarning=lambda *args,**kwargs:warnings.append(args),showinfo=lambda *args,**kwargs:None),root=None)
    env['owned_by']=lambda owner:[province for province in env['TERRITORIES'] if env['territory_owner'][province]==owner]
    names={'recruit_unit','process_recruitment_queue','queue_recruitment','ai_recruit_unit'}
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'<actual recruitment>','exec'),env)
    return env,tmp,warnings

class SeparateRecruitmentTests(unittest.TestCase):
    def setUp(self):self.env,tmp,self.warnings=recruitment_fixture();self.addCleanup(tmp.cleanup)
    def days(self,count,owner=1):
        for _ in range(count):
            self.env['turn_number']+=1;self.env['process_recruitment_queue'](owner)
    def test_timed_units_join_local_army_and_charge_only_on_completion(self):
        old=self.env['ARMY_REGISTRY'].primary_id('A');self.env['recruit_unit']('Infantry')
        self.days(9);self.assertEqual(self.env['player_treasury']['1'],100)
        self.assertEqual(self.env['ARMY_REGISTRY'].records[old].composition['infantry'],3)
        self.days(1);self.assertEqual(self.env['ARMY_REGISTRY'].stationed['A'],[old])
        self.assertEqual(self.env['ARMY_REGISTRY'].records[old].composition['infantry'],4)
        self.assertEqual(self.env['player_treasury']['1'],88);self.assertEqual(self.env['player_manpower']['1'],1800)
        self.assertFalse(self.env['recruitment_queues']['1'])
    def test_serial_orders_train_each_regiment_for_full_duration(self):
        self.env['queue_recruitment']('Infantry',2);self.days(19)
        self.assertEqual(self.env['recruitment_queues']['1'][0]['remaining'],1)
        self.days(1);self.assertFalse(self.env['recruitment_queues']['1']);self.assertEqual(self.env['player_treasury']['1'],76)
    def test_unfunded_training_pauses_without_spawning_or_charging(self):
        self.env['player_manpower']['1']=199;before=self.env['ARMY_REGISTRY'].to_payload()
        self.env['recruit_unit']('Infantry');self.days(20)
        self.assertEqual(self.env['ARMY_REGISTRY'].to_payload(),before);self.assertEqual(self.env['player_treasury']['1'],100)
        self.assertEqual(self.env['recruitment_queues']['1'][0].get('training_days',0),0)
    def test_occupation_pauses_and_does_not_erase_training(self):
        self.env['recruit_unit']('Infantry');self.days(4);self.env['territory_controller']['A']=2
        self.days(10);self.assertEqual(self.env['recruitment_queues']['1'][0]['training_days'],4)
        self.env['territory_controller']['A']=1;self.days(6);self.assertFalse(self.env['recruitment_queues']['1'])
    def test_ai_has_the_same_training_queue(self):
        self.env['territory_owner']['B']=self.env['territory_controller']['B']=2
        self.env['ensure_military_state']();old=self.env['ARMY_REGISTRY'].primary_id('B')
        self.env['ai_recruit_unit'](2);self.assertEqual(len(self.env['recruitment_queues']['2']),1)
        unit=self.env['recruitment_queues']['2'][0]['unit'].lower();self.days(UNITS[unit]['training_days'],2)
        self.assertEqual(self.env['ARMY_REGISTRY'].stationed['B'],[old]);self.assertFalse(self.env['recruitment_queues']['2'])
