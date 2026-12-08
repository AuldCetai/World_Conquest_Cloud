"""Current growth, battle accounting, surrender and posted-market regressions."""
import copy,unittest
from core.development import growth_rate,project,describe
from core.goods_market import NATURAL_GOODS,raw_yields
from core.ai_peace import PeaceAI,province_desire,build_ai_offer
from core.peace_deals import empty_offer,preview,plan_settlement
from core.regional_markets import MarketSystem
from core.battle_reports import daily_report,split_losses
import test_campaign_combat as combat_tests
from core.campaign_combat import CampaignCombat

class DevelopmentTests(unittest.TestCase):
 def test_projection_matches_repeated_monthly_updates(self):
  level,progress=2,.94
  for _ in range(12):
   progress+=growth_rate('Agriculture','Agriculture',70)
   if progress>=1:level+=1;progress-=1
  self.assertEqual(project(2,.94,'Agriculture','Agriculture',70,12),(level,progress))
 def test_focus_and_cap_and_dynamic_text(self):
  self.assertGreater(growth_rate('Agriculture','Agriculture',50),growth_rate('Infrastructure','Agriculture',50))
  self.assertEqual(project(10,.1,'Agriculture','Agriculture',100,12),(10,.1))
  self.assertIn('Projected 12 months',describe({'development':{'Agriculture':2}},'Agriculture',50))

class SurrenderTests(unittest.TestCase):
 def observe(self,state,day,men=0,captor=1):return state.observe(day,[2],lambda p:men,{2:'B'},{'B':captor},lambda a,b:a!=b)
 def test_three_elapsed_days_and_duplicate_clock(self):
  s=PeaceAI()
  for day in (10,11,12):self.assertEqual(self.observe(s,day),[])
  self.assertEqual(self.observe(s,13),[(1,2)]);self.assertEqual(self.observe(s,13),[]);self.assertTrue(s.unconditional(1,2))
 def test_recovery_and_changed_captor_restart_timer(self):
  s=PeaceAI();self.observe(s,10);self.observe(s,11,men=200);self.observe(s,12);self.observe(s,13,captor=3)
  self.assertEqual(self.observe(s,15,captor=3),[]);self.assertEqual(self.observe(s,16,captor=3),[(3,2)])
 def test_roundtrip_and_invalid_future_clock(self):
  s=PeaceAI();self.observe(s,10);p=s.to_payload();self.assertEqual(PeaceAI.from_payload(p,4).to_payload(),p)
  p['defeated_since']['2']['since']=11
  with self.assertRaises(ValueError):PeaceAI.from_payload(p,4)
 def args(self):return dict(owners={'A':1,'B':2,'C':2},controllers={'A':1,'B':1,'C':2},treasury={'1':100,'2':100},stocks={'1':{},'2':{}},economy={'B':{'base_income':5,'development':{'Infrastructure':3}},'C':{}},capitals={1:'A',2:'C'},at_war=lambda a,b:a!=b,score=20,exhaustion={})
 def test_richer_development_has_higher_desire_and_treaty_cost(self):
  args=self.args();self.assertGreater(province_desire(1,'B',args['owners'],{},args['economy'],{},args['stocks']),province_desire(1,'C',args['owners'],{},args['economy'],{},args['stocks']))
  offer=empty_offer(1,2);offer['concessions']['2']['provinces']=['B'];r=preview(offer,**args);self.assertEqual(r['costs'][2]['provinces']['B'],23.5)
 def test_unconditional_allows_unoccupied_loser_provinces_and_fixed_truce(self):
  args=self.args();offer=build_ai_offer(1,2,{},unconditional=True,**args);self.assertEqual(set(offer['concessions']['2']['provinces']),{'B','C'})
  plan=plan_settlement(offer,unconditional=True,**args);self.assertEqual(plan['owners']['C'],1)
  offer['truce_days']=365
  with self.assertRaises(ValueError):preview(offer,unconditional=True,**args)
 def test_third_party_occupation_cannot_be_demanded(self):
  args=self.args();args['controllers']['C']=3;offer=build_ai_offer(1,2,{},unconditional=True,**args);self.assertNotIn('C',offer['concessions']['2']['provinces'])
 def test_fractional_treasury_produces_valid_whole_ducat_offers(self):
  for balance in (0.,.99,3.99,4.01,100.,100.37,987.65):
   for forced in (False,True):
    with self.subTest(balance=balance,forced=forced):
     args=self.args();args['treasury']['2']=balance
     offer=build_ai_offer(1,2,{},unconditional=forced,**args)
     self.assertIsNotNone(offer)
     gold=offer['concessions']['2']['gold'];self.assertIs(type(gold),int)
     self.assertLessEqual(gold,balance//4)
     self.assertTrue(preview(offer,unconditional=forced,**args)['accepted'])

class OpenMarketTests(unittest.TestCase):
 def setUp(self):
  self.s=MarketSystem();self.t={p:(0,0,'Europe') for p in 'ABC'};self.n={'A':['B'],'B':['A','C'],'C':['B']};self.o=dict(A=1,B=2,C=3);self.e={p:{'buildings':['Market'],'development':{'Infrastructure':1}} for p in self.t};self.a={str(i):{'food':20} for i in (1,2,3)};self.gold={str(i):100 for i in (1,2,3)}
  self.s.rebuild(self.t,self.n,self.o,self.o,self.e,{1:'A',2:'B',3:'C'},self.a);self.s.project(self.a)
 def key(self,p):return self.s.assignment[p]
 def post(self,p='B',amount=5):
  ok,k=self.s.post_offer(self.key(p),'food',amount,3,self.o[p],1);self.assertTrue(ok);return k
 def test_only_neighbouring_posted_goods_are_visible_and_peaceful(self):
  near=self.post();far=self.post('C');self.assertEqual([x['id'] for x in self.s.board(self.key('A'),self.n,lambda a,b:False)],[near]);self.assertEqual(self.s.board(self.key('A'),self.n,lambda a,b:True),[])
  self.assertFalse(self.s.purchase_offer(far,self.key('A'),1,self.gold,self.a,1,self.n,lambda a,b:False)[0])
 def test_purchase_conserves_goods_gold_and_reduces_listing(self):
  k=self.post();self.assertTrue(self.s.purchase_offer(k,self.key('A'),2,self.gold,self.a,1,self.n,lambda a,b:False)[0]);self.assertEqual(self.s.listings[k]['quantity'],3);self.assertEqual(sum(self.gold.values()),300);self.assertEqual(sum(s['food'] for s in self.a.values()),60);self.assertEqual(self.gold['1'],94)
 def test_overselling_and_unfunded_purchase_are_atomic(self):
  k=self.post(amount=20);self.assertFalse(self.s.post_offer(self.key('B'),'food',1,3,2,1)[0]);self.gold['1']=0;before=copy.deepcopy((self.s.to_payload(),self.a,self.gold));self.assertFalse(self.s.purchase_offer(k,self.key('A'),1,self.gold,self.a,1,self.n,lambda a,b:False)[0]);self.assertEqual((self.s.to_payload(),self.a,self.gold),before)
 def test_spending_trims_offers_and_capture_hides_them(self):
  k=self.post(amount=20);self.a['2']['food']=2;self.s.sync(self.a);self.assertEqual(self.s.listings[k]['quantity'],2)
  self.o['B']=1;self.s.rebuild(self.t,self.n,self.o,self.o,self.e,{1:'A',3:'C'},self.a);self.assertNotIn(k,self.s.listings)
 def test_fractional_raw_production_survives_save_and_is_not_rounded_away(self):
  yields=raw_yields('food',2);self.assertEqual(set(yields),set(NATURAL_GOODS));self.assertEqual(raw_yields(None,2),{})
  for _ in range(5):self.s.produce(1,{'A':yields},yields,self.a)
  self.s=MarketSystem.from_payload(self.s.to_payload(),self.t,4,self.a)
  for _ in range(5):self.s.produce(1,{'A':yields},yields,self.a)
  self.assertEqual(self.a['1']['food'],40)
  for good in NATURAL_GOODS:
   if good!='food':self.assertEqual(self.a['1'][good],int(10*yields[good]+1e-9))
  self.assertEqual(self.a['1']['tools'],0)
 def test_listings_and_carries_roundtrip_validation(self):
  self.post();p=self.s.to_payload();self.assertEqual(MarketSystem.from_payload(p,self.t,4,self.a).to_payload(),p)
  p['production_carries']={'1':{'food':float('nan')}}
  with self.assertRaises(ValueError):MarketSystem.from_payload(p,self.t,4,self.a)

class BattleReportTests(unittest.TestCase):
 def test_actual_losses_equal_inflicted_including_overkill_and_save(self):
  f=combat_tests.CampaignCombatTests();self.addCleanup(f.doCleanups);env,s,a,b=f.fixture(3,1,10);f.dispatch(s,a);f.day(s)
  battle=s.campaign.battles['B'];self.assertEqual(sum(battle['total_losses'].values()),sum(battle['total_inflicted'].values()))
  for h in battle['history']:self.assertEqual(sum(h['losses_by_owner'].values()),sum(h['inflicted_by_owner'].values()))
  text=daily_report(battle,s.registry,['Neutral','Red','Blue'],11,'B');self.assertIn('D10=',text);self.assertIn('morale',text);self.assertIn('total battle losses',text)
  payload=s.campaign.to_payload();self.assertEqual(CampaignCombat.from_payload(payload,s.registry,s.territories).to_payload(),payload)
 def test_exact_integer_attribution(self):self.assertEqual(sum(split_losses(3,{1:20,2:5}).values()),3)

class LivePeaceAdapterTests(unittest.TestCase):
 def fixture(self,player=1):
  import ast
  from types import SimpleNamespace
  from pathlib import Path
  env=dict(PLAYER=player,ACTIVE_AI_COUNT=3,AI_PLAYERS=[2,3],PEACE_AI=PeaceAI(),turn_number=40,
   country_capital=lambda p:('',{1:'A',2:'B',3:'C'}.get(p,'')),territory_controller={'A':1,'B':3,'C':3},military_men=lambda p:0 if p==2 else 600,
   at_war=lambda a,b:{a,b}=={2,3},PLAYER_NAMES=['Neutral','Player','Loser','Victor'],log=lambda text:None,
   WAR_CAMPAIGN=SimpleNamespace(wars={'2-3':dict(active=True,sides=[2,3],start_turn=1)},exhaustion={}),
   NEIGHBORS={},war_score_for=lambda a,b:-30 if a==2 else 30)
  calls=[];pauses=[];queued=[]
  args=dict(owners={'A':1,'B':2,'C':3},controllers=env['territory_controller'],treasury={'1':100,'2':100,'3':100},stocks={'1':{},'2':{},'3':{}},economy={},capitals={1:'A',2:'B',3:'C'},at_war=env['at_war'],exhaustion={})
  env.update(_peace_arguments=lambda:args,build_ai_offer=build_ai_offer,settle_peace_offer=lambda offer,**kw:calls.append((offer,kw)),set_game_speed=pauses.append,root=SimpleNamespace(after_idle=queued.append),open_surrender_terms=lambda p:None)
  tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='process_ai_peace')
  exec(compile(ast.Module(body=[node],type_ignores=[]),'<live peace AI>','exec'),env)
  return env,calls,pauses,queued
 def test_ai_victor_settles_automatically_without_pausing_player(self):
  env,calls,pauses,queued=self.fixture()
  for turn in (40,41,42,43):env['turn_number']=turn;env['process_ai_peace']()
  forced=[(o,k) for o,k in calls if k['unconditional']];self.assertTrue(forced);self.assertEqual(forced[-1][0]['parties'],[3,2]);self.assertEqual(forced[-1][0]['truce_days'],730);self.assertEqual(pauses,[]);self.assertEqual(queued,[])
 def test_player_victor_pauses_and_queues_builder_without_auto_settlement(self):
  env,calls,pauses,queued=self.fixture(player=3)
  for turn in (40,41,42,43):env['turn_number']=turn;env['process_ai_peace']()
  self.assertEqual(pauses,['Paused']);self.assertEqual(len(queued),1);self.assertEqual(calls,[])
 def test_ordinary_ai_peace_uses_same_offer_model(self):
  env,calls,pauses,queued=self.fixture();env['military_men']=lambda p:600;env['turn_number']=44;env['process_ai_peace']()
  self.assertEqual(len(calls),1);self.assertFalse(calls[0][1]['unconditional']);self.assertEqual(pauses,[])
