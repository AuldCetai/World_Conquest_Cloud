"""Focused v198 regional coverage, growth limits, catalogs and retained water."""
import json,os,sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v198 import STAGE,MapDocument,geometry,U,Point
from shapely.strtree import STRtree
from core.editor_memberships import validate_market_catalog
from core.intelligence import RegionCatalog
from core.areas import AreaCatalog
BASE=Path(os.environ.get('WC_AUTHORING_ROOT',STAGE if (STAGE/'report.json').exists() else ROOT))
@unittest.skipUnless((ROOT.parent/'World_Conquest_v197.zip').exists(),'Requires opt-in v197 comparison archive')
class Regions(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.report=json.loads((BASE/'report.json' if BASE!=ROOT else ROOT/'validation_current/regions_v198.json').read_text(encoding='utf-8'));cls.maps=[]
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v197.zip') as z:
   for rec in cls.report['maps']:
    mid=rec['map'];d=MapDocument(BASE/f'maps/{mid}/wc_world_map.txt')
    for n in d.catalogs:d.catalogs[n]=json.loads((BASE/'data/scenarios'/n).read_text(encoding='utf-8'))
    d.countries=json.loads((BASE/'data/countries'/d.country_file).read_text(encoding='utf-8'))
    old=json.loads(z.read(f'World_Conquest_v197/maps/{mid}/province_polygons.json'))
    rows={r[0]:r for line in z.read(f'World_Conquest_v197/maps/{mid}/wc_world_map.txt').decode('utf-8-sig').splitlines() if '|' in line and not line.lstrip().startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}
    cls.maps.append((d,rec,old,rows))
 def test_valid_cover_and_no_new_overlap(self):
  for d,rec,old,rows in self.maps:
   before=[geometry(old['polygons'][p]) for p in rec['original_ids']];after=[geometry(d.geometry['polygons'][p]) for p in rec['changed_ids']]
   self.assertLess(U(before).symmetric_difference(U(after)).area,1e-4,d.map_id)
   tree=STRtree(after)
   for i,g in enumerate(after):
    p=rec['changed_ids'][i];self.assertTrue(g.is_valid,p);self.assertTrue(g.covers(Point(*map(int,d.rows[p][2:4]))),p)
    for j in tree.query(g):
     if int(j)>i:self.assertLess(g.intersection(after[int(j)]).area,1e-5,(p,rec['changed_ids'][int(j)]))
 def test_historical_front_error_and_exploration_components(self):
  def components(rows):
   remaining=set(rows);groups=[]
   while remaining:
    first=min(remaining);seen={first};todo=[first];remaining.remove(first)
    while todo:
     for q in filter(None,rows[todo.pop()][5].split(';')):
      if q in remaining:remaining.remove(q);seen.add(q);todo.append(q)
    groups.append(seen)
   return groups
  for d,rec,old,rows in self.maps:
   self.assertLess(rec['area_error'],1e-4);self.assertLess(max(rec['owner_front_error'].values()),1e-4)
   after=components(d.rows);index={p:i for i,g in enumerate(after) for p in g};replacement={}
   for p in rec['removed_ids']:
    choices=[n for n,w in rec['overlap_areas'].items() if p in w]
    if choices:replacement[p]=max(choices,key=lambda n:rec['overlap_areas'][n][p])
   for group in components(rows):
    mapped={p if p in d.rows else replacement.get(p) for p in group};mapped.discard(None)
    self.assertLessEqual(len({index[p] for p in mapped}),1,'Existing exploration component fragmented')
 def test_budgets_and_isolation(self):
  for d,rec,old,rows in self.maps:
   plan=rec['plan']
   for name,cap in plan['caps'].items():self.assertLessEqual(plan['modern_country_budgets'][name],cap)
   if d.map_id=='world_1400':self.assertEqual(plan['actual']['Iceland'],4)
   for p,r in rows.items():
    if r[1] in ('Sea Zone','Ocean') or json.loads(r[12]).get('impassable'):
     self.assertIn(p,d.rows);self.assertEqual(old['polygons'][p],d.geometry['polygons'][p],p)
    if p not in rec['original_ids']:self.assertEqual(old['polygons'][p],d.geometry['polygons'][p],p)
   self.assertEqual(old['water_raster_cache'],d.geometry['water_raster_cache'])
   inventory=json.loads((ROOT/f'validation_current/alaska_interior_v198_{d.map_id}.json').read_text())
   for p in inventory['protected']:self.assertEqual(old['polygons'][p],d.geometry['polygons'][p])
 def test_catalogs_graph_and_capitals(self):
  for d,rec,old,rows in self.maps:
   d.validate();validate_market_catalog(d)
   territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in d.rows.items()};regions=RegionCatalog(d.catalogs['regions.json']['maps'][d.map_id],territories);AreaCatalog(d.catalogs['areas.json']['maps'][d.map_id],regions,territories)
   for c in d.countries['countries']:
    p=c.get('capital_provinces',{}).get(d.map_id)
    if p:
     self.assertIn(p,d.rows)
     if any(r[4]==c['tag'] for r in d.rows.values()):self.assertEqual(d.rows[p][4],c['tag'],(c['tag'],p))
     else:self.assertFalse(any(r[4]==c['tag'] for r in rows.values()),'Rebuild eliminated an active tag')
   for p in rec['changed_ids']:self.assertTrue(d.rows[p][5],p)
if __name__=='__main__':unittest.main()
