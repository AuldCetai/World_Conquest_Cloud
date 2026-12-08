"""Shared offline mask and fragment regression cases."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v190 import geometry,parts,Point,U
class BoundedOverlay(unittest.TestCase):
 def test_bounded_support_matches_full_overlay_with_holes(self):
  from shapely.geometry import box,Polygon
  from shapely.ops import clip_by_rect
  support=box(0,0,50,50).difference(box(10,10,20,20)).union(box(80,0,100,50))
  for guard in(box(5,5,25,25),box(40,-1,85,15),Polygon([(0,0),(12,0),(4,9)]).buffer(.01)):
   bounded=clip_by_rect(support,*guard.envelope.buffer(.01).bounds)
   self.assertTrue(bounded.is_valid)
   self.assertLess(support.intersection(guard).symmetric_difference(bounded.intersection(guard)).area,1e-12)

 def test_distant_rounding_ribbons_do_not_hide_real_expansion(self):
  from shapely.geometry import box
  from tools.southern_prototype_v185 import cache_boundary_audit
  allowed=box(0,0,1000,1000).union(box(10000,0,11000,1000))
  rounded=box(0,0,1000+5e-9,1000).union(box(10000,0,11000+5e-9,1000))
  self.assertLess(cache_boundary_audit(rounded,allowed)['outside_distance_band_area'],1e-10)
  with self.assertRaises(AssertionError):cache_boundary_audit(allowed.union(box(11000,0,11000.001,.005)),allowed)
  from tools.southern_prototype_v185 import clip_cache_rounding
  support=box(0,0,10,10);protrusion=box(10,0,10.00001,.01)
  actual=support.union(protrusion);cache={'polygons':{'A':[list(p.exterior.coords[:-1])for p in parts(actual)]}}
  self.assertGreater(clip_cache_rounding(cache,{'A':support},actual,support),0)
  repaired=geometry(cache['polygons']['A']);self.assertLess(repaired.symmetric_difference(support).area,1e-12)
  self.assertEqual(cache_boundary_audit(repaired,support)['area'],0)
  from types import SimpleNamespace
  from tools.regional_rebuild_v190 import resolve_overlaps
  def row(x):
   v=['']*13;v[2:4]=[str(x),'5'];v[12]='{}';return v
  shapes={'A':box(0,0,10,10),'B':box(9.99999,0,20,10)};before=U(list(shapes.values()))
  repairs=resolve_overlaps(SimpleNamespace(rows={'A':row(5),'B':row(15)}),shapes)
  self.assertEqual(len(repairs),1);self.assertEqual(shapes['A'].intersection(shapes['B']).area,0)
  self.assertLess(U(list(shapes.values())).symmetric_difference(before).area,1e-12)

 def test_disconnected_minority_joins_adjoining_foreign_mainland(self):
  from types import SimpleNamespace
  from shapely.geometry import box
  from tools.regional_rebuild_v190 import connected_fragments
  def row(n,owner):
   v=['']*13;v[0]=n;v[2:4]=['2','2'];v[4]=owner;v[10]=json.dumps(dict(tag=owner));v[12]='{}';return v
  profiles={'A':dict(cultures={'X':1.},religions={'R':1.}),'B':dict(cultures={'Y':1.},religions={'R':1.})}
  d=SimpleNamespace(map_id='toy',rows={'A':row('A','AAA'),'B':row('B','BBB')},countries={'countries':[]},catalogs={'historical_demographics_1400.json':{'maps':{'toy':profiles}}})
  shapes={'A':box(0,0,10,10).union(box(21,0,22,10)),'B':box(10,0,21,10)}
  result,report=connected_fragments(d,shapes)
  self.assertTrue(result['A'].equals(box(0,0,10,10)))
  self.assertTrue(result['B'].equals(box(10,0,22,10)))
  self.assertEqual(len(report['transfers']),1)
  self.assertEqual(report['transfers'][0]['owner_before'],'AAA')
  self.assertEqual(report['transfers'][0]['owner_after'],'BBB')
  self.assertAlmostEqual(profiles['B']['cultures']['X'],10/120)

if __name__=='__main__':unittest.main()

