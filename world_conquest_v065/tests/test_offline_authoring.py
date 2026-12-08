"""Focused v193 geography, topology, data and curved-Japan contracts."""
import os,sys,json,math,hashlib,zipfile,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v193 import geometry,Point,U,parts,MapDocument,land,blocked,australia_zones
from tools.southern_prototype_v185 import support_union,fill_support
from shapely.geometry import LineString
from shapely.ops import linemerge
from shapely.strtree import STRtree

class AuthoringRegressions(unittest.TestCase):
 def test_partial_triangulation_cannot_drop_source_fragments(self):
  from unittest.mock import patch
  from shapely.geometry import box,GeometryCollection
  from tools.southern_prototype_v185 import recovery_rings
  source=box(0,0,10,10).difference(box(2,2,4,4)).union(box(15,0,16,1))
  with patch('shapely.constrained_delaunay_triangles',return_value=GeometryCollection()):rings=recovery_rings(source)
  decoded=geometry(rings);self.assertLess(decoded.symmetric_difference(source).area,1e-8);self.assertFalse(decoded.covers(Point(3,3)));self.assertTrue(decoded.covers(Point(15.5,.5)))
 def test_small_fill_skirt_clamp_preserves_authoritative_land(self):
  from shapely.geometry import box
  from tools.southern_prototype_v185 import clip_edit_guard,support_union
  core=box(0,0,10,10);spill=box(9.99,4,10.10,4.1);fill=core.union(spill)
  cache={'polygons':{'a':[[list(p)for p in fill.exterior.coords[:-1]]]}}
  excess=fill.difference(core.buffer(.02));self.assertGreater(excess.area,1e-5)
  self.assertGreater(clip_edit_guard(cache,{'a':core},core,excess),0)
  actual=support_union([geometry(cache['polygons']['a'])]);self.assertLess(core.difference(actual).area,1e-8);self.assertLess(actual.difference(core.buffer(.02)).area,1e-8)
 def test_coastal_relaxation_does_not_lose_seed_land(self):
  from shapely import from_wkb
  from tools.southern_prototype_v185 import partition_intersection,organic_cells
  data=json.loads(zlib.decompress((ROOT/'tests/fixtures/coastal_overlay_v193.json.zlib').read_bytes()));mask,cell,seed=(from_wkb(data[k])for k in('mask','cell','seed'))
  self.assertTrue(mask.contains(seed)and cell.contains(seed));local=partition_intersection(cell,mask)
  self.assertTrue(local.contains(seed));self.assertGreater(local.area,1)
  # The regression is precisely GEOS losing this region in a full-mask
  # Boolean overlay. Independent point membership must establish support.
  a,b,c,d=local.bounds;checked=0
  for i in range(20):
   for j in range(20):
    p=Point(a+(i+.5)*(c-a)/20,b+(j+.5)*(d-b)/20)
    if local.contains(p):self.assertTrue(mask.covers(p));checked+=1
  self.assertGreater(checked,50)
  seeds,cells,_=organic_cells(mask,123,minimum_area=5,allow_straight_fallback=True,integer_seeds=True)
  self.assertEqual(len(cells),123);self.assertLess(U(cells).symmetric_difference(mask).area,1e-6)
  for seed,cell in zip(seeds,cells):self.assertTrue(cell.contains(seed))
 def test_curving_graph_retains_envelope_and_cell_ids(self):
  from shapely.geometry import box
  from tools.regional_rebuild_v193 import curve_network
  cells={'a':box(0,0,20,20),'b':box(20,0,40,20),'c':box(0,20,40,40)}
  new,report=curve_network(cells,1)
  self.assertEqual(set(new),set(cells));self.assertLess(U(list(new.values())).symmetric_difference(U(list(cells.values()))).area,1e-8)
  self.assertGreater(report['curved_chains'],0)
  self.assertGreater(new['a'].boundary.intersection(new['b'].boundary).hausdorff_distance(LineString([(20,0),(20,20)])),.01)

if __name__=='__main__':unittest.main()
