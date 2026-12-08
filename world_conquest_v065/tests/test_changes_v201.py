"""Only the v201 geography, historical tags and culture-edit regressions."""
import copy,json,tempfile,unittest,zipfile
from pathlib import Path
from shapely.geometry import Polygon,Point
from shapely import union_all as U
from core.map_editor_document import MapDocument
from core.country_data import load_country_definitions,countries_for_scenario
from core.editor_memberships import validate_market_catalog
ROOT=Path(__file__).resolve().parents[1]
def shape(rings):return U([Polygon(r) for r in rings])
class ChangesTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt')
  cls.r=json.loads((ROOT/'validation_current/austria_v201.json').read_text())['maps'][0]
  cls.tags=json.loads((ROOT/'data/scenarios/historical_tags_v201.json').read_text())['entries']
 def test_austria_exact_footprint_six_new_and_other_geometry_retained(self):
  d,r=self.d,self.r
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v200.zip') as z:old=json.loads(z.read('World_Conquest_v200/maps/world_1400/province_polygons.json'))
  self.assertEqual(len(r['original_ids']),2);self.assertEqual(len(r['new_ids']),6);self.assertEqual(len(d.rows),len(old['polygons'])+6)
  before=U([shape(old['polygons'][p]) for p in r['original_ids']]);after=U([shape(d.geometry['polygons'][p]) for p in r['changed_ids']])
  self.assertLess(before.symmetric_difference(after).area,1e-7)
  self.assertLess(sum(shape(d.geometry['polygons'][p]).area for p in r['changed_ids'])-after.area,1e-7)
  self.assertEqual(old['water_raster_cache'],d.geometry['water_raster_cache'])
  for p,g in old['polygons'].items():
   if p not in r['original_ids']:self.assertEqual(g,d.geometry['polygons'][p],p)
  for p in r['changed_ids']:
   g=shape(d.geometry['polygons'][p]);self.assertTrue(g.is_valid and g.geom_type=='Polygon');self.assertGreater(g.area,3)
   self.assertTrue(g.covers(Point(*map(int,d.rows[p][2:4]))));self.assertEqual(d.rows[p][4],'AUST');self.assertEqual(json.loads(d.rows[p][10])['tag'],'AUST')
 def test_graph_and_market_references(self):
  self.d.validate();validate_market_catalog(self.d)
  for p in self.r['changed_ids']:self.assertTrue(self.d.rows[p][5])
  for c in self.d.countries['countries']:
   capital=c.get('capital_provinces',{}).get('world_1400')
   if capital:self.assertIn(capital,self.d.rows)
 def test_twenty_active_and_twenty_core_only_tags(self):
  _,countries=load_country_definitions(ROOT/'data/countries/wc_country_tags_1400.json');by={c['tag']:c for c in countries}
  self.assertEqual(sum(t['active'] for t in self.tags),20);self.assertEqual(sum(not t['active'] for t in self.tags),20)
  flags=json.loads((ROOT/'data/content/wc_flag_assets.json').read_text())['countries']
  for t in self.tags:
   tag,p=t['tag'],t['province'];self.assertIn(tag,by);self.assertIn(tag,json.loads(self.d.rows[p][9]));self.assertEqual(t['seat_distance_map_pixels'],0)
   self.assertTrue(t['source'].startswith('https://'));self.assertEqual(by[tag]['scenario_only'],['world_1400'])
   self.assertIn(tag,flags);self.assertTrue((ROOT/'assets/flags/countries'/flags[tag]['file']).is_file())
   owned=[p for p,r in self.d.rows.items() if r[4]==tag]
   if t['active']:self.assertEqual(owned,[p]);self.assertEqual(by[tag]['capital_provinces']['world_1400'],p)
   else:self.assertFalse(owned);self.assertIsNone(by[tag]['capital_provinces']['world_1400']);self.assertLess(t['last_owned_year'],1400)
  for scenario in ('north_america','japan_1400'):
   regional=json.loads((ROOT/'data/countries/wc_japan_clans_1400.json').read_text())['countries']
   present={c['tag'] for c in countries_for_scenario(countries,regional,ROOT/f'maps/{scenario}/wc_world_map.txt')}
   self.assertFalse(present & {t['tag'] for t in self.tags})
 def test_bulk_culture_preserves_religion_and_undo(self):
  d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');state=d.snapshot();names=self.r['changed_ids'][:2]
  profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];old=copy.deepcopy(profiles)
  d.set_culture(names,'Test culture')
  for p in names:self.assertEqual(profiles[p]['cultures'],{'Test culture':100.});self.assertEqual(profiles[p]['religions'],old[p]['religions'])
  for p in set(profiles)-set(names):self.assertEqual(profiles[p],old[p])
  d.restore(state);self.assertEqual(d.catalogs['historical_demographics_1400.json']['maps'][d.map_id],old)
 def test_invalid_bulk_culture_is_atomic(self):
  d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');before=copy.deepcopy(d.catalogs);land=self.r['changed_ids'][0];water=next(p for p,r in d.rows.items() if r[1]=='Sea Zone')
  for names,culture in (([land,water],'Test'),([land,'missing'],'Test'),([land],''),([land],'x'*81),([], 'Test')):
   with self.assertRaises(ValueError):d.set_culture(names,culture)
   self.assertEqual(d.catalogs,before)
 def test_culture_configuration_roundtrip(self):
  d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');p=self.r['changed_ids'][0];d.set_culture([p],'Austrian test')
  with tempfile.TemporaryDirectory() as tmp:
   manifest=d.export_configuration(Path(tmp)/'configuration');loaded=MapDocument(manifest)
   self.assertEqual(loaded.catalogs['historical_demographics_1400.json'],d.catalogs['historical_demographics_1400.json']);self.assertEqual(loaded.rows,d.rows)
if __name__=='__main__':unittest.main()
