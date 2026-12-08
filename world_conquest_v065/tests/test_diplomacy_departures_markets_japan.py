import ast,copy,json,unittest
from pathlib import Path
from datetime import date
from types import SimpleNamespace as NS
from core.regional_markets import MarketSystem
from core.goods_market import PRICES
from core.movement import dispatch_army,resolve_arrivals
from core.campaign_combat import CampaignCombat
from core.tactical_visuals import tactical_contacts
from core.province_changes import ProvinceChangeFeed
from army_ui_fixture import army_ui_fixture
import test_finance_and_campaign_integration as finance
ROOT=Path(__file__).resolve().parents[1]
SOURCE=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8')
def functions(names,env):
 nodes=[n for n in ast.parse(SOURCE).body if isinstance(n,ast.FunctionDef) and n.name in names];exec(compile(ast.Module(body=nodes,type_ignores=[]),'<current main>','exec'),env)
class DiplomacyTargetTests(unittest.TestCase):
 def env(self):
  env=dict(PLAYER=0,ACTIVE_AI_COUNT=3,PLAYER_NAMES=['Player','Sweden','France','Ottomans'],diplomacy_target_var=None);functions({'run_province_diplomacy','selected_diplomacy_target'},env);return env
 def test_never_falls_back_to_sweden_without_target(self):self.assertIsNone(self.env()['selected_diplomacy_target']())
 def test_clicked_owner_wins_without_management_or_with_another_selection(self):
  env=self.env()
  for variable in (None,NS(get=lambda:'Sweden')):
   env['diplomacy_target_var']=variable
   self.assertEqual(env['run_province_diplomacy'](3,env['selected_diplomacy_target']),3)
   self.assertIsNone(env.get('_DIPLOMACY_ACTION_TARGET'))
 def test_nested_actions_restore_context_and_exceptions_do_not_leak(self):
  env=self.env();seen=[]
  def outer():
   seen.append(env['selected_diplomacy_target']());env['run_province_diplomacy'](3,lambda:seen.append(env['selected_diplomacy_target']()));seen.append(env['selected_diplomacy_target']())
  env['run_province_diplomacy'](2,outer);self.assertEqual(seen,[2,3,2])
  with self.assertRaises(RuntimeError):env['run_province_diplomacy'](2,lambda:(_ for _ in ()).throw(RuntimeError()))
  self.assertIsNone(env['selected_diplomacy_target']())
 def test_inactive_and_own_targets_cannot_run_action(self):
  env=self.env();calls=[]
  for owner in (0,4,None):env['run_province_diplomacy'](owner,lambda:calls.append(owner))
  self.assertFalse(calls)

class PendingDepartureTests(unittest.TestCase):
 def state(self):
  env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);s=env['_movement_state']();s.owners['B']=s.controllers['B']=2;s.registry.records[s.registry.primary_id('B')].owner=2;s.at_war=lambda a,b:a!=b;s.campaign=CampaignCombat();s.roll=lambda a,b:1;s.terrain=lambda p:{}
  s.territories['C']=(100,100,'Europe');s.owners['C']=s.controllers['C']=2;s.neighbors['B'].append('C');s.neighbors['C']=['B'];s.armies['C']=0;s.composition['C']={'infantry':0,'cavalry':0,'artillery':0};s.registry.project(s.territories,s.armies,s.composition,s.hosts)
  return s,s.registry.primary_id('A'),s.registry.primary_id('B')
 def test_departing_defender_fights_before_its_arrival_day(self):
  s,a,b=self.state();dispatch_army(s,b,'C',owner=2,turn=1,unit_days={'infantry':10});dispatch_army(s,a,'B',owner=1,turn=1,unit_days={'infantry':5})
  resolve_arrivals(s,turn=6,unit_days={'infantry':5},default_owner=1)
  battle=s.campaign.battles['B'];self.assertIn(a,battle['participants']);self.assertIn(b,battle['participants']);self.assertEqual(s.registry.records[b].province,'B');self.assertNotIn(b,[o['army_id'] for o in s.orders]);self.assertEqual(battle['last_round'],'Dusk')
 def test_contact_prediction_includes_pending_departures(self):
  s,a,b=self.state();dispatch_army(s,b,'C',owner=2,turn=1,unit_days={'infantry':10});dispatch_army(s,a,'B',owner=1,turn=1,unit_days={'infantry':5})
  current,predicted=tactical_contacts(s.registry,s.orders,s.at_war);self.assertIn('B',predicted);self.assertNotIn('B',current)
 def test_normal_departure_does_not_arrive_or_duplicate_early(self):
  s,a,b=self.state();before=sum(r['men'] for army in s.registry.records.values() for r in army.regiments);dispatch_army(s,b,'C',owner=2,turn=1,unit_days={'infantry':10});resolve_arrivals(s,turn=10,unit_days={'infantry':10},default_owner=1)
  self.assertEqual(s.registry.records[b].status,'moving');self.assertEqual(sum(r['men'] for army in s.registry.records.values() for r in army.regiments),before)
  resolve_arrivals(s,turn=11,unit_days={'infantry':10},default_owner=1);self.assertEqual(s.registry.records[b].province,'C')
 def test_arrival_day_is_a_simultaneous_departure_boundary(self):
  s,a,b=self.state();dispatch_army(s,b,'C',owner=2,turn=1,unit_days={'infantry':5});dispatch_army(s,a,'B',owner=1,turn=1,unit_days={'infantry':5});resolve_arrivals(s,turn=6,unit_days={'infantry':5},default_owner=1)
  self.assertNotIn('B',s.campaign.battles);self.assertEqual(s.registry.records[b].province,'C')

 def test_retreating_army_keeps_countdown_under_origin_contact(self):
  s,a,b=self.state();dispatch_army(s,a,'B',owner=1,turn=1,unit_days={'infantry':5});resolve_arrivals(s,turn=6,unit_days={'infantry':5},default_owner=1)
  ok,message=s.campaign.retreat(s,a,1,6,{'infantry':5});self.assertTrue(ok,message);deadline=next(o for o in s.orders if o['army_id']==a)['arrival_turn']
  resolve_arrivals(s,turn=7,unit_days={'infantry':5},default_owner=1);order=next(o for o in s.orders if o['army_id']==a);self.assertEqual(order['arrival_turn'],deadline);self.assertEqual(order['status'],'returning');self.assertFalse(s.campaign.retreat(s,a,1,7,{'infantry':5})[0])

class RegionalMarketTests(unittest.TestCase):
 def setUp(self):
  self.system=MarketSystem();self.territories={p:(0,0,'Europe') for p in 'ABCD'};self.neighbors={'A':['B'],'B':['A'],'C':[],'D':[]};self.owners=dict(A=1,B=1,C=1,D=2);self.economy={p:dict(buildings=['Market'] if p in 'ACD' else [],development={'Infrastructure':1}) for p in 'ABCD'};self.accounts={'1':dict(food=30,wood=10,iron=6),'2':dict(food=25)};self.treasury={'1':100,'2':100};self.rebuild();self.system.project(self.accounts)
 def rebuild(self):self.system.rebuild(self.territories,self.neighbors,self.owners,self.owners,self.economy,{1:'A',2:'D'},self.accounts)
 def key(self,p):return self.system.assignment[p]
 def test_disconnected_regions_have_distinct_centres_and_ledgers(self):
  self.assertEqual(self.key('A'),self.key('B'));self.assertNotEqual(self.key('A'),self.key('C'));self.assertEqual(self.system.markets[self.key('A')]['centre'],'A');self.assertEqual(self.accounts['1']['food'],30);self.assertEqual(sum(m['stock']['food'] for m in self.system.owned(1)),30)
 def test_production_is_deposited_at_its_local_market(self):
  a,c=self.key('A'),self.key('C');before=self.system.markets[a]['stock']['food'];self.system.produce(1,{'C':{'food':5}},{'food':5},self.accounts)
  self.assertEqual(self.system.markets[a]['stock']['food'],before);self.assertEqual(self.accounts['1']['food'],35)
 def test_scarcity_sets_different_regional_prices(self):
  a,c=self.key('A'),self.key('C');self.system.markets[a]['stock']['food']=0;self.system.markets[c]['stock']['food']=100;self.assertGreater(self.system.price(a,'food','buy'),self.system.price(c,'food','buy'))
 def test_national_spending_reconciles_without_creating_stock(self):
  self.accounts['1']['food']-=7;self.system.sync(self.accounts);self.assertEqual(sum(m['stock']['food'] for m in self.system.owned(1)),23);before=self.system.to_payload();self.system.sync(self.accounts);self.assertEqual(before,self.system.to_payload())
 def test_trade_conserves_goods_gold_and_uses_both_capacities(self):
  a,d=self.key('A'),self.key('D');before=sum(m['stock']['food'] for m in self.system.markets.values());self.assertTrue(self.system.exchange(a,d,'food',3,5,self.treasury,self.accounts,1,lambda a,b:False)[0]);self.assertEqual(sum(self.treasury.values()),200);self.assertEqual(sum(m['stock']['food'] for m in self.system.markets.values()),before);self.assertEqual(self.system.markets[a]['used'],3);self.assertEqual(self.system.markets[d]['used'],3)
 def test_failed_wartime_trade_is_atomic(self):
  before=copy.deepcopy((self.system.to_payload(),self.treasury,self.accounts));self.assertFalse(self.system.exchange(self.key('A'),self.key('D'),'food',3,5,self.treasury,self.accounts,1,lambda a,b:True)[0]);self.assertEqual((self.system.to_payload(),self.treasury,self.accounts),before)
 def test_local_throughput_exhausts_then_resets_next_month(self):
  a,d=self.key('A'),self.key('D');self.system.markets[d]['used']=self.system.markets[d]['capacity'];self.system.markets[d]['month']=1;self.assertEqual(self.system.available(d,'food',1),0);self.assertGreater(self.system.available(d,'food',2),0)
 def test_domestic_shipment_moves_only_regional_goods(self):
  a,c=self.key('A'),self.key('C');stock=self.system.markets[c]['stock']['food'];before=copy.deepcopy((self.treasury,self.accounts));self.assertTrue(self.system.exchange(c,a,'food',2,0,self.treasury,self.accounts,1,lambda a,b:False)[0]);self.assertEqual(self.system.markets[c]['stock']['food'],stock+2);self.assertEqual((self.treasury,self.accounts),before)
 def test_workshops_need_local_inputs_and_facility(self):
  self.economy['C']['buildings'].append('Smithy')
  c=self.key('C');m=self.system.markets[c];m['stock']['iron']=0;self.system.project(self.accounts);self.assertFalse(self.system.craft(c,'tools',1,self.treasury,self.accounts,self.economy)[0]);m['stock']['iron']=1;m['stock']['wood']=1;self.system.project(self.accounts);self.assertTrue(self.system.craft(c,'tools',1,self.treasury,self.accounts,self.economy)[0]);self.assertEqual(m['stock']['tools'],1)
 def test_capture_and_component_rebuild_conserve_original_national_stock(self):
  before=copy.deepcopy(self.accounts);self.owners['A']=2;self.rebuild();self.assertEqual(self.accounts,before);self.system.project(self.accounts);self.assertEqual(self.accounts,before)
 def test_roundtrip_and_corrupt_inventory_rejection(self):
  payload=self.system.to_payload();restored=MarketSystem.from_payload(payload,self.territories,3,self.accounts);self.assertEqual(restored.to_payload(),payload)
  payload['markets'][self.key('A')]['stock']['food']+=1
  with self.assertRaises(ValueError):MarketSystem.from_payload(payload,self.territories,3,self.accounts)
 def test_current_main_adapter_executes_real_regional_trade_and_ownership_invalidation(self):
  f=finance.FinanceCampaignIntegrationTests();env=f.market();self.addCleanup(f.doCleanups)
  functions({'ensure_market_state','selected_market','market_month'},env);env.update(MARKET_ENGINE=MarketSystem(),campaign_date=lambda:date(1400,1,1),country_capital=lambda p:('','A' if p==1 else 'B'))
  env['territory_owner']['B']=env['territory_controller']['B']=2;engine=env['ensure_market_state']();env['refresh_ai_offers'](2);self.assertTrue(env['buy_market_offer'](1,next(k for k,o in engine.listings.items() if o['owner']==2 and o['good']=='food'),2)[0]);self.assertEqual(env['player_resources']['1']['food'],12)
  self.assertTrue(env['post_market_offer'](1,'food',12,3)[0]);self.assertEqual(env['player_resources']['1']['food'],12)
  env['territory_owner']['B']=env['territory_controller']['B']=1;env['ensure_market_state']();self.assertEqual(engine.markets[engine.assignment['B']]['owner'],1);self.assertEqual(engine.board(engine.primary(1),env['NEIGHBORS'],env['at_war']),[])

 def test_market_centre_relocation_does_not_reset_monthly_usage(self):
  a=self.key('A');self.system.markets[a]['used']=9;self.system.markets[a]['month']=123
  self.economy['B']['buildings']=['Market'];self.system.preferred={'1':['B']};self.rebuild();new=self.key('B')
  self.assertEqual(self.system.markets[new]['centre'],'B');self.assertEqual(self.system.markets[new]['used'],9);self.assertEqual(self.system.markets[new]['month'],123)
 def test_new_centres_keep_identifiers_after_save_roundtrip(self):
  restored=MarketSystem.from_payload(self.system.to_payload(),self.territories,3,self.accounts);ids=set(restored.markets);self.neighbors['A'].remove('B');self.neighbors['B'].remove('A');restored.rebuild(self.territories,self.neighbors,self.owners,self.owners,self.economy,{1:'A',2:'D'},self.accounts)
  self.assertEqual(len(restored.markets),4);self.assertEqual(len(set(restored.markets)),4);self.assertTrue(ids&set(restored.markets))

 def test_rebuild_does_not_spread_trade_clocks_to_unrelated_markets(self):
  a,c=self.key('A'),self.key('C');self.system.markets[a].update(used=2,month=16801);before=self.system.to_payload();self.rebuild();self.assertEqual(self.system.to_payload(),before);self.assertEqual(self.system.markets[c]['month'],-1)

class TacticalMarketOrderTests(unittest.TestCase):
 def test_added_market_markers_use_full_rebuild_order_without_replacing_ids(self):
  from core.tactical_visuals import TacticalCanvasLayer
  from test_province_refresh import FakeCanvas
  class Canvas(FakeCanvas):
   def tag_raise(self,item):self.raised.append(item)
  canvas=Canvas();canvas.raised=[];layer=TacticalCanvasLayer();center=lambda p:(10,10)
  layer.refresh(canvas,set(),set(),set(),center,1,(0,0),markets={'B'});old=layer.entries[('market','B')]['ids'];canvas.raised.clear()
  layer.refresh(canvas,set(),set(),set(),center,1,(0,0),markets={'A','B'})
  self.assertEqual(layer.entries[('market','B')]['ids'],old)
  expected=[item for key in sorted(layer.entries) for item in layer.entries[key]['ids']];self.assertEqual(canvas.raised,expected)
  canvas.raised.clear();layer.refresh(canvas,set(),set(),set(),center,1,(0,0),markets={'A','B'});self.assertEqual(canvas.raised,[])

 def test_fast_tactical_refresh_uses_current_market_topology(self):
  calls=[];current=NS(markets={'new':dict(centre='B',owner=1)})
  env=dict(TACTICAL_CANVAS_LAYER=NS(refresh=lambda *a,**kw:calls.append(kw)),MARKET_ENGINE=NS(markets={}),ensure_market_state=lambda:current,
   map_mode_var=NS(get=lambda:'Markets'),territory_economy={},TERRITORIES={'A':(0,0,'Europe'),'B':(10,0,'Europe')},pending_movement_orders=[],ACTIVE_AI_COUNT=2,canvas=None,territory_center=lambda p:(0,0),MAP_ZOOM=1,MAP_PAN_X=0,MAP_PAN_Y=0,_restore_map_overlay_order=lambda:None,_map_visible_bounds=lambda:(-10,-10,100,100))
  functions({'_refresh_tactical_overlays'},env);env['_refresh_tactical_overlays']();self.assertEqual(calls[0]['markets'],{'B'});env['map_mode_var']=NS(get=lambda:'Political');env['_refresh_tactical_overlays']();self.assertEqual(calls[-1]['markets'],set())
