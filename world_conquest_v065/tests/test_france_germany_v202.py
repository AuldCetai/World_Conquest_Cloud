"""Focused v202 density, non-micro geometry and data-reference regressions."""
import json,unittest,zipfile,collections
from pathlib import Path
from shapely.geometry import Polygon,Point
from shapely import union_all as U
from core.map_editor_document import MapDocument
from core.editor_memberships import validate_market_catalog
from core.areas import AreaCatalog
from core.intelligence import RegionCatalog
ROOT=Path(__file__).resolve().parents[1]
def geometry(rings):return U([Polygon(r) for r in rings])
class RegionalTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');cls.r=json.loads((ROOT/'validation_current/france_germany_v202.json').read_text())['maps'][0]
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v201.zip') as z:
   cls.old=json.loads(z.read('World_Conquest_v201/maps/world_1400/province_polygons.json'))
   text=z.read('World_Conquest_v201/maps/world_1400/wc_world_map.txt').decode('utf-8-sig');cls.oldrows={v[0]:v for line in text.splitlines() if '|' in line and not line.startswith(';') for v in [[s.strip() for s in line.split('|')]]}
 def test_counts_and_guidance(self):
  self.assertEqual(self.r['regional_before'],{'France':75,'Germany':61});self.assertEqual(self.r['regional_after'],{'France':90,'Germany':74})
  self.assertEqual(collections.Counter(self.r['regional_result'].values()),collections.Counter(self.r['regional_after']))
  self.assertEqual(len(self.r['new_ids'])-len(self.r['removed_ids']),28);self.assertEqual(len(self.r['existing_slivers_repaired']),2);self.assertEqual(len(self.d.rows),len(self.oldrows)+28)
  self.assertTrue(any(g['kind']=='river' for c in self.r['clusters'] for g in c['guides']))
  self.assertTrue(any(g['kind']=='modern province boundary' for c in self.r['clusters'] for g in c['guides']))
 def test_connected_non_micro_and_valid_interior_locations(self):
  shapes=[]
  for p in self.r['changed_ids']:
   g=geometry(self.d.geometry['polygons'][p]);self.assertTrue(g.is_valid and (g.geom_type=='Polygon' or p in self.r.get('retained_physical_islands',{})),p);self.assertGreaterEqual(g.area,8.-1e-7,p)
   self.assertFalse(g.buffer(-.4).is_empty,p);self.assertGreater(g.area/g.length,.6,p)
   self.assertTrue(g.contains(Point(*map(int,self.d.rows[p][2:4]))),p);shapes.append(g)
  self.assertLess(sum(g.area for g in shapes)-U(shapes).area,1e-6)
  for p in self.r['regional_result']:
   g=geometry(self.d.geometry['polygons'][p]);self.assertGreaterEqual(g.area,8.,p);self.assertGreater(g.area/g.length,.6,p);self.assertFalse(g.buffer(-.4).is_empty,p)
 def test_footprint_owner_fronts_other_geometry_and_water_unchanged(self):
  selected=set(self.r['original_ids']);new=self.r['changed_ids']
  before=U([geometry(self.old['polygons'][p]) for p in selected]);after=U([geometry(self.d.geometry['polygons'][p]) for p in new]);self.assertLess(before.symmetric_difference(after).area,1e-6)
  for p,rings in self.old['polygons'].items():
   if p not in selected:
    self.assertEqual(rings,self.d.geometry['polygons'][p],p)
    if p in self.old['land_raster_cache']['polygons']:self.assertEqual(self.old['land_raster_cache']['polygons'][p],self.d.geometry['land_raster_cache']['polygons'][p],p)
  self.assertEqual(self.old['water_raster_cache'],self.d.geometry['water_raster_cache'])
  for owner in {self.oldrows[p][4] for p in selected}:
   a=U([geometry(self.old['polygons'][p]) for p in selected if self.oldrows[p][4]==owner]);b=U([geometry(self.d.geometry['polygons'][p]) for p in new if self.d.rows[p][4]==owner])
   self.assertLess(a.symmetric_difference(b).area,1e-6,owner)
  for p in new:
   parents=self.r['overlap_areas'][p];self.assertEqual({self.oldrows[q][4] for q in parents},{self.d.rows[p][4]})
   self.assertEqual({json.loads(self.oldrows[q][10])['tag'] for q in parents},{json.loads(self.d.rows[p][10])['tag']})
 def test_titles_profiles_graph_and_catalog_references(self):
  d=self.d;d.validate();validate_market_catalog(d);profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]
  for p in self.r['changed_ids']:
   self.assertTrue(d.rows[p][5],p)
   for q in d.rows[p][5].split(';'):self.assertIn(p,d.rows[q][5].split(';'))
   for field in (9,11):
    required={t for q in self.r['overlap_areas'][p] for t in json.loads(self.oldrows[q][field])};self.assertTrue(required<=set(json.loads(d.rows[p][field])))
   for category in ('cultures','religions'):self.assertAlmostEqual(sum(profiles[p][category].values()),100.,places=5)
  territories={p:(int(float(r[2])),int(float(r[3])),r[1]) for p,r in d.rows.items()};regions=RegionCatalog(d.catalogs['regions.json']['maps'][d.map_id],territories);areas=AreaCatalog(d.catalogs['areas.json']['maps'][d.map_id],regions,territories)
  for p in self.r['changed_ids']:self.assertIn(p,areas.assignment)
  for c in d.countries['countries']:
   p=c.get('capital_provinces',{}).get(d.map_id)
   if p:self.assertIn(p,d.rows)
if __name__=='__main__':unittest.main()
