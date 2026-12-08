"""Focused offline rebuild guards; no old-release acceptance suite."""
import importlib,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v231 import apportion
from tools.regional_mesh_bake import component_source_ids,conserved_groups

class RebuildGuards(unittest.TestCase):
 def test_identical_support_can_explain_boundary_raster_rounding(self):
  from shapely.geometry import box,Point
  from tests.raster_rounding import support_check
  land=box(0,0,10,10)
  self.assertTrue(support_check(land,land,Point(.00001,5),.001)['independently_verified_rounding'])
  self.assertFalse(support_check(land,land,Point(5,5),.001)['independently_verified_rounding'])
 def test_changed_coast_or_interior_hole_is_not_raster_rounding(self):
  from shapely.geometry import box,Point
  from tests.raster_rounding import support_check
  land=box(0,0,10,10)
  self.assertFalse(support_check(land,box(.0001,0,10,10),Point(.00005,5),.001)['independently_verified_rounding'])
  self.assertFalse(support_check(land,land.difference(box(4.99,4.99,5.01,5.01)),Point(5,5),.001)['independently_verified_rounding'])
 def test_retired_transfer_endpoint_uses_live_donor_targets(self):
  rows={p:[p,'Land','0','0','Neutral','','none','Plains','Grassland','{}','{"tag":"Neutral"}','{}','{}'] for p in ('A','B','C')}
  report=dict(changed_ids=list(rows),front_neighbours=[],allocation_states={p:p for p in rows},national_fronts=dict(geographic_fits=[],cartographic_fits=[]),geographic_province_fits=[],islets_preserved_whole=[dict(from_province='A',province='retired')],overlap_areas={'A':{'retired':20},'B':{'retired':30},'C':{'C':50}})
  self.assertEqual({frozenset(g) for g in conserved_groups(report,rows).values()},{frozenset({'A','B'}),frozenset({'C'})})
 def test_aliases_and_name_provenance_only_reference_live_provinces(self):
  aliases=json.loads((ROOT/'data/content/province_id_aliases.json').read_text(encoding='utf-8'))
  provenance=json.loads((ROOT/'data/scenarios/geographic_names_sources.json').read_text(encoding='utf-8'))
  for map_id in ('world_1400','north_america'):
   active={line.split('|')[0].strip() for line in (ROOT/f'maps/{map_id}/wc_world_map.txt').read_text(encoding='utf-8').splitlines() if '|' in line}
   self.assertLessEqual(set(aliases['maps'][map_id].values()),active,map_id)
   self.assertLessEqual(set(provenance['maps'][map_id]['provinces']),active,map_id)
 def test_reduced_cache_component_keeps_retired_donor(self):
  # A merger combines two old footprints; keeping only the surviving ID would
  # leave half its raster support outside the cache rebake.
  self.assertEqual(component_source_ids({'A'},{'A','B','C'},{'A':{'A':40,'B':60}}),{'A','B'})
  self.assertEqual(component_source_ids({'new'},{'A','B'},{'new':{'A':10}}),{'A'})
 def test_count_allocation_preserves_minima_and_exact_total(self):
  for target in (3,10,197):
   counts=apportion({'coast':100,'interior':500,'mountain':200},target)
   self.assertEqual(sum(counts.values()),target);self.assertGreaterEqual(min(counts.values()),1)
  with self.assertRaises(ValueError):apportion({'a':1,'b':1},1)
 def test_rebuilt_barrier_cannot_gain_land_links(self):
  from tempfile import TemporaryDirectory
  from types import SimpleNamespace
  from shapely.geometry import box
  import tools.regional_rebuild_v219 as support
  with TemporaryDirectory() as folder:
   root=Path(folder);(root/'data/content').mkdir(parents=True)
   (root/'data/content/wc_connection_types.json').write_text('{}',encoding='utf-8')
   rows={'A':['A','Land','0','0','Neutral','','none','Mountains','None','{}','{}','{}','{"impassable":true}'],
         'B':['B','Land','1','0','Neutral','','food','Plains','Grassland','{}','{}','{}','{}']}
   shapes={'A':box(0,0,1,1),'B':box(1,0,2,1)}
   previous_root,previous_stage=support.ROOT,support.STAGE
   try:
    support.ROOT=root;support.STAGE=root
    old_rows={p:r[:] for p,r in rows.items()};old_rows['A'][5]='B';old_rows['A'][12]='{}';old_rows['B'][5]='A'
    support.update_links(SimpleNamespace(rows=rows),old_rows,{'A'},shapes,{'mapped_edges':{}},{'polygons':{p:[list(g.exterior.coords)] for p,g in shapes.items()}})
   finally:support.ROOT=previous_root;support.STAGE=previous_stage
   self.assertEqual(rows['A'][5],'');self.assertEqual(rows['B'][5],'')
 def test_import_helpers_does_not_consume_callers_map_argument(self):
  import tools.regional_rebuild_v219 as support
  previous=sys.argv
  try:
   sys.argv=['caller','--map','north_america'];importlib.reload(support)
   self.assertTrue(callable(support.update_catalogs))
  finally:sys.argv=previous;importlib.reload(support)

if __name__=='__main__':unittest.main()
