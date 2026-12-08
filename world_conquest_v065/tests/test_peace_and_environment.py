import copy,json,unittest
from pathlib import Path
from core.peace_deals import empty_offer,preview,plan_settlement,pay_reparations,validate_obligations,prepare_military
from core.location_environment import edge_days
from core.map_data import read_map_records,read_location_environments
from core.movement import edge_travel_days,dispatch_army,route_remaining_days
from core.army_routes import order_route
from core.campaign_combat import CampaignCombat
from army_ui_fixture import army_ui_fixture
ROOT=Path(__file__).resolve().parents[1]
class PeaceTests(unittest.TestCase):
 def setUp(self):
  self.offer=empty_offer(1,2);self.args=dict(owners={'A':1,'B':2,'C':2,'D':2},controllers={'A':2,'B':1,'C':1,'D':3},treasury={'1':100,'2':100},stocks={'1':{'food':20},'2':{'food':20}},economy={},capitals={1:'A',2:'B'},at_war=lambda a,b:a!=b,score=60,exhaustion={})
 def test_preview_does_not_mutate_and_shows_both_values(self):
  before=copy.deepcopy(self.args);self.offer['concessions']['1']['gold']=20;self.offer['concessions']['2']['goods']={'food':2}
  result=preview(self.offer,**self.args);self.assertTrue(result['accepted']);self.assertEqual(self.args,before);self.assertEqual(result['values'][1],2)
 def test_only_selected_province_transfers_and_unselected_occupations_return(self):
  self.offer['concessions']['2']['provinces']=['B'];p=plan_settlement(self.offer,**self.args)
  self.assertEqual(p['owners'],dict(A=1,B=1,C=2,D=2));self.assertEqual(p['controllers'],dict(A=1,B=1,C=2,D=3))
 def test_bilateral_gold_and_goods_conserved(self):
  self.offer['concessions']['1'].update(gold=20,goods={'food':5});self.offer['concessions']['2'].update(gold=10,goods={'food':2});p=plan_settlement(self.offer,**self.args)
  self.assertEqual(sum(p['treasury'].values()),200);self.assertEqual(sum(s['food'] for s in p['stocks'].values()),40)
 def test_unavailable_funds_reject_without_mutation(self):
  before=copy.deepcopy(self.args);self.offer['concessions']['2']['gold']=101
  with self.assertRaises(ValueError):plan_settlement(self.offer,**self.args)
  self.assertEqual(self.args,before)
 def test_insufficient_score_rejects(self):
  self.args['score']=-100;self.assertFalse(preview(self.offer,**self.args)['accepted'])
  with self.assertRaises(ValueError):plan_settlement(self.offer,**self.args)
 def test_unoccupied_or_third_party_provinces_reject(self):
  for province in ('A','D','unknown'):
   self.offer['concessions']['2']['provinces']=[province]
   with self.assertRaises(ValueError):plan_settlement(self.offer,**self.args)
 def test_duplicate_and_bool_values_reject(self):
  for field,value in (('gold',True),('months',61),('goods',{'food':21}),('provinces',['B','B'])):
   offer=empty_offer(1,2);offer['concessions']['2'][field]=value
   with self.assertRaises(ValueError):preview(offer,**self.args)
 def test_fractional_treasury_installments_remain_saveable(self):
  o=[dict(payer=1,recipient=2,amount=10,remaining=2,next_month=20,paid=0,arrears=0)];money={'1':4.73,'2':5.29}
  self.assertEqual(pay_reparations(o,money,20),[(1,2,4)])
  self.assertEqual(money,{'1':.73,'2':9.29})
  self.assertEqual(o[0]['arrears'],6)
  self.assertEqual(validate_obligations(json.loads(json.dumps(o)),3),o)
  self.assertEqual(pay_reparations(o,money,20),[])
  self.assertAlmostEqual(sum(money.values()),10.02)
 def test_installments_transfer_actual_money_once_and_record_arrears(self):
  o=[dict(payer=1,recipient=2,amount=10,remaining=2,next_month=20,paid=0,arrears=0)];money={'1':4,'2':5}
  self.assertEqual(pay_reparations(o,money,20),[(1,2,4)]);self.assertEqual(sum(money.values()),9);self.assertEqual(o[0]['arrears'],6)
  self.assertEqual(pay_reparations(o,money,20),[]);money['1']=12;pay_reparations(o,money,21);self.assertEqual(money['1'],2);self.assertEqual(o[0]['remaining'],0)
  self.assertEqual(validate_obligations(json.loads(json.dumps(o)),3),o)
 def test_invalid_saved_obligation_rejects(self):
  with self.assertRaises(ValueError):validate_obligations([dict(payer=1,recipient=1)],3)
 def military(self):
  env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);s=env['_movement_state']();s.owners['B']=s.controllers['B']=2;s.at_war=lambda a,b:a!=b;s.campaign=CampaignCombat();return s
 def test_military_settlement_preserves_men_ids_and_other_wars(self):
  s=self.military();before=copy.deepcopy(s.registry.to_payload());men=sum(r['men'] for a in s.registry.records.values() for r in a.regiments)
  prepared=prepare_military(s,dict(s.owners),{'A':2,'B':2},(1,2))
  self.assertEqual(s.registry.to_payload(),before);self.assertEqual(sum(r['men'] for a in prepared.registry.records.values() for r in a.regiments),men)
  self.assertEqual(set(prepared.registry.records),set(s.registry.records));self.assertFalse(prepared.at_war(1,2));self.assertTrue(prepared.at_war(1,3))
 def test_home_departure_into_former_enemy_is_cancelled_after_peace(self):
  s=self.military();key=s.registry.primary_id('A');dispatch_army(s,key,'B',owner=1,turn=1,unit_days={'infantry':10});s.orders[0]['waypoints']=['A']
  p=prepare_military(s,dict(s.owners),dict(s.controllers),(1,2))
  self.assertEqual(p.registry.records[key].status,'stationed');self.assertEqual(p.registry.records[key].province,'A');self.assertEqual(p.orders,[])

class EnvironmentTests(unittest.TestCase):
 def test_flat_grassland_twenty_percent_faster(self):self.assertEqual(edge_days(10,('Plains','Grassland'),('Plains','Grassland')),8)
 def test_both_endpoints_symmetric_and_vegetation_matters(self):
  flat=('Plains','Grassland');rough=('Mountains','Jungle')
  self.assertEqual(edge_days(10,flat,rough),edge_days(10,rough,flat));self.assertGreater(edge_days(10,flat,rough),edge_days(10,flat,flat))
  self.assertEqual(edge_days(1,flat,flat),1)
 def test_all_map_locations_have_valid_explicit_environments(self):
  for path in (ROOT/'maps').glob('*/wc_world_map.txt'):
   rows=read_map_records(path)[2];env=read_location_environments(path);self.assertEqual(len(rows),len(env))
   for row in rows:
    self.assertIn(row[0],env)
    if row[1]=='Sea Zone':self.assertEqual(env[row[0]],('Ocean','None'))
 def test_actual_adapter_dispatch_uses_slowest_unit_and_endpoint_effects(self):
  env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);state=env['_movement_state']();state.environment=lambda p:('Plains','Grassland');key=state.registry.primary_id('A')
  ok,result=dispatch_army(state,key,'B',owner=1,turn=1,unit_days={'infantry':10,'cavalry':5,'artillery':15});self.assertTrue(ok,result);self.assertEqual(result['travel_days'],8)
 def test_future_eta_sums_each_different_leg(self):
  env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);state=env['_movement_state']();state.environment=lambda p:('Mountains','Forest') if p=='B' else ('Plains','Grassland');key=state.registry.primary_id('A')
  order=dict(army_id=key,composition={'infantry':3},target='B',arrival_turn=20,waypoints=['A','B'])
  expected=15+2*edge_travel_days(state,'A','B',{'infantry':3},{'infantry':10})
  self.assertEqual(route_remaining_days(state,order,5,{'infantry':10}),expected)
