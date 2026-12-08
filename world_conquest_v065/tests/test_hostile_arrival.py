import unittest
from core.movement import resolve_arrivals, dispatch_stack
from test_army_identity import identified_state,send,reconcile
from test_movement import DAYS,totals

class HostileArrivalTests(unittest.TestCase):
    def test_blocked_stack_resumes_when_destination_recaptured(self):
        current=identified_state(); expected=totals(current); send(current)
        army_id=current.orders[0]['army_id']; current.owners.update(A=2,B=2)
        for turn in (115,116,200):
            self.assertFalse(resolve_arrivals(current,turn=turn,unit_days=DAYS,default_owner=1))
            self.assertEqual(totals(current),expected)
        current.owners['B']=1
        events=resolve_arrivals(current,turn=201,unit_days=DAYS,default_owner=1)
        self.assertEqual(events[0].army_id,army_id)
        self.assertEqual(current.armies['B'],5)
        self.assertFalse(current.orders)

    def test_occupied_friendly_owned_destination_requires_return(self):
        current=identified_state(); current.controllers={'A':1,'B':1,'C':1}; send(current)
        current.controllers['B']=2
        self.assertFalse(resolve_arrivals(current,turn=115,unit_days=DAYS,default_owner=1))
        self.assertEqual(current.orders[0]['target'],'A')
        self.assertEqual(current.orders[0]['arrival_turn'],130)
        self.assertEqual(current.armies['B'],2)

    def test_dispatch_to_occupied_owned_province_is_rejected(self):
        current=identified_state(); current.controllers={'A':1,'B':2}
        self.assertFalse(send(current)[0])
        self.assertEqual(current.armies['A'],7)

    def test_retreat_can_be_blocked_again_without_duplicating_or_renumbering(self):
        current=identified_state(); send(current); army_id=current.orders[0]['army_id']
        current.owners['B']=2
        resolve_arrivals(current,turn=115,unit_days=DAYS,default_owner=1)
        current.owners['A']=2
        resolve_arrivals(current,turn=130,unit_days=DAYS,default_owner=1)
        self.assertEqual(current.orders[0]['status'],'blocked')
        self.assertEqual(current.orders[0]['army_id'],army_id)
        self.assertEqual(current.armies['A'],4); self.assertEqual(current.armies['B'],2)
        self.assertEqual(sum(current.orders[0]['composition'].values()),3)
