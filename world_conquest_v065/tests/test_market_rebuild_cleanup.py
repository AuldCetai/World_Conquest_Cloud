"""Conserved market replacement and removal of the retired daily dispatcher."""
import ast
import copy
import unittest
from pathlib import Path
from core.regional_markets import MarketSystem
from core.goods_market import PRICES
from core import turns


class MarketRebuildCleanupTests(unittest.TestCase):
    def fixture(self):
        system = MarketSystem()
        territories = {p: (0, 0, 'Land') for p in 'ABC'}
        neighbors = {'A': ['B'], 'B': ['A'], 'C': []}
        owners = dict.fromkeys(territories, 0)
        accounts = {'0': dict.fromkeys(PRICES, 0)}
        accounts['0']['food'] = 90
        args = [territories, neighbors, owners, dict(owners), {}, {0: 'A'}, accounts]
        system.rebuild(*args)
        return system, args

    def test_rebuild_replaces_records_without_mutating_previous_ledgers(self):
        system, args = self.fixture()
        old = system.markets
        key = system.assignment['A']
        old[key]['used'] = 0
        old[key]['month'] = 123
        before = copy.deepcopy(old)
        args[1]['A'] = []; args[1]['B'] = []
        system.rebuild(*args)
        self.assertEqual(old, before)
        self.assertIsNot(system.markets, old)
        self.assertTrue(all(m is not n for m in system.markets.values() for n in old.values()))
        self.assertEqual(len(system.markets), 3)
        self.assertEqual(sorted(m['stock']['food'] for m in system.markets.values()), [30, 30, 30])
        self.assertEqual(system.markets[system.assignment['B']]['month'], 123)
        self.assertTrue(all(m['stock'][g] == 0 for m in system.markets.values() for g in PRICES if g != 'food'))
        args[1]['A'] = ['B', 'C']; args[1]['B'] = ['A']; args[1]['C'] = ['A']
        system.rebuild(*args)
        self.assertEqual(len(system.markets), 1)
        self.assertEqual(next(iter(system.markets.values()))['stock']['food'], 90)

    def test_captured_stock_returns_to_original_owner_without_ledger_aliases(self):
        system, args = self.fixture()
        old = system.markets; before = copy.deepcopy(old)
        args[2]['A'] = args[3]['A'] = 1
        args[6]['1'] = dict.fromkeys(PRICES, 0)
        system.rebuild(*args)
        self.assertEqual(old, before)
        self.assertEqual(sum(m['stock']['food'] for m in system.owned(0)), 90)
        self.assertEqual(system.markets[system.assignment['A']]['stock']['food'], 0)
        self.assertEqual(args[6]['0']['food'], 90)

    def test_runtime_exposes_only_current_day_dispatcher_and_startup(self):
        self.assertFalse(hasattr(turns, 'run_end_turn'))
        self.assertFalse(hasattr(turns, 'iter_end_turn'))
        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root / 'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertNotIn('ai_turn', names)
        self.assertIn('ai_plan_day', names)
        self.assertIn('ai_daily_maintenance', names)
        self.assertIn('request_end_turn', names)
        self.assertTrue(callable(turns.run_start_turn))


if __name__ == '__main__':
    unittest.main()
