"""Integer-safe offline coastal seed regression."""
import unittest
class CoastalSeeds(unittest.TestCase):
 def test_tiny_island_does_not_become_an_unaddressable_cell(self):
  from tools.southern_prototype_v185 import organic_cells,U,Point
  from tools.us_states_v186 import anchor
  from shapely.geometry import box
  mask=box(0,0,20,15).union(box(30.1,.1,30.9,.9))
  seeds,cells,_=organic_cells(mask,4,minimum_area=.5,allow_straight_fallback=True,integer_seeds=True)
  self.assertEqual(len(cells),4);self.assertLess(U(cells).symmetric_difference(mask).area,1e-8)
  for seed,cell in zip(seeds,cells):
   self.assertEqual((seed.x,seed.y),(round(seed.x),round(seed.y)));self.assertTrue(cell.contains(anchor(cell)))
  with self.assertRaises(ValueError):organic_cells(box(.1,.1,.9,.9),2,minimum_area=.1,integer_seeds=True)
if __name__=='__main__':unittest.main()
