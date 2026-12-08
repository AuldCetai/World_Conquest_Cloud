"""Focused culture rendering and new revival-core regressions."""
import ast,json,sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
from core.culture_visuals import COLORS,OUTSIDE,acceptance_color
from core.nation_systems import NationSystems
from core.culture_policy import identity
from core.pie_chart import draw_pie
from tests.test_neutral_and_interface import PieTests
class Checks(unittest.TestCase):
 def test_all_acceptance_levels_and_primary_override(self):
  s=NationSystems(2);identity(s,0,'A');self.assertEqual(acceptance_color(s,0,0,{'A':100}),COLORS['Primary'])
  for level in COLORS:
   if level=='Primary':continue
   s.culture_acceptance['0']['B']=level;self.assertEqual(acceptance_color(s,0,0,{'B':80,'A':20}),COLORS[level])
  self.assertEqual(len(set(COLORS.values())),6)
 def test_foreign_occupation_and_uninhabited(self):
  s=NationSystems(2);identity(s,0,'A')
  for owner in (1,None):self.assertEqual(acceptance_color(s,0,owner,{'A':100}),OUTSIDE)
  self.assertEqual(acceptance_color(s,0,0,{'Uninhabited':100}),OUTSIDE)
 def test_nearly_full_pie_has_nonempty_base(self):
  for minority in (1e-4,1e-20):
   c=PieTests.Canvas();draw_pie(c,{'Majority':100,'Minority':minority},(0,0,140,140),'#000','#fff');self.assertEqual(c.calls[0][0],'oval')
 def test_cores_added_without_other_map_changes(self):
  audit=json.loads((ROOT/'validation_current/culture_cores_v225.json').read_text());rows=lambda b:{r[0]:r for line in b.decode('utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[x.strip() for x in line.split('|')]]}
  with zipfile.ZipFile(ROOT.parent/'World_Conquest_v224.zip') as z:
   old=rows(z.read('World_Conquest_v224/maps/world_1400/wc_world_map.txt'));new=rows((ROOT/'maps/world_1400/wc_world_map.txt').read_bytes());self.assertEqual(old.keys(),new.keys())
   for p in old:
    for i,(a,b) in enumerate(zip(old[p],new[p])):
     if i!=9:self.assertEqual(a,b,(p,i))
    expected=json.loads(old[p][9])
    for tag,ids in audit.items():
     if p in ids:expected[tag]=dict(since_day=1,expires_day=None)
    current=json.loads(new[p][9]);self.assertEqual({tag:current.get(tag) for tag in expected},expected)
   for m in ('world_1400','north_america','japan_1400'):
    self.assertEqual(z.read(f'World_Conquest_v224/maps/{m}/province_polygons.json'),(ROOT/f'maps/{m}/province_polygons.json').read_bytes())
  from core.country_data import load_country_definitions,capital_province_for_map
  _,countries=load_country_definitions(ROOT/'data/countries/wc_country_tags_1400.json')
  for tag,n in [('FINL',29),('BULG',19)]:
   self.assertEqual(len(audit[tag]),n);c=next(c for c in countries if c['tag']==tag);self.assertEqual(capital_province_for_map(c,'maps/world_1400/wc_world_map.txt'),'')
if __name__=='__main__':unittest.main(verbosity=2)
