"""Focused deterministic clock/day/command tests; no GUI or sleeping."""
import unittest
from core.realtime import SimulationClock,CommandQueue,iter_simulation_day
class RealtimeTests(unittest.TestCase):
 def setUp(self):self.t=0.;self.clock=SimulationClock(lambda:self.t)
 def test_pause_resume_speed_change_preserves_fraction(self):
  c=self.clock;c.set_speed(10.);self.t=4.;self.assertAlmostEqual(c.fraction,.4)
  c.set_speed(None);self.t=100.;self.assertAlmostEqual(c.fraction,.4)
  c.set_speed(2.);self.t=101.;self.assertAlmostEqual(c.fraction,.9)
 def test_busy_day_no_overlap_no_catchup_and_pause_commits_once(self):
  c=self.clock;c.set_speed(1.);self.t=10.;self.assertTrue(c.begin());self.assertFalse(c.begin())
  c.set_speed(None);c.complete();self.assertFalse(c.begin());self.assertEqual(c.fraction,0.)
  c.set_speed(1.);self.t=11.;self.assertTrue(c.begin());self.t=100.;c.complete();self.assertEqual(c.fraction,0.)
 def test_manual_and_uncapped_reset(self):
  c=self.clock;self.assertTrue(c.begin(manual=True));c.complete();c.set_speed(0.);self.assertTrue(c.begin());c.complete();c.reset(.25);self.assertEqual(c.fraction,.25);self.assertFalse(c.begin())
 def test_queue_fifo_snapshot_and_limit(self):
  q=CommandQueue(2);arg={'ids':['A']};self.assertTrue(q.submit('move',(arg,)));arg['ids'].append('B');q.submit('stop');self.assertFalse(q.submit('extra'))
  out=[];q.drain(out.append);self.assertEqual([c.name for c in out],['move','stop']);self.assertEqual(out[0].args[0]['ids'],['A']);self.assertFalse(q.pending)
 def test_new_session_discards_remaining_old_session_orders(self):
  q=CommandQueue();q.submit('new_game');q.submit('old_move');done=[]
  def execute(c):done.append(c.name);q.clear()
  q.drain(execute);self.assertEqual(done,['new_game'])
 def test_day_maintenance_all_nations_before_planning_then_shared_resolution(self):
  calls=[];day=[1]
  def record(stage):return lambda *a:calls.append((stage,day[0],a))
  ops=dict(game_over=lambda:False,day=lambda:day[0],last_day=lambda:10,finish_campaign=record('end'),advance_date=lambda:day.__setitem__(0,day[0]+1),nations=lambda:[0,1,2],alive=lambda p:p!=2,player=lambda:0,maintenance=record('maintenance'),plan=record('plan'),movement_and_combat=record('movement'),events=record('events'),check_victory=record('victory'),present=record('present'))
  list(iter_simulation_day(ops));self.assertEqual([c[0] for c in calls],['maintenance','maintenance','plan','movement','events','victory','present']);self.assertEqual({c[1] for c in calls},{2})
  calls.clear();day[0]=10;list(iter_simulation_day(ops));self.assertEqual(calls,[('end',10,())])
if __name__=='__main__':unittest.main()
