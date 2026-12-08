"""Castilian tiny-slice, marker scale/picking and Russian-core regressions."""
import json,sys,unittest,zipfile,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from tests.test_neutral_and_interface import PieTests
from core.pie_chart import draw_pie
from renderer_next.overlays import size,_OverlayBatch
from renderer_next.contracts import Overlay,Camera
class Checks(unittest.TestCase):
 def test_minor_slices_never_use_native_arcs_or_erase_majority(self):
  for tiny in (.0033333333,1e-14):
   c=PieTests.Canvas();draw_pie(c,dict(Majority=54.69,Second=21.69,Third=18.86,Fourth=2.85,Fifth=1.9,Sixth=.01,Trace=tiny),(0,0,100,100),'#000','#fff');self.assertEqual(c.calls[0][0],'oval');self.assertFalse(any(t=='arc' for t,*_ in c.calls));self.assertLess(len(c.calls),8)
 def test_polygon_area_matches_known_quarter_share(self):
  c=PieTests.Canvas();draw_pie(c,{'Majority':3,'Minority':1},(0,0,100,100),'#000','#fff');xy=next(coords for kind,coords,kw in c.calls if kind=='polygon');pts=list(zip(xy[::2],xy[1::2]));area=abs(sum(x*y2-x2*y for (x,y),(x2,y2) in zip(pts,pts[1:]+pts[:1])))/2;self.assertAlmostEqual(area/(math.pi*50**2),.25,delta=.0001)
 def test_markers_and_selection_are_quarter_smaller_and_routes_unchanged(self):
  for kind,asset,base in [('army','',(35.75,10.5)),('selection','stationary',(39.75,15)),('flag','',(18,9))]:
   o=Overlay('x',kind,'P',(0,0),text='0,6k',asset=asset)
   for actual,previous in zip(size(o,None),base):self.assertAlmostEqual(actual,previous*.8*.75)
  self.assertEqual(size(Overlay('r','route','P',(0,0),end=(1,1)),None),(6.6,6.6))
 def test_hit_bounds_follow_new_size_at_all_zooms(self):
  o=Overlay('x','army','P',(0,0),text='0,6k',army_ids=('a',));batch=_OverlayBatch.__new__(_OverlayBatch);batch.items={'x':o}
  for zoom in (1.5,3,12):
   c=Camera(zoom);w,h=size(o,None);self.assertEqual(batch.hit_armies((0,0),c),('a',));self.assertEqual(batch.hit_armies((w*zoom**.5/2+.1,0),c),())
 def test_new_core_only_tags_preserve_all_other_data(self):
  audit=json.loads((ROOT/'validation_current/russian_cores_v226.json').read_text(encoding='utf-8'));rows=lambda b:{r[0]:r for line in b.decode('utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[x.strip() for x in line.split('|')]]}
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v225.zip') as z:
   old=rows(z.read('World_Conquest_v225/maps/world_1400/wc_world_map.txt'));new=rows((ROOT/'maps/world_1400/wc_world_map.txt').read_bytes());self.assertEqual(old.keys(),new.keys())
   for p in old:
    for i,(a,b) in enumerate(zip(old[p],new[p])):
     if i!=9:self.assertEqual(a,b,(p,i))
    expected=json.loads(old[p][9])
    for entry in audit:
     if p==entry['province']:expected[entry['tag']]=dict(since_day=1,expires_day=None)
    self.assertEqual(json.loads(new[p][9]),expected)
   for m in ('world_1400','north_america','japan_1400'):self.assertEqual(z.read(f'World_Conquest_v225/maps/{m}/province_polygons.json'),(ROOT/f'maps/{m}/province_polygons.json').read_bytes())
  from core.country_data import load_country_definitions,capital_province_for_map
  _,cs=load_country_definitions(ROOT/'data/countries/wc_country_tags_1400.json')
  self.assertEqual(len(audit),6)
  for entry in audit:
   c=next(c for c in cs if c['tag']==entry['tag']);self.assertEqual(capital_province_for_map(c,'maps/world_1400/wc_world_map.txt'),'');self.assertTrue(c['historical_sources'])
if __name__=='__main__':unittest.main(verbosity=2)
