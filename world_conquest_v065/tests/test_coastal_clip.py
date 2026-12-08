"""Shared offline rectangular clipping regression."""
import unittest
from tests import regional_rebuild_checks as checks
class CoastalClip(unittest.TestCase):
 def test_failed_fast_clip_preserves_holes_and_disconnected_coast(self):
  from unittest.mock import patch
  from shapely.geometry import box
  from shapely.errors import GEOSException
  from tools.southern_prototype_v185 import bounded_land_clip
  coast=box(0,0,20,20).difference(box(4,4,8,8)).union(box(25,0,30,5))
  bounds=(2,2,28,18);expected=coast.intersection(box(*bounds))
  with patch('shapely.ops.clip_by_rect',side_effect=GEOSException('Invalid number of points in LinearRing')):
   recovered=bounded_land_clip(coast,bounds)
  for result in (recovered,bounded_land_clip(coast,bounds)):
   self.assertTrue(result.is_valid);self.assertLess(result.symmetric_difference(expected).area,1e-9)
   self.assertFalse(result.covers(checks.Point(6,6)));self.assertTrue(result.covers(checks.Point(26,3)))

if __name__=='__main__':unittest.main()
