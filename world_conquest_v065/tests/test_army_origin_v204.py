"""In-transit flags stay at the physically occupied origin until arrival."""
import unittest
from renderer_next.adapter import game_snapshot
from test_renderer_visibility import game_fixture
class ArmyOriginTests(unittest.TestCase):
 def fixture(self):
  geometry,g,own,hostile=game_fixture();own.status='moving';own.source='A';own.target='B';own.province=None
  order=dict(army_id=own.army_id,owner=0,source='A',target='B',status='travelling',departure_turn=1,arrival_turn=11,travel_days=10)
  g['pending_movement_orders']=[order];g['_visible_movement_orders']=lambda:g['pending_movement_orders']
  return g,own,order
 def test_all_travel_days_and_due_but_uncommitted_remain_at_origin(self):
  g,own,order=self.fixture();previous=None
  for day in (1,2,6,10,11):
   g['turn_number']=day;scene=game_snapshot(g,'r1',day)
   roles=tuple(o for o in scene.overlays if o.id in ('army:'+own.army_id,'flag:'+own.army_id,'selected:'+own.army_id))
   self.assertEqual(len(roles),3)
   for o in roles:self.assertEqual(o.point,g['TERRITORIES']['A'][:2]);self.assertEqual(o.province,'A');self.assertEqual(o.end,(0.,0.))
   if previous is not None:self.assertEqual(roles,previous)
   previous=roles
   self.assertTrue(any(o.kind=='route' and o.end==g['TERRITORIES']['B'][:2] for o in scene.overlays))
 def test_arrival_and_combat_use_destination_only_after_resolution(self):
  g,own,order=self.fixture();g['turn_number']=11;g['INTELLIGENCE'].visible.add('B')
  order['status']='engaged';scene=game_snapshot(g,'r1',11)
  marker=next(o for o in scene.overlays if o.id=='flag:'+own.army_id);self.assertEqual(marker.point,g['TERRITORIES']['B'][:2]);self.assertEqual(marker.province,'B')
  g['pending_movement_orders'].clear();own.status='stationed';own.province='B'
  scene=game_snapshot(g,'r1',12);marker=next(o for o in scene.overlays if o.id=='army:'+own.army_id)
  self.assertEqual(marker.point,g['TERRITORIES']['B'][:2]);self.assertFalse(any(o.kind=='flag' for o in scene.overlays))
if __name__=='__main__':unittest.main()
