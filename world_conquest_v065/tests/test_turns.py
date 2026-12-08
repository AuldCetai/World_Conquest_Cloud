"""Behavioral cadence tests for the current extracted turn services."""
import unittest
from core.turns import run_start_turn


class TurnCadenceTests(unittest.TestCase):
    def test_player_economy_runs_only_on_month_start(self):
        for monthly in (True,False):
            calls=[]
            ops={name:(lambda *args,name=name: calls.append(name)) for name in (
                'reset_turn_state','process_pending_movement_orders','log','process_global_event',
                'process_player_event','process_society_and_development','collect_player_income',
                'process_recruitment_queue','apply_supply_attrition','update_ui')}
            ops.update(game_over=lambda:False,turn_number=lambda:2,current_year=lambda:1401,
                player=lambda:1,is_month_start=lambda:monthly,refresh_manpower=lambda player:(calls.append('manpower') or 0),
                player_manpower=lambda player:10)
            run_start_turn(ops)
            self.assertEqual('collect_player_income' in calls,monthly)
            self.assertEqual('process_society_and_development' in calls,monthly)
            self.assertIn('process_pending_movement_orders',calls)
            self.assertEqual(calls.count('manpower'),1)
            self.assertEqual(calls[-1],'update_ui')

