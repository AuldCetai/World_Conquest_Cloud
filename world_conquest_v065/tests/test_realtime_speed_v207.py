"""Independent ledger equivalence and bounded time-based execution regressions."""
import copy
import random
import unittest
from core.regional_markets import MarketSystem, allocation
from core.goods_market import PRICES
from core.turn_stepper import TurnStepper
from core.manpower import manpower_limits
from core.army_presence import physical_armies
from types import SimpleNamespace
from unittest.mock import patch


def reference_sync(system, accounts):
    # v206 algorithm as an independent oracle, including deterministic depletion.
    for owner, stock in accounts.items():
        markets = [m for m in system.markets.values() if m['owner'] == int(owner)]
        if not markets:
            continue
        for good in PRICES:
            delta = stock.get(good, 0) - sum(m['stock'].get(good, 0) for m in markets)
            if delta > 0:
                weights = {m['id']: max(1, len(m['provinces'])) for m in markets}
                for key, amount in allocation(delta, weights).items():
                    system.markets[key]['stock'][good] += amount
            elif delta < 0:
                due = -delta
                for market in sorted(markets, key=lambda m: (-m['stock'][good], m['id'])):
                    amount = min(due, market['stock'][good])
                    market['stock'][good] -= amount
                    due -= amount
    system.trim_listings()


class RealtimeSpeedTests(unittest.TestCase):
    def test_peaceful_ai_still_merges_recruits_before_returning_without_orders(self):
        from core.army_identity import ArmyRegistry
        from core.movement import MovementState
        from core.army_strategy import plan_campaign
        from core.campaign_combat import CampaignCombat
        registry = ArmyRegistry()
        first = registry.create_army(0, {'infantry': 1}, 'A')
        second = registry.create_army(0, {'cavalry': 1}, 'A')
        engine = CampaignCombat()
        state = MovementState({'A': (0, 0, 'Land')}, {'A': []}, {'A': 0}, {}, {}, [],
                              registry=registry, at_war=lambda a, b: False, campaign=engine)
        registry.project(state.territories, state.armies, state.composition, state.hosts)
        self.assertEqual(plan_campaign(state, engine, 0, 1, {}), [])
        self.assertEqual(registry.records[first].composition['infantry'], 1)
        self.assertEqual(registry.records[first].composition['cavalry'], 1)
        self.assertEqual(registry.resolve_id(second), first)
        self.assertEqual(sum(r['men'] for r in registry.records[first].regiments), 400)
        self.assertFalse(state.orders)

    def test_filtered_presence_matches_full_origin_arrival_siege_and_dead_units(self):
        records = {str(i): SimpleNamespace(status=status, province=province, regiments=[dict(men=men)])
                   for i, (status, province, men) in enumerate([
                       ('stationed', 'A', 200), ('moving', 'A', 200), ('moving', 'A', 200),
                       ('visiting', 'B', 200), ('stationed', 'B', 0), ('merged', 'A', 200)])}
        registry = SimpleNamespace(records=records)
        orders = [dict(army_id='1', source='A', target='B', status='moving'),
                  dict(army_id='2', source='A', target='B', status='sieging')]
        all_present = physical_armies(registry, orders)
        self.assertEqual(all_present, {'A': ['0', '1'], 'B': ['2', '3']})
        for province in ('A', 'B', 'missing'):
            self.assertEqual(physical_armies(registry, orders, province=province),
                             {province: all_present[province]} if province in all_present else {})
        orders[0]['status'] = 'engaged'
        self.assertEqual(physical_armies(registry, orders, province='A'), {'A': ['0']})

    def test_estate_reuse_is_local_and_observes_next_day_loyalty_changes(self):
        from core.nation_systems import NationSystems
        from core.location_titles import LocationTitles
        from core import culture_policy
        system = NationSystems(2)
        owners = {'A': 0, 'B': 0, 'C': 1}
        economy = {p: dict(resource='food', unrest=0) for p in owners}
        titles = LocationTitles({p: dict(cores={}, claims={}, controller=dict(tag='Neutral', since_day=1))
                                 for p in owners}, {}, {})
        def day(target, records, number):
            target.advance(number, owners, owners, records, titles, lambda owner: f'T{owner}', {}, {}, {}, {})
        with patch.object(culture_policy, 'disloyalty', wraps=culture_policy.disloyalty) as spy:
            day(system, economy, 1)
            self.assertEqual(spy.call_count, 2)
            control = copy.deepcopy(system); unchanged = copy.deepcopy(economy)
            system.estates['0']['nobility']['loyalty'] = 0
            day(system, economy, 2)
            self.assertEqual(spy.call_count, 4)
        day(control, unchanged, 2)
        self.assertGreater(economy['A']['unrest'], unchanged['A']['unrest'])
        self.assertEqual(economy['C'], unchanged['C'])

    def test_owned_manpower_scope_matches_full_scan_after_capture_and_occupation(self):
        owners = {'A': 0, 'B': 0, 'C': 1, 'Sea': 0}
        controllers = dict(owners)
        economy = {p: dict(resource='food', development={'Infrastructure': i})
                   for i, p in enumerate(owners)}
        economy['Sea']['resource'] = 'none'
        for changed_owner, controller in [(0, 0), (1, 1), (1, 0), (0, 1)]:
            owners['B'] = changed_owner; controllers['B'] = controller
            for owner in range(3):
                provinces = [p for p, ruler in owners.items() if ruler == owner]
                self.assertEqual(manpower_limits(owner, owners, controllers, economy, provinces=provinces),
                                 manpower_limits(owner, owners, controllers, economy))

    def fixture(self, seed):
        rng = random.Random(seed)
        system = MarketSystem()
        accounts = {}
        for owner in range(12):
            accounts[str(owner)] = {g: rng.randrange(80) for g in PRICES}
            for index in range(rng.randrange(4)):
                key = f'{owner}:{index}'
                system.markets[key] = dict(id=key, owner=owner, centre=key if index else None,
                    provinces=list(range(index + 1)), stock={g: rng.randrange(40) for g in PRICES})
                good = next(iter(PRICES))
                system.listings[key] = dict(id=key, market=key, owner=owner, good=good, quantity=30, price=1, turn=1)
        return system, accounts

    def test_sync_matches_reference_with_surpluses_deficits_reserves_and_listings(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                system, accounts = self.fixture(seed)
                expected = copy.deepcopy(system)
                reference_sync(expected, accounts)
                system.sync(accounts)
                self.assertEqual(system.to_payload(), expected.to_payload())
                self.assertEqual(system.assignment, expected.assignment)

    def test_matching_stock_still_trims_offers_and_observes_direct_edits(self):
        system, accounts = self.fixture(8)
        system.project(accounts)
        for iteration in range(4):
            expected = copy.deepcopy(system)
            reference_sync(expected, accounts)
            system.sync(accounts)
            self.assertEqual(system.to_payload(), expected.to_payload())
            market = next(iter(system.markets.values()))
            market['stock'][next(iter(PRICES))] += 15
            accounts[str(market['owner'])][list(PRICES)[1]] += 7
            if iteration == 1:
                market['owner'] = 11  # Repartition, without a revision/cache hint.

    def test_cheap_callbacks_share_time_budget_without_four_step_throttle(self):
        now = [0.]; queue = []; finished = []
        def steps():
            for i in range(100):
                now[0] += .0001
                yield i
        runner = TurnStepper(steps(), lambda delay, cb: queue.append(cb),
                             lambda: finished.append(True), self.fail, clock=lambda: now[0])
        runner.start()
        self.assertGreater(runner.last_stage, 4)
        self.assertLess(runner.last_stage, 99)
        self.assertLessEqual(runner.max_slice_ms, 8.11)
        while queue:
            queue.pop(0)()
        self.assertEqual(finished, [True])

    def test_count_guard_stops_zero_cost_or_infinite_generator(self):
        queue = []; counter = [0]
        def steps():
            while True:
                counter[0] += 1
                yield counter[0]
        runner = TurnStepper(steps(), lambda delay, cb: queue.append(cb),
                             self.fail, self.fail, clock=lambda: 0.)
        runner.start()
        self.assertEqual(counter[0], 1024)
        self.assertEqual(len(queue), 1)
        runner.close(); queue.pop()()
        self.assertEqual(counter[0], 1024)


if __name__ == '__main__':
    unittest.main()
