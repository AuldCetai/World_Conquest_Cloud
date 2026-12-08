"""Focused independent geometry, graph, lineage and cache checks for v222."""
import hashlib,json,py_compile,re,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.german_fronts_v222 import STAGE,MAP
from tools.us_states_v186 import geometry,parts,U
from tools.southward_v216 import dump
from shapely.geometry import Point

def rows(path):return {r[0]:r for line in path.read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}

def main():
 m=MAP;source=json.loads((ROOT/f'maps/{m}/province_polygons.json').read_text());target=json.loads((STAGE/f'maps/{m}/province_polygons.json').read_text());report=json.loads((STAGE/'report.json').read_text());rs=rows(ROOT/f'maps/{m}/wc_world_map.txt');ts=rows(STAGE/f'maps/{m}/wc_world_map.txt')
 changed=set(report['changed_ids']);added=set(report['new_ids']);regional=set(report['selected_regions']['Germany']);german=set(report['region_source_ids']['Germany']);old={p:geometry(source['polygons'][p]) for p in changed-added};new={p:geometry(target['polygons'][p]) for p in changed}
 class Checks(unittest.TestCase):
  def test_regional_count_and_standard_ids(self):
   self.assertEqual(len(german),68);self.assertEqual(len(regional),89);self.assertEqual(len(added),21);self.assertEqual(set(ts)-set(rs),added);self.assertFalse(set(rs)-set(ts));self.assertEqual(set(ts),set(target['polygons']));self.assertTrue(all(re.fullmatch(r'WLD-\d{6}',p) for p in added));self.assertEqual(len(report['selected_regions']['Low Countries']),11)
  def test_shared_union_no_gaps_overlap_and_no_micro_fragments(self):
   a=U(list(old.values()));b=U(list(new.values()));self.assertLess(a.symmetric_difference(b).area,1e-6);self.assertLess(abs(sum(g.area for g in new.values())-b.area),1e-6)
   inherited=[v for g in old.values() for v in parts(g)]
   for p,g in new.items():
    self.assertTrue(g.is_valid,p);self.assertTrue(g.contains(Point(*map(float,ts[p][2:4]))),p)
    if p in regional:self.assertGreaterEqual(g.area,12,p)
    for piece in sorted(parts(g),key=lambda q:-q.area)[1:]:self.assertTrue(any(piece.symmetric_difference(q).area<1e-7 for q in inherited),p)
  def test_low_countries_internal_borders_retained(self):
   from shapely.strtree import STRtree
   ids=[p for p,r in rs.items() if r[1] not in ('Sea Zone','Ocean')];shapes=[geometry(source['polygons'][p]) for p in ids];tree=STRtree(shapes)
   for p in changed-added-german:
    g=old[p]
    for j in tree.query(g):
     q=ids[int(j)]
     if p==q or q in german or rs[p][4]!=rs[q][4]:continue
     edge=g.boundary.intersection(shapes[int(j)].boundary)
     for n in (p,q):self.assertLess(edge.difference(geometry(target['polygons'][n]).boundary.buffer(1e-7)).length,1e-6,(p,q))
  def test_owner_lineage_cores_and_capitals(self):
   for p in regional:
    donor=max(report['overlap_areas'][p],key=report['overlap_areas'][p].get);self.assertEqual(ts[p][4],rs[donor][4]);self.assertEqual(json.loads(ts[p][10]),json.loads(rs[donor][10]))
    for field in (9,11):
     expected={k:v for q in report['overlap_areas'][p] for k,v in json.loads(rs[q][field]).items()};self.assertEqual(json.loads(ts[p][field]),expected)
   countries=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text())
   for c in countries['countries']:
    p=c.get('capital_provinces',{}).get(m)
    if p in changed:self.assertEqual(ts[p][4],c['tag']);self.assertTrue(new[p].covers(Point(*map(float,rs[p][2:4]))),(p,'original capital anchor'))
  def test_connections_and_catalogues(self):
   for p,r in ts.items():
    links=set(filter(None,r[5].split(';')));self.assertTrue(links<=ts.keys(),p)
    for q in links:self.assertIn(p,ts[q][5].split(';'),(p,q))
    if json.loads(r[12]).get('impassable'):self.assertFalse(links,p)
   profiles=json.loads((STAGE/'data/scenarios/historical_demographics_1400.json').read_text())['maps'][m]
   names=json.loads((STAGE/'data/scenarios/province_names.json').read_text())['maps'][m]
   regions=json.loads((STAGE/'data/scenarios/regions.json').read_text())['maps'][m]['regions'];areas=json.loads((STAGE/'data/scenarios/areas.json').read_text())['maps'][m]['areas']
   for p in regional:
    self.assertIn(p,profiles);self.assertTrue(names[p]);self.assertEqual(sum(p in a['provinces'] for a in regions.values()),1);self.assertEqual(sum(p in a['provinces'] for a in areas.values()),1)
   from core.map_editor_document import MapDocument
   d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');d.rows=ts;d.geometry=target
   for name in d.catalogs:d.catalogs[name]=json.loads((STAGE/'data/scenarios'/name).read_text())
   d.validate()
   from core.editor_memberships import validate_market_catalog
   from core.intelligence import RegionCatalog
   from core.areas import AreaCatalog
   validate_market_catalog(d);territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in ts.items()}
   catalog=RegionCatalog(d.catalogs['regions.json']['maps'][m],territories);AreaCatalog(d.catalogs['areas.json']['maps'][m],catalog,territories)
  def test_national_borders_included_and_geographic_guides_retained(self):
   fronts=report['national_fronts'];self.assertTrue(fronts['cartographic_fits']);guided={tuple(sorted(e['provinces'])) for e in fronts['geographic_fits']};organic={tuple(sorted(e['provinces'])) for e in fronts['cartographic_fits']};self.assertFalse(guided&organic)
   for e in fronts['cartographic_fits']+fronts['geographic_fits']:self.assertNotEqual(ts[e['provinces'][0]][4],ts[e['provinces'][1]][4]);self.assertTrue(set(e['provinces'])&set(report['selected_ids']))
  def test_unaffected_water_coasts_and_cache(self):
   self.assertEqual(source['water_raster_cache'],target['water_raster_cache'])
   for p in set(rs)-changed:
    self.assertEqual(source['polygons'][p],target['polygons'][p],p)
    if p in source['land_raster_cache']['polygons']:self.assertEqual(source['land_raster_cache']['polygons'][p],target['land_raster_cache']['polygons'][p],p)
   from renderer_next.source import land_fill_cache,water_fill_cache
   self.assertTrue(land_fill_cache(target,ts));self.assertTrue(water_fill_cache(target,ts))
   for c in report['fill_components']:self.assertLess(c['coverage_error'],1e-6)
 result=unittest.TextTestRunner(verbosity=2,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
 for name in ('tools/german_fronts_v222.py','tools/validate_german_v222.py','tools/national_only_v220.py','tools/regional_mesh_bake.py','tools/regional_rebuild_v219.py','tests/native_pixels_v222.py','tests/native_german_v222.py','world_conquest_v065_game.py'):py_compile.compile(str(ROOT/name),doraise=True)
 dump(ROOT/f'validation_current/focused_tests_v222_{m}.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),compilation=True,changed=len(changed)))
 previews(report,source,target,rs|ts)
 if not result.wasSuccessful():sys.exit(1)

def previews(report,before,after,rs):
 from tools.validate_national_v220 import previews as draw
 # Stable old-ID windows permit identical framing despite the new province IDs.
 for label,ids in {'Germany':report['region_source_ids']['Germany'],'Low Countries':report['selected_regions']['Low Countries']}.items():
  draw(MAP,dict(national_fronts=dict(cartographic_fits=[dict(provinces=ids,transferred_area=1)])),before,after,rs,scope=label.lower().replace(' ','_'),limit=1,release='v222',previous='v221',caption='regional rebuild '+label)
if __name__=='__main__':main()
