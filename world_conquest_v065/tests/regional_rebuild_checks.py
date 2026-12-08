"""Focused installed/candidate regional-rebuild invariants."""
import hashlib,json,math,os,sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import geometry,U,Point
from core.map_editor_document import MapDocument

class RegionalRebuildChecks(unittest.TestCase):
 release=None
 baseline=None
 map_id="world_1400"
 @classmethod
 def setUpClass(cls):
  base=Path(os.environ.get('WC_AUTHORING_ROOT',ROOT))
  cls.report=json.loads((base/'report.json'if base!=ROOT else ROOT/f'validation_current/regions_{cls.release}.json').read_text(encoding='utf-8'))['maps'];cls.report=next(r for r in cls.report if r['map']==cls.map_id)
  cls.d=MapDocument(base/f'maps/{cls.map_id}/wc_world_map.txt')
  if base!=ROOT:
   for name in cls.d.catalogs:cls.d.catalogs[name]=json.loads((base/'data/scenarios'/name).read_text(encoding='utf-8'))
   cls.d.countries=json.loads((base/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'))
  cls.profiles=json.loads((base/'data/scenarios/historical_demographics_1400.json').read_text(encoding='utf-8'))['maps'][cls.map_id]
  with zipfile.ZipFile(ROOT.parent/f'World_Conquest_{cls.baseline}.zip')as z:
   cls.old=json.loads(z.read(f'World_Conquest_{cls.baseline}/maps/{cls.map_id}/province_polygons.json'))
   cls.rows={v[0]:v for line in z.read(f'World_Conquest_{cls.baseline}/maps/{cls.map_id}/wc_world_map.txt').decode().splitlines()if '|'in line and not line.lstrip().startswith((';','#'))for v in[[s.strip()for s in line.split('|')]]}
   cls.oldreport=json.loads(z.read(f'World_Conquest_{cls.baseline}/validation_current/regions_{cls.baseline}.json'))
   cls.oldprofiles=json.loads(z.read(f'World_Conquest_{cls.baseline}/data/scenarios/historical_demographics_1400.json'))['maps'][cls.map_id]
  cls.before={n:geometry(cls.old['polygons'][n])for n in cls.report['original_ids']}
  cls.after={n:geometry(cls.d.geometry['polygons'][n])for n in cls.report['changed_ids']}

 def test_fixed_envelope_and_historical_ownership(self):
  self.check_counts()
  before=U(list(self.before.values()));delta=before.symmetric_difference(U(list(self.after.values())))
  self.assertLess(delta.area,1e-4)
  self.assertLess(delta.difference(before.boundary.buffer(1e-6)).area,1e-8,'No footprint drift beyond microscopic Boolean rounding')
  # Summed cell areas minus a many-polygon union amplifies overlay rounding.
  # Inspect actual pairwise intersections and bound their width as well.
  from shapely.strtree import STRtree
  shapes=list(self.after.values());tree=STRtree(shapes);overlap_area=0.
  names=list(self.after);source_fronts={}
  def key(n,old=False):
   row=self.rows[n]if old else self.d.rows[n]
   region=self.report['regional_selection'][n]if old else self.report['states'][n]
   return(region,row[4],json.loads(row[10])['tag'])
  def source_front(k):
   if k not in source_fronts:source_fronts[k]=U([g for n,g in self.before.items()if key(n,True)==k])
   return source_fronts[k]
  for i,g in enumerate(shapes):
   for j in tree.query(g):
    j=int(j)
    if j<=i:continue
    overlap=g.intersection(shapes[j]);overlap_area+=overlap.area
    self.assertLess(overlap.area,1e-5)
    if overlap.area>1e-10:
     outside=max(overlap.difference(g.boundary.buffer(1e-6)).area,overlap.difference(shapes[j].boundary.buffer(1e-6)).area)
     if outside>1e-10:
      # Source political/regional masks can already have a microscopic
      # overlap. Retaining those fronts must not be reported as a new one.
      a,b=key(names[i]),key(names[j]);self.assertNotEqual(a,b)
      inherited=source_front(a).intersection(source_front(b)).intersection(overlap.envelope.buffer(1))
      self.assertLess(overlap.difference(inherited.buffer(1e-6)).area,1e-10,'New overlap outside inherited source fronts')
  self.assertLess(overlap_area,1e-4)
  for owner in {self.rows[n][4]for n in self.before}:
   a=U([g for n,g in self.before.items()if self.rows[n][4]==owner]);b=U([g for n,g in self.after.items()if self.d.rows[n][4]==owner])
   self.assertLess(a.symmetric_difference(b).area,1e-5,owner)
  for n,g in self.after.items():self.assertTrue(g.is_valid and g.contains(Point(*map(int,self.d.rows[n][2:4]))),n)

 def test_unchanged_regions_water_and_fill(self):
  for n,g in self.old['polygons'].items():
   if n not in self.before:
    self.assertEqual(g,self.d.geometry['polygons'][n],n)
    self.assertEqual(self.rows[n][:5]+self.rows[n][6:],self.d.rows[n][:5]+self.d.rows[n][6:],n)
    if n in self.oldprofiles:self.assertEqual(self.oldprofiles[n],self.profiles[n],n)
    if n in self.old['land_raster_cache']['polygons']:self.assertEqual(self.old['land_raster_cache']['polygons'][n],self.d.geometry['land_raster_cache']['polygons'][n],n)
  self.assertEqual(self.old['water_raster_cache'],self.d.geometry['water_raster_cache'])
  self.assertGreater(sum(self.before[n].symmetric_difference(self.after[n]).area for n in self.after if n in self.before),100)

 def test_cache_and_links(self):
  self.d.validate()
  cache=self.d.geometry['land_raster_cache'];fills=U([geometry(cache['polygons'][n])for n in self.after])
  expected=U(list(self.before.values())+[geometry(self.old['land_raster_cache']['polygons'][n])for n in self.before])
  self.assertLess(expected.difference(fills).area,1e-5)
  self.assertLess(fills.difference(expected.buffer(.02)).area,1e-5)
  core={n:self.d.geometry['polygons'][n]for n in cache['polygons']}
  self.assertEqual(cache['source_sha256'],hashlib.sha256(json.dumps(core,sort_keys=True,separators=(',',':')).encode()).hexdigest())
  for n,r in self.d.rows.items():
   for q in filter(None,r[5].split(';')):self.assertIn(n,self.d.rows[q][5].split(';'))
  regions=self.d.catalogs['regions.json']['maps'][self.map_id]['regions']
  removed=set(self.report['removed_ids'])
  for collection in(self.d.rows,self.d.geometry['polygons'],cache['polygons'],self.profiles):self.assertFalse(removed.intersection(collection))
  self.assertFalse(removed.intersection(n for region in regions.values()for n in region['provinces']))
  for n in self.after:
   self.assertTrue(self.d.rows[n][5],n+' isolated')
   self.assertEqual(sum(n in r['provinces']for r in regions.values()),1)
  for country in self.d.countries['countries']:
   capital=country.get('capital_provinces',{}).get(self.map_id)
   if capital in self.after:
    self.assertIn(capital,self.d.rows)
    if not any(row[4]==country['tag']for row in self.rows.values()):
     # Dormant baseline tags may retain a capital reference owned by another tag.
     # A remesh must preserve that source owner, not invent new holdings.
     self.assertIn(capital,self.rows)
     self.assertEqual(self.d.rows[capital][4],self.rows[capital][4])
    else:self.assertEqual(self.d.rows[capital][4],country['tag'])

 def test_demographics_and_political_titles(self):
  for n,weights in self.report['overlap_areas'].items():
   total=sum(weights.values())
   for category in('cultures','religions'):
    expected={}
    for old,w in weights.items():
     for k,v in self.oldprofiles[old][category].items():expected[k]=expected.get(k,0)+v*w/total
    self.assertEqual(expected,self.profiles[n][category])
   for field in(9,11):
    expected={}
    for old in weights:expected.update(json.loads(self.rows[old][field]))
    self.assertEqual(expected,json.loads(self.d.rows[n][field]))

