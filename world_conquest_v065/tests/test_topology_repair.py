"""Focused topology repair regressions; no historical-version snapshot assertions."""
import copy,json,sys,unittest
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v190 import connected_fragments
from tools.topology_repair_v199 import small_cells
from shapely.geometry import box
class RepairTests(unittest.TestCase):
 def fixture(self):
  rows={p:[p,'Europe',str(x),'5','TAG','', 'food','Plains','Grassland','{}','{"tag":"TAG","since_day":1}','{}','{}'] for p,x in [('a',5),('b',15),('c',21)]}
  d=SimpleNamespace(map_id='world_1400',rows=rows,countries={'countries':[]},catalogs={'historical_demographics_1400.json':{'maps':{'world_1400':{p:{'cultures':{'Test':100},'religions':{'Test':100}} for p in rows}}},'historical_markets.json':{'maps':{'world_1400':[]}}},geometry={'polygons':{p:[] for p in rows}})
  return d
 def test_minor_fragment_joins_adjacent_mainland_and_preserves_union(self):
  d=self.fixture();ss={'a':box(0,0,10,10).union(box(20,0,21,10)),'b':box(10,0,20,10),'c':box(30,0,40,10)}
  result,r=connected_fragments(d,ss,prefer_capitals=False)
  self.assertEqual(len(r['transfers']),1);self.assertTrue(result['a'].equals(box(0,0,10,10)));self.assertTrue(result['b'].equals(box(10,0,21,10)));self.assertTrue(result['a'].union(result['b']).equals(box(0,0,21,10)))
 def test_state_border_blocks_transfer_and_real_island_is_preserved(self):
  d=self.fixture();ss={'a':box(0,0,10,10).union(box(20,0,21,10)).union(box(50,0,51,1)),'b':box(10,0,20,10),'c':box(30,0,40,10)}
  result,r=connected_fragments(d,ss,domains={'a':'AK','b':'Outside','c':'Outside'},prefer_capitals=False)
  self.assertFalse(r['transfers']);self.assertTrue(result['a'].equals(ss['a']))
 def test_tiny_cell_merges_same_owner_but_not_capital_or_alaska(self):
  d=self.fixture();ss={'a':box(0,0,10,10),'b':box(10,0,10.4,10),'c':box(10.4,0,20,10)}
  merged,mapping=small_cells(d,ss,set());self.assertEqual(len(merged),1);self.assertNotIn('b',d.rows);self.assertIn(mapping['b'],('a','c'))
  d=self.fixture();d.countries['countries']=[{'capital_provinces':{'world_1400':'b'}}];ss={'a':box(0,0,10,10),'b':box(10,0,10.4,10),'c':box(10.4,0,20,10)}
  self.assertFalse(small_cells(d,copy.deepcopy(ss),set())[0]);d.countries={'countries':[]};self.assertFalse(small_cells(d,ss,{'b'})[0])
if __name__=='__main__':unittest.main()
