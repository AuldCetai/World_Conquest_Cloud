import ast,copy,json,unittest
from pathlib import Path
import test_army_identity as identity
import test_campaign_combat as combat_fixture
from core.peace_deals import prepare_military
from core.movement import resolve_arrivals
from core.regiments import army_men
class PeaceIntegrationTests(unittest.TestCase):
 def save_fixture(self):
  f=identity.ArmyIdentitySaveLoadTests();f.setUp();self.addCleanup(f.doCleanups);return f
 def test_current_save_roundtrip_keeps_timed_payments_and_truce(self):
  f=self.save_fixture();env=f.env
  env['PEACE_OBLIGATIONS']=[dict(payer=1,recipient=2,amount=4,remaining=5,paid=8,arrears=0,next_month=16802)]
  env['diplomacy_treaties']={'1:2':{'truce_until':500}}
  before=copy.deepcopy(env['PEACE_OBLIGATIONS']);env['save_game']();env['PEACE_OBLIGATIONS']=[];env['load_game']()
  self.assertFalse(f.errors);self.assertEqual(env['PEACE_OBLIGATIONS'],before);self.assertEqual(env['diplomacy_treaties']['1:2']['truce_until'],500)
 def test_malformed_saved_payment_rejects_before_changing_live_state(self):
  f=self.save_fixture();env=f.env;env['save_game']();payload=json.loads(f.path.read_text(encoding='utf-8'));payload['peace_obligations']=[{'payer':True}];f.path.write_text(json.dumps(payload),encoding='utf-8')
  before=copy.deepcopy((env['territory_owner'],env['player_treasury']));env['load_game']();self.assertTrue(f.errors);self.assertEqual((env['territory_owner'],env['player_treasury']),before)
 def test_engaged_bilateral_troops_return_home_without_extra_men(self):
  fixture=combat_fixture.CampaignCombatTests();fixture.setUp();self.addCleanup(fixture.doCleanups);env,s,a,b=fixture.fixture(attack=10,defense=10);fixture.dispatch(s,a);fixture.day(s)
  before=sum(army_men(r) for r in s.registry.records.values());p=prepare_military(s,dict(s.owners),dict(s.controllers),(1,2))
  self.assertEqual(p.orders,[]);self.assertEqual(p.registry.records[a].status,'stationed');self.assertEqual(p.registry.records[a].province,'A');self.assertEqual(sum(army_men(r) for r in p.registry.records.values()),before);self.assertEqual(p.campaign.battles['B']['status'],'resolved')
 def test_truce_blocks_backend_war_and_expires(self):
  source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8');names={'truce_active','set_relation','relation_key'};nodes=[n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name in names];env=dict(diplomacy_relations={'1:2':'neutral'},diplomacy_treaties={'1:2':{'truce_until':10}},turn_number=10)
  exec(compile(ast.Module(body=nodes,type_ignores=[]),'<actual diplomacy>','exec'),env);self.assertFalse(env['set_relation'](1,2,'war'));self.assertEqual(env['diplomacy_relations']['1:2'],'neutral');env['turn_number']=11;env['set_relation'](1,2,'war');self.assertEqual(env['diplomacy_relations']['1:2'],'war')

 def test_ceded_fort_garrison_becomes_visitor_with_same_wounds_and_ids(self):
  fixture=combat_fixture.CampaignCombatTests();fixture.setUp();self.addCleanup(fixture.doCleanups);env,state,a,b=fixture.fixture();state.fortified=lambda p:True
  state.registry.records[a].regiments[0]['men']=111;rid=state.campaign.assign_garrison(state,a)
  p=prepare_military(state,{'A':2,'B':2},{'A':2,'B':2},(1,2))
  detached=[r for army in p.registry.records.values() if army.status=='visiting' for r in army.regiments if r['regiment_id']==rid]
  self.assertEqual(len(detached),1);self.assertEqual(detached[0]['men'],111);self.assertEqual(p.campaign.garrisons['A']['regiments'],[])
 def test_third_party_combat_remains_active(self):
  fixture=combat_fixture.CampaignCombatTests();fixture.setUp();self.addCleanup(fixture.doCleanups);env,state,a,b=fixture.fixture(10,10);fixture.dispatch(state,a);fixture.day(state)
  third=state.registry._new(3,{'infantry':3},'visiting',province='B');state.registry.project(state.territories,state.armies,state.composition,state.hosts)
  p=prepare_military(state,dict(state.owners),dict(state.controllers),(1,2))
  self.assertEqual(p.campaign.battles['B']['status'],'active');self.assertEqual(p.orders[0]['status'],'engaged');self.assertTrue(p.at_war(1,3))
 def test_environment_also_changes_retreat_and_revoked_entry_return(self):
  fixture=combat_fixture.CampaignCombatTests();fixture.setUp();self.addCleanup(fixture.doCleanups);env,state,a,b=fixture.fixture(10,10);state.environment=lambda p:('Plains','Grassland');fixture.dispatch(state,a);fixture.day(state,9)
  ok,message=state.campaign.retreat(state,a,1,9,{'infantry':10});self.assertTrue(ok,message);self.assertEqual(state.orders[0]['travel_days'],8)
  env,state,a,b=fixture.fixture();state.environment=lambda p:('Plains','Grassland');fixture.dispatch(state,a);state.at_war=lambda a,b:False;fixture.day(state,9);self.assertEqual(state.orders[0]['travel_days'],8);self.assertEqual(state.orders[0]['arrival_turn'],17)
 def test_editor_environment_change_preserves_owner_and_good(self):
  from types import SimpleNamespace as NS
  source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8');tree=ast.parse(source)
  editor=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='open_map_editor');node=next(n for n in editor.body if isinstance(n,ast.FunctionDef) and n.name=='commit_fields')
  from core.map_data import parse_location_coordinates
  env=dict(parse_location_coordinates=parse_location_coordinates,current_name={'value':'A'},work_territories={'A':(1,2,'Europe')},work_neighbors={'A':set()},work_goods={'A':'iron'},work_owners={'A':1},work_environment={'A':('Plains','Grassland')},PLAYER_NAMES=['Neutral','France'],refresh_neighbor_list=lambda:None,draw_editor_map=lambda:None,neighbor_list=NS(curselection=lambda:()))
  for name,value in (('name_var','A'),('continent_var','Europe'),('x_var','1'),('y_var','2'),('owner_var','France'),('terrain_var','Hills'),('vegetation_var','Forest')):env[name]=NS(get=lambda v=value:v)
  exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual editor fields>','exec'),env)
  self.assertTrue(env['commit_fields']());self.assertEqual(env['work_owners']['A'],1);self.assertEqual(env['work_goods']['A'],'iron');self.assertEqual(env['work_environment']['A'],('Hills','Forest'))

  env['continent_var']=NS(get=lambda:'Sea Zone');env['x_var']=NS(get=lambda:'10.125');env['y_var']=NS(get=lambda:'0.25');env['work_goods']['A']='none'
  self.assertTrue(env['commit_fields']());self.assertEqual(env['work_territories']['A'],(10.125,.25,'Sea Zone'));self.assertEqual(env['work_environment']['A'],('Ocean','None'))
