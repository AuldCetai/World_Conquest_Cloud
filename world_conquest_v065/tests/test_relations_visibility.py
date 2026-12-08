"""Relations colours remain independent of each country's political palette."""
import ast,unittest
from pathlib import Path
SOURCE=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
class RelationsVisibilityTests(unittest.TestCase):
 def fixture(self):
  tree=ast.parse(SOURCE);nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='territory_map_color' or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='RELATION_MAP_COLORS' for t in n.targets)]
  env=dict(territory_economy={},PLAYER_NAMES=['Neutral','Player','Ally','Enemy','Other'],PLAYER=1,COLORS=['#111111']*5,territory_owner=dict(U=0,P=1,A=2,E=3,N=4),relation_between=lambda a,b:{2:'alliance',3:'war',4:'neutral'}[b])
  exec(compile(ast.Module(body=nodes,type_ignores=[]),'<relations colours>','exec'),env);return env
 def test_all_diplomatic_categories_have_distinct_explicit_colours(self):
  e=self.fixture();colors=[e['territory_map_color'](p,'Relations') for p in 'UPAEN'];self.assertEqual(len(set(colors)),5)
  self.assertEqual(colors,[e['RELATION_MAP_COLORS'][k] for k in ('unclaimed','self','alliance','war','neutral')])
 def test_political_colours_are_preserved(self):
  e=self.fixture();self.assertEqual(e['territory_map_color']('P','Political'),'#111111')
 def test_relation_changes_recolour_without_owner_changes(self):
  e=self.fixture();old=e['territory_map_color']('N','Relations');e['relation_between']=lambda a,b:'war';self.assertNotEqual(e['territory_map_color']('N','Relations'),old)
 def test_fill_path_excludes_seas_and_legend_uses_shared_palette(self):
  self.assertIn('_polygon_map_modes = {"Relations",',SOURCE)
  self.assertIn("TERRITORIES[_province][2] in ('Sea Zone', 'Ocean'):",SOURCE)
  self.assertIn('"Relations": [(RELATION_MAP_COLORS[key],label)',SOURCE)
