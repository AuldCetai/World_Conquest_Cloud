"""Focused installed Alaska14 coverage, graph and reference checks."""
import json,unittest,zipfile
from pathlib import Path
from core.map_editor_document import MapDocument
from shapely.geometry import Polygon
from shapely import union_all as U
def geometry(rings):return U([Polygon(r) for r in rings if len(r)>=3])
from shapely.geometry import Point
from core.editor_memberships import validate_market_catalog
from core.areas import AreaCatalog
from core.intelligence import RegionCatalog
ROOT=Path(__file__).resolve().parents[1];STAGE=ROOT
class AlaskaTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.reports=json.loads((ROOT/'validation_current/alaska_v200.json').read_text())['maps']
  cls.oldreports=json.loads((ROOT/'validation_current/regions_v199.json').read_text())['maps']
 def test_exact_footprint_four_more_and_other_geometry_retained(self):
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v199.zip') as z:
   for r in self.reports:
    mid=r['map'];d=MapDocument(STAGE/f'maps/{mid}/wc_world_map.txt');old=json.loads(z.read(f'World_Conquest_v199/maps/{mid}/province_polygons.json'));ids=set(next(v for v in self.oldreports if v['map']==mid)['alaska_ids']);new=set(r['alaska_ids'])
    self.assertEqual(len(new),14);self.assertEqual(len(d.rows),len(old['polygons'])+4);self.assertTrue(ids<=new)
    self.assertLess(U([geometry(old['polygons'][p]) for p in ids]).symmetric_difference(U([geometry(d.geometry['polygons'][p]) for p in new])).area,1e-7)
    self.assertEqual(old['water_raster_cache'],d.geometry['water_raster_cache'])
    for p,rings in old['polygons'].items():
     if p not in ids:self.assertEqual(rings,d.geometry['polygons'][p],p)
    for p in new:
     g=geometry(d.geometry['polygons'][p]);self.assertTrue(g.is_valid and g.covers(Point(*map(int,d.rows[p][2:4]))))
    shapes=[geometry(d.geometry['polygons'][p]) for p in new]
    self.assertLess(sum(g.area for g in shapes)-U(shapes).area,1e-6)
 def test_catalogs_and_graph(self):
  for r in self.reports:
   d=MapDocument(STAGE/f"maps/{r['map']}/wc_world_map.txt");d.catalogs={p.name:json.loads(p.read_text()) for p in (STAGE/'data/scenarios').glob('*.json')};d.validate();validate_market_catalog(d)
   for p,row in d.rows.items():
    for q in filter(None,row[5].split(';')):self.assertIn(p,d.rows[q][5].split(';'))
   for p in r['alaska_ids']:self.assertTrue(d.rows[p][5],p)
   territories={p:(int(float(v[2])),int(float(v[3])),v[1]) for p,v in d.rows.items()};rc=RegionCatalog(d.catalogs['regions.json']['maps'][r['map']],territories);ac=AreaCatalog(d.catalogs['areas.json']['maps'][r['map']],rc,territories)
   for p in r['alaska_ids']:self.assertIn(p,ac.assignment)
if __name__=='__main__':unittest.main()
