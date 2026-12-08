"""Current European network rebuild: topology, references and content isolation."""
import copy,hashlib,json,os,sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.europe_rebuild_v195 import rebuild_network,round_chain,MapDocument,geometry,U,Point,land,blocked
from tools.southern_prototype_v185 import fill_support,support_union
from shapely.geometry import box,LineString
from shapely.strtree import STRtree

class Network(unittest.TestCase):
 def test_compact_fill_retains_coast_hole_and_island(self):
  from tools.compact_land_fills_v195 import compact
  from tools.southern_prototype_v185 import recovery_rings
  shape=box(0,0,20,20).difference(box(6,6,12,12));rings=[]
  for x in range(0,20,2):
   for y in range(0,20,2):rings.extend(recovery_rings(shape.intersection(box(x,y,x+2,y+2))))
  rings.extend(recovery_rings(box(30,0,34,3)));new,audit=compact(rings);actual=fill_support(new)
  self.assertTrue(audit['changed']);self.assertLess(len(new),len(rings));self.assertLess(actual.symmetric_difference(shape.union(box(30,0,34,3))).area,1e-8)
  self.assertFalse(actual.covers(Point(8,8)));self.assertTrue(actual.contains(Point(32,1)))
 def test_fresh_seated_cells_replace_grid_and_preserve_locations(self):
  from tools.europe_cells_v195 import anchored_cells
  cells={str(i*2+j):box(i*20,j*20,(i+1)*20,(j+1)*20)for i in range(3)for j in range(2)};anchors={n:g.centroid for n,g in cells.items()}
  new,_=anchored_cells(cells,anchors);self.assertEqual(set(cells),set(new));self.assertLess(U(list(new.values())).symmetric_difference(box(0,0,60,40)).area,1e-8)
  self.assertGreater(sum(cells[n].symmetric_difference(g).area>.01 for n,g in new.items()),3)
  for n,g in new.items():self.assertTrue(g.contains(anchors[n]))
  names=list(new)
  for i,n in enumerate(names):
   for q in names[i+1:]:self.assertLess(new[n].intersection(new[q]).area,1e-8)
 def test_shared_t_junction_moves_without_gap_or_anchor_loss(self):
  cells={'a':box(0,0,10,20),'b':box(10+2e-12,0,20,10),'c':box(10,10,20,20)};anchors={'a':Point(5,10),'b':Point(15,5),'c':Point(15,15)}
  result,rec=rebuild_network(cells,anchors)
  self.assertGreater(rec['moved_junctions'],0);self.assertLess(U(list(result.values())).symmetric_difference(box(0,0,20,20)).area,1e-8)
  for n,g in result.items():self.assertTrue(g.contains(anchors[n]))
  self.assertGreater(cells['a'].symmetric_difference(result['a']).area,.01)
  for a,b in(('a','b'),('a','c'),('b','c')):self.assertLess(result[a].intersection(result[b]).area,1e-8)
 def test_referenced_straight_border_is_pinned(self):
  cells={'a':box(0,0,10,20),'b':box(10,0,20,10),'c':box(10,10,20,20)};fixed=LineString([(10,0),(10,20)])
  result,_=rebuild_network(cells,{n:g.representative_point()for n,g in cells.items()},fixed=fixed)
  self.assertLess(fixed.difference(result['a'].boundary.buffer(1e-7)).length,1e-7)
 def test_rounding_preserves_endpoints_and_removes_square_elbow(self):
  before=[(0,0),(10,0),(10,10)];after=round_chain(before)
  self.assertEqual(after[0],before[0]);self.assertEqual(after[-1],before[-1]);self.assertNotIn((10,0),after)

class Europe(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.base=Path(os.environ.get('WC_AUTHORING_ROOT',ROOT/'validation_current/europe_v195_candidate'));cls.d=MapDocument(cls.base/'maps/world_1400/wc_world_map.txt')
  for n in cls.d.catalogs:cls.d.catalogs[n]=json.loads((cls.base/'data/scenarios'/n).read_text(encoding='utf-8'))
  cls.report=json.loads((cls.base/'report.json').read_text(encoding='utf-8'))['maps'][0]
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v194.zip')as z:
   cls.old=json.loads(z.read('World_Conquest_v194/maps/world_1400/province_polygons.json'))
   cls.rows={v[0]:v for line in z.read('World_Conquest_v194/maps/world_1400/wc_world_map.txt').decode().splitlines()if'|'in line and not line.startswith(('#',';'))for v in[[p.strip()for p in line.split('|')]]}
   cls.profiles=json.loads(z.read('World_Conquest_v194/data/scenarios/historical_demographics_1400.json'))['maps']['world_1400']
  cls.ids=set(cls.report['states']);cls.before={n:geometry(cls.old['polygons'][n])for n in cls.ids};cls.after={n:geometry(cls.d.geometry['polygons'][n])for n in cls.ids}
 def test_complete_coverage_overlaps_and_stable_anchors(self):
  before=support_union(list(self.before.values()));after=support_union(list(self.after.values()));self.assertLess(before.symmetric_difference(after).area,1e-4)
  names=list(self.after);shapes=list(self.after.values());tree=STRtree(shapes);overlap=0
  for i,g in enumerate(shapes):
   n=names[i];self.assertTrue(g.is_valid and g.contains(Point(*map(int,self.rows[n][2:4]))),n)
   for j in tree.query(g):
    if int(j)>i:
     area=g.intersection(shapes[int(j)]).area;self.assertLess(area,1e-5,(n,names[int(j)]));overlap+=area
  self.assertLess(overlap,1e-4)
 def test_count_budget_owner_capital_and_impassable_retention(self):
  d=self.d;self.assertEqual(set(d.rows),set(self.rows));self.assertEqual(self.report['before'],self.report['after']);self.assertEqual(self.report['new_ids'],[]);self.assertEqual(self.report['removed_ids'],[])
  for label,count in self.report['regional_before'].items():self.assertLessEqual(abs(self.report['regional_targets'][label]/count-1),.15)
  for n,row in self.rows.items():
   self.assertEqual(row[4],d.rows[n][4]);self.assertEqual(row[2:5],d.rows[n][2:5]);self.assertEqual(row[6:9],d.rows[n][6:9]);self.assertEqual(row[10],d.rows[n][10]);self.assertEqual(row[12:],d.rows[n][12:])
   if blocked(row):self.assertEqual(self.old['polygons'][n],d.geometry['polygons'][n]);self.assertEqual(d.rows[n][5],'')
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v194.zip')as z:self.assertEqual(json.loads(z.read('World_Conquest_v194/data/countries/wc_country_tags_1400.json')),json.loads((self.base/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8')))
 def test_no_unrelated_geometry_water_background_or_campaign_changes(self):
  for n,rings in self.old['polygons'].items():
   if n not in self.ids:self.assertEqual(rings,self.d.geometry['polygons'][n],n)
  self.assertEqual(self.old['water_raster_cache'],self.d.geometry['water_raster_cache']);self.assertEqual((self.d.width,self.d.height),(3000,1241))
  baseline=json.loads((ROOT/'BASELINE_V194.json').read_text(encoding='utf-8'))
  for n,digest in baseline['sha256'].items():
   if n.startswith(('assets/','maps/north_america/','maps/japan_1400/')):self.assertEqual(hashlib.sha256((ROOT/n).read_bytes()).hexdigest(),digest,n)
 def test_runtime_catalog_graph_and_raw_cache_contracts(self):
  from core.intelligence import RegionCatalog
  d=self.d;d.validate();RegionCatalog(d.catalogs['regions.json']['maps']['world_1400'],{n:(float(r[2]),float(r[3]),r[1])for n,r in d.rows.items()})
  for n,row in d.rows.items():
   if n in self.ids:self.assertTrue(row[5],n+' lost all movement/exploration connections')
   for q in filter(None,row[5].split(';')):self.assertIn(n,d.rows[q][5].split(';'))
  def reachable(rows,start):
   found={start};pending=[start]
   while pending:
    for q in filter(None,rows[pending.pop()][5].split(';')):
     if q not in found:found.add(q);pending.append(q)
   return {n for n in found if land(rows[n])}
  start=next(n for n in self.rows if n in self.ids)
  self.assertFalse(reachable(self.rows,start)-reachable(d.rows,start),'Existing explored-land reachability lost')
  cache=d.geometry['land_raster_cache'];core={n:d.geometry['polygons'][n]for n in cache['polygons']};self.assertEqual(hashlib.sha256(json.dumps(core,sort_keys=True,separators=(',',':')).encode()).hexdigest(),cache['source_sha256'])
  changed=set(self.report['all_changed_ids']);old=support_union([self.before[n]for n in changed]+[fill_support(self.old['land_raster_cache']['polygons'][n])for n in changed]);new=support_union([fill_support(cache['polygons'][n])for n in changed]);self.assertLess(old.difference(new).area,1e-5);self.assertLess(new.difference(old.buffer(.02)).area,1e-5)
 def test_demographic_and_title_transfer(self):
  profiles=self.d.catalogs['historical_demographics_1400.json']['maps']['world_1400']
  for n,weights in self.report['overlap_areas'].items():
   total=sum(weights.values())
   for category in('cultures','religions'):
    expected={}
    for old,area in weights.items():
     for k,v in self.profiles[old][category].items():expected[k]=expected.get(k,0)+v*area/total
    self.assertEqual(expected,profiles[n][category])
   for field in(9,11):
    expected={}
    for old in weights:expected.update(json.loads(self.rows[old][field]))
    self.assertEqual(expected,json.loads(self.d.rows[n][field]))
 def test_priority_smaller_curves_and_geographic_fits(self):
  self.assertEqual([r['region']for r in self.report['network_steps']],['Germany and Central Europe','Balkans','Rest of Europe'])
  for step in self.report['network_steps']:self.assertLessEqual(step['curve_amplitude'],.35);self.assertGreater(step['changed_chains'],0)
  self.assertGreater(len(self.report['geographic_fits']),0);self.assertGreater(sum(r['moved_junctions']for r in self.report['network_steps']),0)
  self.assertGreater(self.report['fresh_cells']['retiled_provinces'],0);self.assertGreater(len(self.report['fresh_cells']['hre_ids']),20)

if __name__=='__main__':unittest.main()
