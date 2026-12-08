"""Independent staged v231 geography contracts and paired offline previews."""
import argparse,hashlib,json,math,re,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from shapely.geometry import Point,box
from shapely.strtree import STRtree
from tools.regional_rebuild_v231 import stage_for,is_land,blocked
from tools.us_states_v186 import geometry,parts,U,projected
from tools.southward_v216 import dump

def read_rows(path):return {r[0]:r for line in path.read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}

def previews(map_id,report,source,target,old_rows,new_rows,output=None):
 from PIL import Image,ImageDraw
 colors={c['tag']:c['color'] for c in json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'))['countries']}
 for region,ids in report['region_source_ids'].items():
  envelope=U([geometry(source['polygons'][p]) for p in ids]);x0,y0,x1,y1=envelope.bounds
  # Separate Far East on the same geographic window; no auto-fit after changes.
  scale=min(1100/(x1-x0),750/(y1-y0));size=(round((x1-x0)*scale)+30,round((y1-y0)*scale)+55)
  for phase,payload,rows in [('before',source,old_rows),('after',target,new_rows)]:
   image=Image.new('RGB',size,'#153244');pen=ImageDraw.Draw(image)
   pen.text((10,8),f'{map_id} / {region} / {phase} — offline geometry preview',fill='white')
   for p,rings in payload['polygons'].items():
    if not is_land(rows[p]):continue
    for ring in rings:
     if not ring or max(x for x,y in ring)<x0 or min(x for x,y in ring)>x1 or max(y for x,y in ring)<y0 or min(y for x,y in ring)>y1:continue
     color='#756e62' if blocked(rows[p]) else colors.get(rows[p][4],'#899580')
     pen.polygon([((x-x0)*scale+15,(y-y0)*scale+35) for x,y in ring],fill=color)
   # Draw authoritative dissolved outlines, not triangulation/decomposition cuts.
   bounds=box(x0,y0,x1,y1)
   for p,rings in payload['polygons'].items():
    if not is_land(rows[p]):continue
    xy=[point for ring in rings for point in ring]
    if max(x for x,y in xy)<x0 or min(x for x,y in xy)>x1 or max(y for x,y in xy)<y0 or min(y for x,y in xy)>y1:continue
    g=geometry(rings)
    for component in parts(g):
     pen.line([((x-x0)*scale+15,(y-y0)*scale+35) for x,y in component.exterior.coords],fill='#26352d',width=1)
   image.save((output or ROOT/'validation_current')/f'{report["release"]}_{map_id}_{region.lower()}_{phase}.png')

def validate(map_id,geometry_only=False,output=None,expected_ratios=None):
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 assert hashlib.sha256((ROOT/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256'],'Paired comparison requires the unmodified pre-release source'
 source=json.loads((ROOT/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'));target=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 old_rows=read_rows(ROOT/f'maps/{map_id}/wc_world_map.txt');rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt')
 changed=set(report['changed_ids']);removed=set(report['removed_ids']);old_ids=set(report['original_ids'])
 old={p:geometry(source['polygons'][p]) for p in old_ids};new={p:geometry(target['polygons'][p]) for p in changed};merged=U(list(new.values()));source_union=U(list(old.values()))
 class Geography(unittest.TestCase):
  def test_count_reductions_and_standard_ids(self):
   self.assertEqual(set(old_rows)-set(rows),removed);self.assertEqual(set(rows)-set(old_rows),set(report['new_ids']))
   self.assertTrue(all(re.fullmatch(r'(WLD|NAM)-\d{6}',p) for p in rows))
   self.assertEqual(set(rows),set(target['polygons']))
   for name,budget in report['budgets'].items():
    before=budget['before'];factor=(expected_ratios if expected_ratios is not None else {'Siberia':.65,'Canada':.8}).get(name,1)
    self.assertEqual(budget['after'],round(before*factor));self.assertEqual(budget['after'],budget['target'])
    actual=sum(p in rows and label.split('@')[0]==name for p,label in report['states'].items())+len(set(report['protected_ids'])&set(report['region_source_ids'][name]))
    self.assertEqual(actual,budget['target'],(name,'actual surviving regional IDs'))
  def test_no_gaps_overlap_and_unchanged_water(self):
   self.assertLess(source_union.symmetric_difference(merged).area,1e-6)
   self.assertLess(abs(sum(g.area for g in new.values())-merged.area),1e-6)
   self.assertEqual(source['water_raster_cache'],target['water_raster_cache'])
   for p,r in old_rows.items():
    if not is_land(r):self.assertEqual(source['polygons'][p],target['polygons'][p])
    elif p not in changed|removed:self.assertEqual(source['polygons'][p],target['polygons'][p])
  def test_valid_polygons_anchors_and_no_disconnected_mainland(self):
   protected=[geometry(source['polygons'][p]) for p in report['protected_ids']]
   land=parts(U(list(old.values())+protected));tree=STRtree(land)
   for p,g in new.items():
    self.assertTrue(g.is_valid,p);self.assertTrue(g.contains(Point(*map(float,rows[p][2:4]))),p)
    if p in report['modern_country_of']:self.assertGreaterEqual(g.area,12 if map_id=='world_1400' else 60,(p,'microprovince'))
    pieces=sorted(parts(g),key=lambda q:-q.area)
    if len(pieces)<2:continue
    anchor=Point(*map(float,rows[p][2:4]));main=next(q for q in pieces if q.covers(anchor))
    primary=set(map(int,tree.query(main.representative_point(),predicate='intersects')))
    for piece in pieces:
     if piece is main or piece.area<1e-8:continue
     others=set(map(int,tree.query(piece.representative_point(),predicate='intersects')))
     self.assertFalse(primary&others,(p,'detached mainland',piece.area,piece.bounds))
  def test_modern_country_constraints_and_tag_borders(self):
   from shapely import from_wkb
   domains={k:(from_wkb(report['modern_constraint_wkb'][k]) if k in report.get('modern_constraint_wkb',{}) else geometry(v)) for k,v in report['modern_domains'].items()}
   for key,wkb in report.get('constraint_before_roundoff_wkb',{}).items():
    frozen=from_wkb(wkb);delta=domains[key].difference(frozen)
    self.assertLess(delta.area,.001,(key,'constraint rounding area cap'))
    if not delta.is_empty:self.assertLess(delta.difference(frozen.buffer(.0001)).area,1e-10,(key,'four-decimal coordinate bound'))
   for p,key in report['modern_country_of'].items():self.assertLess(new[p].difference(domains[key]).area,1e-6,p)
   fits=report['national_fronts']['cartographic_fits']
   # Single-owner rebuilds need no national front; any recorded front must
   # refer to surviving provinces. Authoring still enables national edits.
   for edit in fits:self.assertTrue(set(edit['provinces'])<=set(rows))
   if expected_ratios is None and map_id=='world_1400':self.assertTrue(any(rows[e['provinces'][0]][4]!=rows[e['provinces'][1]][4] for e in fits))
  def test_no_obsolete_catalog_ids_or_invalid_connections(self):
   from core.map_editor_document import MapDocument
   from core.editor_memberships import validate_market_catalog
   from core.intelligence import RegionCatalog
   from core.areas import AreaCatalog
   d=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt');d.rows=rows;d.geometry=target
   for name in d.catalogs:d.catalogs[name]=json.loads((stage/'data/scenarios'/name).read_text(encoding='utf-8'))
   d.countries=json.loads((stage/'data/countries'/d.country_file).read_text(encoding='utf-8'))
   d.validate();validate_market_catalog(d)
   territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in rows.items()}
   regions=RegionCatalog(d.catalogs['regions.json']['maps'][map_id],territories)
   AreaCatalog(d.catalogs['areas.json']['maps'][map_id],regions,territories)
   for name in ('historical_demographics_1400.json','province_names.json'):
    self.assertFalse(removed&d.catalogs[name]['maps'][map_id].keys())
   for c in d.countries['countries']:
    p=c.get('capital_provinces',{}).get(map_id)
    if p is not None:self.assertIn(p,rows)
   for p,row in rows.items():
    if blocked(row):self.assertFalse(row[5]);self.assertEqual(row[4],'Neutral')
    elif p in changed and is_land(row):self.assertTrue(row[5],(p,'unreachable rebuilt province'))
    for q in filter(None,row[5].split(';')):self.assertIn(p,rows[q][5].split(';'))
  def test_source_matched_fill_caches(self):
   if geometry_only:return
   from renderer_next.source import land_fill_cache,water_fill_cache
   self.assertTrue(land_fill_cache(target,rows));self.assertTrue(water_fill_cache(target,rows))
   self.assertFalse(removed&target['land_raster_cache']['polygons'].keys())
   for p in set(old_rows)-changed-removed:
    if p in source['land_raster_cache']['polygons']:self.assertEqual(source['land_raster_cache']['polygons'][p],target['land_raster_cache']['polygons'][p],p)
 result=unittest.TextTestRunner(verbosity=2,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(Geography))
 dump((output or ROOT/'validation_current')/f'validation_{report["release"]}_{map_id}{"_geometry" if geometry_only else ""}.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),candidate_sha256=hashlib.sha256((stage/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest(),source_sha256=report['source_sha256']))
 if not geometry_only:previews(map_id,report,source,target,old_rows,rows,output)
 if not result.wasSuccessful():raise SystemExit(1)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--map',default='world_1400');parser.add_argument('--geometry-only',action='store_true');args=parser.parse_args();validate(args.map,args.geometry_only)
