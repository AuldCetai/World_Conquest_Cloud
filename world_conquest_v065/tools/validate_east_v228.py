"""Focused independent geometry, graph, lineage and cache checks for v228."""
import hashlib,json,py_compile,re,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.east_v228 import STAGE,MAP,countries,label
from tools.us_states_v186 import geometry,parts,U
from tools.southward_v216 import dump
from shapely.geometry import Point

def rows(path):return {r[0]:r for line in path.read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}

def main():
 m=MAP;source=json.loads((ROOT/f'maps/{m}/province_polygons.json').read_text(encoding='utf-8-sig'));target=json.loads((STAGE/f'maps/{m}/province_polygons.json').read_text(encoding='utf-8-sig'));report=json.loads((STAGE/'report.json').read_text(encoding='utf-8-sig'));rs=rows(ROOT/f'maps/{m}/wc_world_map.txt');ts=rows(STAGE/f'maps/{m}/wc_world_map.txt')
 changed=set(report['changed_ids']);added=set(report['new_ids']);regional=set(report['modern_country_of']);old={p:geometry(source['polygons'][p]) for p in changed-added};new={p:geometry(target['polygons'][p]) for p in changed}
 class Checks(unittest.TestCase):
  def test_regional_count_and_standard_ids(self):
   for region,budget in report['budgets'].items():
    n=budget['before'];self.assertGreaterEqual(budget['after'],n)
    if region!='Context':self.assertLessEqual(budget['after'],__import__('math').floor(n*1.15))
    elif region=='Context':self.assertEqual(budget['after'],n)
   self.assertEqual(set(ts)-set(rs),added);self.assertFalse(set(rs)-set(ts));self.assertEqual(set(ts),set(target['polygons']));self.assertTrue(all(re.fullmatch(r'WLD-\d{6}',p) for p in added))
   start=max(int(p.split('-')[1]) for p in rs if p.startswith('WLD-'))+1;self.assertEqual({int(p.split('-')[1]) for p in added},set(range(start,start+len(added))))
  def test_shared_union_no_gaps_overlap_and_no_micro_fragments(self):
   a=U(list(old.values()));b=U(list(new.values()));self.assertLess(a.symmetric_difference(b).area,1e-6);self.assertLess(abs(sum(g.area for g in new.values())-b.area),1e-6)
   from tools.east_v228 import source_islands
   islands=source_islands(source,report['original_ids'])
   inherited=[v for g in old.values() for v in parts(g)]+[v for rings in report['modern_domains'].values() for v in parts(geometry(rings))]+parts(U(list(old.values())))
   for p,g in new.items():
    self.assertTrue(g.is_valid,p);self.assertTrue(g.contains(Point(*map(float,ts[p][2:4]))),p)
    if p in added:self.assertGreaterEqual(g.area,12,p)
    for piece in sorted(parts(g),key=lambda q:-q.area)[1:]:self.assertTrue(any(abs(piece.area-q.area)<1e-7 and piece.symmetric_difference(q).area<1e-7 for q in inherited) or any(piece.difference(q).area<1e-8 for q in islands),p)
  def test_modern_borders_are_province_edges(self):
   cs=countries();domains={c:geometry(v) for c,v in report['modern_domains'].items()};mask=U([g for p,g in old.items() if p not in report['front_neighbours']])
   for p in regional:self.assertLess(new[p].difference(domains[report['modern_country_of'][p]]).area,1e-6,p)
   # Independent reference lines, clipped to inhabited edit support. Coast
   # registration and below-resolution microstates are explicitly excluded.
   interior=mask.buffer(-.02);buffers={}
   for c,g in cs.items():
    if c not in domains:continue
    edges=[g.boundary.intersection(h.boundary) for other,h in cs.items() if other!=c and g.envelope.intersects(h.envelope)]
    line=U(edges).intersection(interior)
    for p in regional:
     if report['modern_country_of'][p]!=c or line.is_empty or not line.envelope.intersects(new[p].envelope):continue
     if p not in buffers:buffers[p]=new[p].boundary.buffer(1e-7)
     line=line.difference(buffers[p])
    # Sub-resolution country slivers cannot support an integer location.
    # Independently constrain this exception to <=12 area connected pieces.
    slivers=cs[c].intersection(mask).symmetric_difference(domains[c])
    allowed=[g for g in parts(slivers) if g.area<12]
    if allowed:line=line.difference(U(allowed).buffer(1e-7))
    self.assertLess(line.length,1e-5,c)
  def test_owner_lineage_cores_and_capitals(self):
   barriers={v['province'] for v in report.get('new_impassable',[])}
   for p in regional:
    if p in rs:self.assertEqual(ts[p][4],'Neutral' if p in barriers else rs[p][4],p)
    for field in (9,11):
     expected={k:v for q in report['overlap_areas'][p] for k,v in json.loads(rs[q][field]).items()}
     if field==9 and ts[p][4]!='Neutral':expected.setdefault(ts[p][4],dict(since_day=1,expires_day=None))
     if field==9:
      for tag,ids in report.get('added_historical_cores',{}).items():
       if p in ids:expected[tag]=dict(since_day=1,expires_day=None)
     if p in barriers:expected={}
     self.assertEqual(json.loads(ts[p][field]),expected)
   countries=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8-sig'))
   for c in countries['countries']:
    p=c.get('capital_provinces',{}).get(m)
    if p in changed:self.assertEqual(ts[p][4],rs[p][4]);self.assertTrue(new[p].covers(Point(*map(float,rs[p][2:4]))),(p,'original capital anchor'))
  def test_connections_and_catalogues(self):
   for p,r in ts.items():
    links=set(filter(None,r[5].split(';')));self.assertTrue(links<=ts.keys(),p)
    if p in added:self.assertTrue(links,(p,'new isolated province'))
    for q in links:self.assertIn(p,ts[q][5].split(';'),(p,q))
    if json.loads(r[12]).get('impassable'):self.assertFalse(links,p)
   profiles=json.loads((STAGE/'data/scenarios/historical_demographics_1400.json').read_text(encoding='utf-8-sig'))['maps'][m]
   names=json.loads((STAGE/'data/scenarios/province_names.json').read_text(encoding='utf-8-sig'))['maps'][m]
   regions=json.loads((STAGE/'data/scenarios/regions.json').read_text(encoding='utf-8-sig'))['maps'][m]['regions'];areas=json.loads((STAGE/'data/scenarios/areas.json').read_text(encoding='utf-8-sig'))['maps'][m]['areas']
   for p in regional:
    self.assertIn(p,profiles);self.assertTrue(names[p]);self.assertEqual(sum(p in a['provinces'] for a in regions.values()),1);self.assertEqual(sum(p in a['provinces'] for a in areas.values()),1)
   from core.map_editor_document import MapDocument
   d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');d.rows=ts;d.geometry=target
   for name in d.catalogs:d.catalogs[name]=json.loads((STAGE/'data/scenarios'/name).read_text(encoding='utf-8-sig'))
   d.validate()
   from core.editor_memberships import validate_market_catalog
   from core.intelligence import RegionCatalog
   from core.areas import AreaCatalog
   validate_market_catalog(d);territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in ts.items()}
   catalog=RegionCatalog(d.catalogs['regions.json']['maps'][m],territories);AreaCatalog(d.catalogs['areas.json']['maps'][m],catalog,territories)
  def test_national_borders_included_and_geographic_guides_retained(self):
   fronts=report['national_fronts'];self.assertTrue(fronts['cartographic_fits']);guided={tuple(sorted(e['provinces'])) for e in fronts['geographic_fits']};organic={tuple(sorted(e['provinces'])) for e in fronts['cartographic_fits']};self.assertFalse(guided&organic)
   self.assertTrue(any(ts[e['provinces'][0]][4]!=ts[e['provinces'][1]][4] for e in fronts['cartographic_fits']))
   for e in fronts['cartographic_fits']:
    p,q=e['provinces'];self.assertTrue({p,q}&set(report['selected_ids']))
    if ts[p][4]==ts[q][4]:self.assertNotEqual(report['allocation_states'][p],report['allocation_states'][q])
  def test_barriers_and_deliberate_cores(self):
   for entry in report['new_impassable']:
    p=entry['province'];self.assertFalse(ts[p][5]);self.assertEqual(ts[p][6],'none');self.assertTrue(json.loads(ts[p][12])['impassable']);self.assertTrue(entry['alternate_land_routes_preserved']);self.assertGreaterEqual(entry['elevation_screen']['above2500'],.5)
   self.assertTrue(report['added_historical_cores']['GORY']);self.assertFalse(any(r[4]=='GORY' for r in ts.values()))
   for region,budget in report['budgets'].items():self.assertGreaterEqual(budget.get('normal_after',budget['after']),budget['before'])
  def test_unaffected_water_coasts_and_cache(self):
   self.assertEqual(source['water_raster_cache'],target['water_raster_cache'])
   for p in set(rs)-changed:
    self.assertEqual(source['polygons'][p],target['polygons'][p],p)
    if p in source['land_raster_cache']['polygons']:self.assertEqual(source['land_raster_cache']['polygons'][p],target['land_raster_cache']['polygons'][p],p)
   if '--geometry-only' in sys.argv:return
   from renderer_next.source import land_fill_cache,water_fill_cache
   self.assertTrue(land_fill_cache(target,ts));self.assertTrue(water_fill_cache(target,ts))
   for c in report['fill_components']:self.assertLess(c['coverage_error'],1e-6)
 result=unittest.TextTestRunner(verbosity=2,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
 for name in ('tools/east_v228.py','tools/east_fill_v228.py','tools/east_history_v228.py','tools/install_east_v228.py','tools/package_v228.py','tools/validate_east_v228.py','tools/national_only_v220.py','tools/regional_mesh_bake.py','tools/regional_rebuild_v219.py','tests/native_pixels_v228.py','tests/native_east_v228.py','world_conquest_v065_game.py'):py_compile.compile(str(ROOT/name),doraise=True)
 dump(ROOT/f"validation_current/focused_tests_v228_{m}{'_geometry' if '--geometry-only' in sys.argv else ''}.json",dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),compilation=True,changed=len(changed)))
 previews(report,source,target,rs|ts)
 if not result.wasSuccessful():sys.exit(1)

def previews(report,before,after,rs):
 from tools.validate_national_v220 import previews as draw
 # Stable old-ID windows permit identical framing despite the new province IDs.
 groups={k:v for k,v in report['region_source_ids'].items() if not k.startswith('Repair ')}
 groups.update({p:[p,p] for p in report['repair_cohorts']})
 for label,ids in groups.items():
  if len(ids)==1:ids=ids*2
  draw(MAP,dict(national_fronts=dict(cartographic_fits=[dict(provinces=ids,transferred_area=1)])),before,after,rs,scope=label.lower().replace(' ','_'),limit=1,release='v228',previous='v227',caption='regional rebuild '+label)
if __name__=='__main__':main()
