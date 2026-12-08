"""Exploration, occupation/army sight, subject sharing and retained fog masks."""
import copy,json,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from core.intelligence import Intelligence,RegionCatalog,IntelligenceCanvasLayer,related,army_location
from core.map_data import read_map_records
ROOT=Path(__file__).resolve().parents[1]

def record(key,owner,province,status='stationed',men=200):return NS(army_id=key,owner=owner,province=province,source=province,status=status,regiments=[dict(men=men)])
class IntelligenceTests(unittest.TestCase):
 def setUp(self):
  self.t={p:(i,0,'Europe') for i,p in enumerate('ABCDE')};self.n={'A':['B'],'B':['A','C'],'C':['B','D'],'D':['C','E'],'E':['D']};self.c={'A':1,'B':2,'C':2,'D':2,'E':2};self.records={};self.orders=[];self.s=Intelligence();self.allies=set();self.subjects={}
 def update(self,terra=False,catalog=None):return self.s.update(1,self.t,self.n,self.c,self.records,self.orders,lambda a,b:(a,b) in self.allies,self.subjects,catalog,'A',terra)
 def test_occupation_reveals_neighbours_without_legal_ownership(self):
  self.update();self.assertEqual(self.s.visible,{'A','B'});self.c['D']=1;self.update();self.assertEqual(self.s.visible,set('ABCDE'))
 def test_enemy_occupation_removes_local_sight(self):
  self.update();self.c['A']=2;self.update();self.assertEqual(self.s.visible,set())
 def test_non_ti_maps_keep_geography_explored_but_hide_distant_units(self):
  self.update();self.assertEqual(self.s.known,set('ABCDE'));enemy=record('enemy',2,'D');self.assertFalse(self.s.army_visible(enemy,1,{},lambda a,b:False,{}));enemy.province='B';self.assertTrue(self.s.army_visible(enemy,1,{},lambda a,b:False,{}))
 def test_army_travel_reveals_adjacent_provinces_permanently(self):
  catalog=RegionCatalog({'regions':{'home':dict(name='Home',color='#123456',provinces=['A','B']),'far':dict(name='Far',color='#abcdef',provinces=['C','D','E'])},'initial_visibility':{'home':['home']}},self.t)
  self.update(True,catalog);self.assertEqual(self.s.known,{'A','B'})
  self.records['own']=record('own',1,'C','visiting');self.update(True,catalog);self.assertEqual(self.s.known,set('ABCD'))
  self.records.clear();self.update(True,catalog);self.assertNotIn('D',self.s.visible);self.assertIn('D',self.s.known);self.assertNotIn('E',self.s.known)
 def test_moving_army_stays_at_origin_until_arrival_and_battle_is_at_target(self):
  a=record('own',1,'B','moving');self.records['own']=a;self.orders=[dict(army_id='own',source='B',target='D')]
  self.update();self.assertEqual(self.s.visible,set('ABC'));self.orders[0]['status']='engaged';self.update();self.assertEqual(self.s.visible,set('ABCDE'));self.assertEqual(army_location(a,{'own':self.orders[0]}),'D')
 def test_alliance_and_subject_sight_is_shared_and_revoked(self):
  self.allies.add((1,2));self.update();self.assertEqual(self.s.visible,set('ABCDE'))
  self.allies.clear();self.subjects[2]=1;self.update();self.assertEqual(self.s.visible,set('ABCDE'))
  self.subjects.clear();self.update();self.assertEqual(self.s.visible,{'A','B'})
 def test_subject_chains_terminate_and_do_not_share_unrelated_siblings(self):
  self.assertTrue(related(3,1,lambda a,b:False,{3:2,2:1}));self.assertTrue(related(1,3,lambda a,b:False,{3:2,2:1}));self.assertFalse(related(3,4,lambda a,b:False,{3:1,4:1}))
 def test_saved_exploration_is_permanent_but_sight_recalculates(self):
  self.s.known={'A','D'};self.s.initialized=True;p=self.s.to_payload();self.assertNotIn('visible',p);r=Intelligence.from_payload(p,self.t);self.assertEqual(r.known,{'A','D'});self.assertEqual(r.visible,set())
  for bad in ({'schema':1,'known':['Z']},{'schema':1,'known':['A','A']},{'schema':1,'known':[{}]}):
   with self.assertRaises(ValueError):Intelligence.from_payload(bad,self.t)
 def test_unchanged_sight_is_idempotent(self):
  self.update();revision=self.s.revision;self.assertEqual(self.update(),set());self.assertEqual(self.s.revision,revision)

 def test_dead_or_retired_armies_do_not_reveal_remote_locations(self):
  a=record('own',1,'E',men=0);self.records['own']=a;self.update();self.assertNotIn('E',self.s.visible)
  a.regiments[0]['men']=200;a.status='disbanded';self.update();self.assertNotIn('E',self.s.visible)

class RegionDataTests(unittest.TestCase):
 def test_every_map_has_exactly_one_region_per_land_province(self):
  payload=json.loads((ROOT/'data/scenarios/regions.json').read_text())
  for scenario,config in payload['maps'].items():
   rows=read_map_records(ROOT/'maps'/scenario/'wc_world_map.txt')[2];territories={p:(x,y,c) for p,c,x,y,o,n in rows};catalog=RegionCatalog(config,territories)
   self.assertEqual(set(catalog.assignment),set(territories))
 def test_west_europe_starts_with_north_africa_not_central_africa(self):
  config=json.loads((ROOT/'data/scenarios/regions.json').read_text())['maps']['world_1401_1350'];rows=read_map_records(ROOT/'maps/world_1401_1350/wc_world_map.txt')[2];t={p:(x,y,c) for p,c,x,y,o,n in rows};catalog=RegionCatalog(config,t);home=config['regions']['West Europe']['provinces'][0];known=catalog.starting_provinces(home)
  self.assertTrue(set(config['regions']['North Africa']['provinces'])<=known)
  self.assertFalse({p for p in config['regions']['Central Africa']['provinces'] if t[p][2] not in ('Sea Zone','Ocean')}&known)
 def test_duplicate_unknown_missing_and_invalid_colour_are_rejected(self):
  t={'A':(0,0,'Europe')};valid={'regions':{'a':dict(name='A',color='#123456',provinces=['A'])},'initial_visibility':{}}
  for mutate in (lambda p:p['regions']['a']['provinces'].append('A'),lambda p:p['regions']['a']['provinces'].append('Z'),lambda p:p['regions']['a'].update(provinces=[]),lambda p:p['regions']['a'].update(color='wrong'),lambda p:p['initial_visibility'].update(a=['missing'])):
   p=copy.deepcopy(valid);mutate(p)
   with self.assertRaises(ValueError):RegionCatalog(p,t)

 def test_authorized_map_sizes_symmetric_connections_and_parent_capitals(self):
  audit=json.loads((ROOT/'data/scenarios/map_expansion_v109.json').read_text())
  for scenario,count in (('japan_1400',800),('world_1401_1350',json.loads((ROOT/'data/scenarios/geography_changes_v128.json').read_text())['maps']['world_1401_1350']['land'])):
   path=ROOT/'maps'/scenario/'wc_world_map.txt';rows=read_map_records(path)[2];self.assertEqual(sum(r[1] not in ('Sea Zone','Ocean') for r in rows),count);neighbors={r[0]:set(r[5]) for r in rows};polys=json.loads((path.parent/'province_polygons.json').read_text())['polygons'];self.assertEqual(set(polys),set(neighbors))
   for p,ns in neighbors.items():
    self.assertNotIn(p,ns)
    for n in ns:self.assertIn(p,neighbors[n])
   self.assertEqual(set(audit[scenario]['parents']),{r[0] for r in rows if r[1] not in ('Sea Zone','Ocean')})
  japan=json.loads((ROOT/'data/countries/wc_japan_clans_1400.json').read_text())['countries'];owners={r[0]:r[4] for r in read_map_records(ROOT/'maps/japan_1400/wc_world_map.txt')[2]}
  for nation in japan:self.assertEqual(owners[nation['capital_province']],nation['tag'])

 def test_detached_component_crossings_are_explicitly_sea_links(self):
  audit=json.loads((ROOT/'data/scenarios/map_expansion_v109.json').read_text());types=json.loads((ROOT/'data/content/wc_connection_types.json').read_text())
  for scenario in audit.values():
   for a,b in scenario['added_abstract_crossings']:
    removed=set(json.loads((ROOT/'data/scenarios/geography_changes_v111.json').read_text())['removed_provinces'])
    if not {a,b}&removed:self.assertEqual(types['|'.join(sorted((a,b)))],'sea')

class FogCanvasTests(unittest.TestCase):
 class Canvas:
  def __init__(self):self.items={};self.next=0;self.calls=[]
  def create_polygon(self,*coords,**options):self.next+=1;self.items[self.next]=(coords,options);self.calls.append('create');return self.next
  def delete(self,key):self.items.pop(key,None);self.calls.append('delete')
  def tag_raise(self,key):self.calls.append('raise')
 def test_unchanged_fog_reuses_ids_without_canvas_writes(self):
  canvas=self.Canvas();layer=IntelligenceCanvasLayer();g={'A':[[[0,0],[10,0],[10,10]]],'B':[[[10,0],[20,0],[20,10]]]}
  layer.refresh(canvas,g,{'A'},set(),1,(0,0));ids=copy.deepcopy(layer.entries);canvas.calls.clear();layer.refresh(canvas,g,{'A'},set(),1,(0,0));self.assertEqual(layer.entries,ids);self.assertEqual(canvas.calls,[])
 def test_local_exploration_updates_only_affected_mask(self):
  canvas=self.Canvas();layer=IntelligenceCanvasLayer();g={'A':[[[0,0],[10,0],[10,10]]],'B':[[[10,0],[20,0],[20,10]]]}
  layer.refresh(canvas,g,set(),set(),1,(0,0));old=layer.entries['B'];layer.refresh(canvas,g,{'A'},set(),1,(0,0));self.assertEqual(layer.entries['B'],old);self.assertEqual(layer.entries['A'][0],'fog');layer.refresh(canvas,g,{'A'},{'A'},1,(0,0));self.assertNotIn('A',layer.entries)

class VisibilityAdapterTests(unittest.TestCase):
 def functions(self,names,env):
  import ast
  tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'));nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names];exec(compile(ast.Module(body=nodes,type_ignores=[]),'<visibility adapters>','exec'),env)
 def test_foreign_status_log_does_not_disclose_unobserved_target(self):
  env=dict(INTELLIGENCE=NS(initialized=True,visible={'A'}),PLAYER=1,related=related,is_allied=lambda a,b:False,SUBJECTS={},location_display_name=str);self.functions({'movement_order_message'},env)
  text=env['movement_order_message'](dict(army_id='red',owner=2,source='A',target='SECRET',status='moving'));self.assertNotIn('SECRET',text);self.assertIn('Unobserved destination',text)
 def test_movement_render_orders_hide_unknown_allied_waypoints_without_mutating_orders(self):
  order=dict(army_id='blue',owner=2,source='A',target='B',waypoints=['C','SECRET'],destination='SECRET')
  env=dict(pending_movement_orders=[order],army_is_visible=lambda k:True,related=related,PLAYER=1,is_allied=lambda a,b:b==2,SUBJECTS={},INTELLIGENCE=NS(known=set('ABC'),visible=set('AB')),turn_number=1)
  self.functions({'_visible_movement_orders'},env);shown=env['_visible_movement_orders']()[0];self.assertEqual(shown['waypoints'],['C']);self.assertEqual(shown['destination'],'C');self.assertEqual(order['waypoints'],['C','SECRET'])
 def test_foreign_movement_arrow_has_no_route_to_an_unseen_destination(self):
  order=dict(army_id='red',owner=2,source='A',target='SECRET',waypoints=['X'],destination='X')
  env=dict(pending_movement_orders=[order],army_is_visible=lambda k:True,related=related,PLAYER=1,is_allied=lambda a,b:False,SUBJECTS={},INTELLIGENCE=NS(known={'A'},visible={'A'}),turn_number=1)
  self.functions({'_visible_movement_orders'},env);shown=env['_visible_movement_orders']()[0];self.assertTrue(shown['hide_route']);self.assertEqual(shown['target'],'A');self.assertNotIn('waypoints',shown);self.assertEqual(order['target'],'SECRET')


 def test_offset_metadata_hidden_and_revealed_without_replacing_base_items(self):
  calls=[];canvas=NS(itemconfigure=lambda item,**kw:calls.append((item,kw)),find_withtag=lambda tag:[6])
  env=dict(INTELLIGENCE=NS(initialized=True,known={'A'}),TERRITORIES={'A':None,'B':None},_MAP_RENDER_STATS=dict(canvas_clear_all_calls=1),PROVINCE_CANVAS_ITEMS=NS(items={'B':dict(fill=[1],occupation=[2],marker=[3],owner_ring=[4],label=[5])}),canvas=canvas)
  self.functions({'_refresh_exploration_metadata'},env);env['_raise_visible_capital_names']=lambda:None;env['capital_locations_on_map']=lambda:[('TAGB',{},'B')]
  env['_refresh_exploration_metadata']();self.assertEqual({i for i,kw in calls},{3,4,5,6});self.assertTrue(all(kw['state']=='hidden' for _,kw in calls));calls.clear()
  env['_refresh_exploration_metadata']();self.assertEqual(calls,[]);env['INTELLIGENCE'].known.add('B');env['_refresh_exploration_metadata']();self.assertTrue(calls);self.assertTrue(all(kw['state']=='normal' for _,kw in calls))
