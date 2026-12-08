"""Conservation and bounded work for market performance refactors."""
import copy,random,unittest
from unittest.mock import patch
from core.regional_markets import allocation,MarketSystem
from core.goods_market import PRICES
import test_growth_reports_peace_open_market as markets

class AllocationEfficiencyTests(unittest.TestCase):
 def test_randomized_results_match_largest_remainder_reference(self):
  rng=random.Random(108)
  for _ in range(250):
   total=rng.randrange(10000);weights={str(i):rng.randrange(20) for i in range(rng.randrange(1,40))}
   denominator=sum(weights.values()) or len(weights)
   raw={k:total*(v if sum(weights.values()) else 1)/denominator for k,v in weights.items()};expected={k:int(v) for k,v in raw.items()}
   for key in sorted(raw,key=lambda k:(-(raw[k]-expected[k]),str(k)))[:total-sum(expected.values())]:expected[key]+=1
   self.assertEqual(allocation(total,weights),expected);self.assertEqual(sum(expected.values()),total)
  self.assertEqual(allocation(20,{}),{})
 def test_weight_values_are_not_rescanned_for_each_recipient(self):
  class Weights(dict):
   calls=0
   def values(self):self.calls+=1;return super().values()
  weights=Weights({str(i):i%7 for i in range(1000)});self.assertEqual(sum(allocation(1000,weights).values()),1000);self.assertEqual(weights.calls,1)
 def test_zero_weight_fallback_and_deterministic_ties(self):
  self.assertEqual(allocation(2,{'B':0,'A':0,'C':0}),{'B':1,'A':1,'C':0})

class MarketEfficiencyTests(unittest.TestCase):
 def fixture(self):
  f=markets.OpenMarketTests();f.setUp();return f
 def test_purchase_validates_one_offer_without_copying_board(self):
  f=self.fixture();key=f.post();before=sum(f.gold.values())
  with patch.object(f.s,'board',side_effect=AssertionError('Purchase must not materialize every offer')):
   self.assertTrue(f.s.purchase_offer(key,f.key('A'),2,f.gold,f.a,1,f.n,lambda a,b:False)[0])
  self.assertEqual(sum(f.gold.values()),before);self.assertEqual(f.s.listings[key]['quantity'],3)
 def test_single_offer_validation_still_blocks_hostility_and_distance_atomically(self):
  f=self.fixture();key=f.post('C');before=copy.deepcopy((f.a,f.gold,f.s.to_payload()))
  self.assertFalse(f.s.purchase_offer(key,f.key('A'),1,f.gold,f.a,1,f.n,lambda a,b:False)[0]);self.assertEqual((f.a,f.gold,f.s.to_payload()),before)
  key=f.post();before=copy.deepcopy((f.a,f.gold,f.s.to_payload()))
  self.assertFalse(f.s.purchase_offer(key,f.key('A'),1,f.gold,f.a,1,f.n,lambda a,b:True)[0]);self.assertEqual((f.a,f.gold,f.s.to_payload()),before)
 def test_projection_is_single_pass_and_preserves_unrelated_account_fields(self):
  f=self.fixture();f.a['1']['custom']=17;expected={owner:{g:sum(m['stock'][g] for m in f.s.markets.values() if m['owner']==int(owner)) for g in PRICES} for owner in f.a}
  with patch.object(f.s,'owned',side_effect=AssertionError('Projection must not rescan markets for every good')):f.s.project(f.a)
  for owner in f.a:
   for good in PRICES:self.assertEqual(f.a[owner][good],expected[owner][good])
  self.assertEqual(f.a['1']['custom'],17)
 def test_multiple_component_rebuild_preserves_ledgers_offers_and_clock(self):
  f=self.fixture();f.post();m=f.s.markets[f.key('B')];m.update(used=2,month=16801);before=f.s.to_payload()
  f.s.rebuild(f.t,f.n,f.o,f.o,f.e,{1:'A',2:'B',3:'C'},f.a)
  self.assertEqual(f.s.to_payload(),before)

class DiagnosticTravelTests(unittest.TestCase):
 def test_benchmark_uses_live_slowest_unit_and_endpoint_environment_rules(self):
  import ast,json,logging,tempfile,time
  from pathlib import Path
  from datetime import datetime
  from types import SimpleNamespace
  root=Path(__file__).resolve().parents[1];tree=ast.parse((root/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
  node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_map_benchmark')
  with tempfile.TemporaryDirectory() as directory:
   history=Path(directory)/'history.json';visits=[]
   def environment(province):visits.append(province);return ('Plains','Grassland') if province=='A' else ('Mountains','Forest')
   env=dict(Path=Path,MAP_FILE=Path(directory)/'map.txt',PROVINCE_HIT_TEST_CACHE={},time=time,datetime=datetime,json=json,logging=logging,WIDTH=100,HEIGHT=100,
    _province_hit_geometry=lambda **kw:{'A':[]},territory_at_map_point=lambda x,y:'A',CONNECTIONS=[('A','B')],NEIGHBORS={'A':['B'],'B':['A']},TERRITORIES={'A':(0,0,'Europe'),'B':(1,0,'Europe')},
    _movement_state=lambda:SimpleNamespace(environment=environment,leader_for=None),UNIT_MOVEMENT_DAYS=dict(infantry=10,cavalry=5,artillery=15),draw_map=lambda:None,_load_benchmark_history=lambda:[],BENCHMARK_HISTORY_FILE=history)
   exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual benchmark>','exec'),env)
   report=env['run_map_benchmark']();self.assertEqual(visits,['A','B']);self.assertIn('slowest unit',report);self.assertEqual(json.loads(history.read_text())[0]['travel_time_checks'],1)

 def test_program_diagnostic_checks_the_active_scenario_catalog(self):
  import ast
  from pathlib import Path
  root=Path(__file__).resolve().parents[1];tree=ast.parse((root/'world_conquest_v065_game.py').read_text(encoding='utf-8'));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='build_validation_report')
  env=dict(BASE_DIR=root,DATA_DIR=root/'data',COUNTRY_TAGS_FILE=root/'data/countries/wc_country_tags_1400.json',CONTENT_FILE=root/'data/content/wc_content.json',IMAGE_MAP_FILE=root/'data/events/wc_image_map.json',TERRITORIES={},CONNECTIONS=[],territory_owner={},PLAYER_NAMES=['Neutral'],COUNTRY_TAGS=[],capital_locations_on_map=lambda:{})
  exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual program diagnostic>','exec'),env)
  for scenario,expected in (('japan_1400','wc_japan_clans_1400.json'),('world_1400','wc_country_tags_1400.json')):
   env['MAP_FILE']=root/'maps'/scenario/'wc_world_map.txt';findings,errors,warnings=env['build_validation_report']();catalog=next(f for f in findings if f[1]=='Country tag data');self.assertEqual(catalog[0],'OK');self.assertTrue(catalog[2].endswith(expected))
