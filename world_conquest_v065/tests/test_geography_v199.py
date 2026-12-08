"""Opt-in candidate/in-place v199 data checks against the v198 archive."""
import json,sys,unittest,zipfile,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.topology_repair_v199 import STAGE,MapDocument,geometry,U,Point,land,blocked
from shapely.strtree import STRtree
from core.editor_memberships import validate_market_catalog
from core.intelligence import RegionCatalog
from core.areas import AreaCatalog
BASE=Path(os.environ.get('WC_AUTHORING_ROOT',STAGE))
class DataRepairTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.maps=[];report=json.loads((BASE/'report.json').read_text(encoding='utf-8'))
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v198.zip') as z:
   for r in report['maps']:
    mid=r['map'];d=MapDocument(BASE/f'maps/{mid}/wc_world_map.txt');d.countries=json.loads((BASE/'data/countries'/d.country_file).read_text(encoding='utf-8'))
    d.catalogs={n:json.loads((BASE/'data/scenarios'/n).read_text(encoding='utf-8')) for n in d.catalogs};old=json.loads(z.read(f'World_Conquest_v198/maps/{mid}/province_polygons.json'))
    rows={r[0]:r for l in z.read(f'World_Conquest_v198/maps/{mid}/wc_world_map.txt').decode().splitlines() if '|' in l and not l.startswith(';') for r in [[v.strip() for v in l.split('|')]]};cls.maps.append((d,r,old,rows))
 def test_coverage_locations_overlap_and_water_retention(self):
  for d,r,old,rows in self.maps:
   self.assertLess(r['land_area_error'],1e-5);before=U([geometry(old['polygons'][p]) for p in r['original_ids']]);shapes=[geometry(d.geometry['polygons'][p]) for p in r['changed_ids']];after=U(shapes);self.assertLess(before.symmetric_difference(after).area,1e-4)
   tree=STRtree(shapes)
   for i,g in enumerate(shapes):
    p=r['changed_ids'][i];self.assertTrue(g.is_valid and g.covers(Point(*map(int,d.rows[p][2:4]))),p)
    for j in tree.query(g):
     if int(j)>i:self.assertLess(g.intersection(shapes[int(j)]).area,1e-5)
   self.assertEqual(old['water_raster_cache'],d.geometry['water_raster_cache'])
   for p,row in rows.items():
    if not land(row) or blocked(row):self.assertEqual(old['polygons'][p],d.geometry['polygons'][p],p)
 def test_alaska_ten_and_modern_border_partition(self):
  from tools.regional_rebuild_v198 import COUNTRIES,projected
  from shapely.geometry import box
  for d,r,old,rows in self.maps:
   if not r['alaska']:continue
   self.assertEqual(len(r['alaska_ids']),10);self.assertTrue(all(p in d.rows for p in r['alaska_ids']))
   oldmask=U([geometry(old['polygons'][p]) for p in r['alaska']['original_ids']]);usa=projected(d.map_id,COUNTRIES['United States of America'].intersection(box(-180,50,-129,85)));canada=projected(d.map_id,COUNTRIES['Canada']);expected=usa.union(oldmask.difference(canada)).intersection(oldmask)
   actual=U([geometry(d.geometry['polygons'][p]) for p in r['alaska_ids']]);self.assertLess(expected.symmetric_difference(actual).area,1e-5)
 def test_real_repair_counts_catalogs_capitals_and_graphs(self):
  for d,r,old,rows in self.maps:
   d.validate();validate_market_catalog(d);self.assertLessEqual(r['fragments']['after_multipart'],r['fragments']['before_multipart'])
   territories={p:(float(v[2]),float(v[3]),v[1]) for p,v in d.rows.items()};regions=RegionCatalog(d.catalogs['regions.json']['maps'][d.map_id],territories);AreaCatalog(d.catalogs['areas.json']['maps'][d.map_id],regions,territories)
   for c in d.countries['countries']:
    if any(v[4]==c['tag'] for v in d.rows.values()):
     p=c.get('capital_provinces',{}).get(d.map_id)
     if p:self.assertIn(p,d.rows);self.assertEqual(d.rows[p][4],c['tag'])
   for p in r['removed_ids']:self.assertNotIn(p,d.rows)
   for p in r['changed_ids']:self.assertTrue(d.rows[p][5],p)
 def test_existing_exploration_components_do_not_fragment(self):
  def components(rows):
   remaining=set(rows);out=[]
   while remaining:
    p=min(remaining);remaining.remove(p);seen={p};todo=[p]
    while todo:
     for q in filter(None,rows[todo.pop()][5].split(';')):
      if q in remaining:remaining.remove(q);seen.add(q);todo.append(q)
    out.append(seen)
   return out
  for d,r,old,rows in self.maps:
   index={p:i for i,group in enumerate(components(d.rows)) for p in group}
   for group in components(rows):
    mapped={r['replacements'].get(p,p) for p in group};self.assertLessEqual(len({index[p] for p in mapped}),1,d.map_id)
 def test_austrian_footprint_reaches_carniola_and_trieste(self):
  from tools.geographic_borders_v166 import project
  d,r,old,rows=next(x for x in self.maps if x[0].map_id=='world_1400');owned=U([geometry(d.geometry['polygons'][p]) for p,v in d.rows.items() if v[4]=='AUST'])
  for name,lon,lat in [('Graz',15.44,47.07),('Ljubljana',14.51,46.06),('Trieste',13.77,45.65)]:self.assertTrue(owned.buffer(.01).covers(Point(*project(d.map_id,lon,lat))),name)
if __name__=='__main__':unittest.main()
