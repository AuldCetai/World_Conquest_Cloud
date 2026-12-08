"""Isolated ducat-value economy. No production-game imports or goods inventory."""
from collections import defaultdict
from copy import deepcopy
import json
import math
from pathlib import Path

SCENARIO = Path(__file__).with_name('scenario.json')
FORMAT = 'world-conquest-trade-prototype-1'


def number(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        raise ValueError(f'{name} must be a finite number >= {minimum}')
    return value


class Economy:
    def __init__(self, data):
        self.data = deepcopy(data)
        try:self.validate()
        except (KeyError, TypeError, AttributeError) as error:
            raise ValueError(f'Invalid prototype data: {error}') from error

    @classmethod
    def scenario(cls):
        return cls(json.loads(SCENARIO.read_text(encoding='utf-8')))

    def validate(self):
        d = self.data
        if d.get('format') != FORMAT: raise ValueError('This is not a trade prototype save/scenario')
        for key in ('rules', 'buildings', 'nations', 'regions', 'provinces'):
            if not isinstance(d.get(key), dict) or not d[key]: raise ValueError(f'{key} must be a nonempty object')
        if not isinstance(d.get('routes'), dict): raise ValueError('routes must be an object')
        if not isinstance(d.get('month'), int) or isinstance(d['month'], bool) or d['month'] < 0: raise ValueError('Invalid month')
        for key in ('household_upkeep_per_1000', 'demand_per_1000', 'base_export_capacity', 'craft_bonus_per_level', 'maximum_craft_bonus'):
            number(d['rules'][key], key)
        if d['rules']['maximum_craft_bonus'] > .8: raise ValueError('Craft bonus cap must be <= 0.8')
        for nation in d['nations'].values(): number(nation['treasury'], 'treasury', -1e15)
        for kind, spec in d['buildings'].items():
            if spec['workforce'] not in ('urban', 'rural'): raise ValueError('Unknown workforce')
            for key in ('workers', 'output', 'upkeep', 'cost', 'army_capacity', 'export_capacity', 'craft_levels'):
                number(spec[key], f'{kind}.{key}')
            if spec['workers'] <= 0: raise ValueError('Buildings must employ people')
            if not isinstance(spec['workers'], int): raise ValueError('Workers must be whole people')
        for region in d['regions'].values():
            if not isinstance(region['player_controlled'], bool): raise ValueError('Invalid region controller')
        for p in d['provinces'].values():
            if p['owner'] not in d['nations'] or p['region'] not in d['regions']: raise ValueError('Invalid owner/region')
            for kind in ('urban', 'rural'):
                value = p[kind]; number(value, kind)
                if not isinstance(value, int): raise ValueError('Population must be whole people')
            for kind, level in p['buildings'].items():
                if kind not in d['buildings'] or isinstance(level, bool) or not isinstance(level, int) or level < 0:
                    raise ValueError('Invalid building/level')
            labor = self.labor(p)
            if any(labor[k] > p[k] for k in ('urban', 'rural')): raise ValueError(f'{p["name"]}: insufficient workforce')
        for route in d['routes'].values():
            if route['source'] not in d['regions'] or route['target'] not in d['regions'] or route['source'] == route['target']:
                raise ValueError('Invalid trade route')
            for key in ('direction_bonus', 'transport_cost', 'risk', 'share'):
                number(route[key], key)
            if route['risk'] > 1 or route['share'] > 100 or route['transport_cost'] > 1: raise ValueError('Invalid route risk/cost/share')
        for region in d['regions']:
            shares = sum(r['share'] for r in d['routes'].values() if r['source'] == region)
            if shares > 100.0000001: raise ValueError('Route allocations exceed 100%')

    def labor(self, province):
        result = dict(urban=0, rural=0)
        for kind, level in province['buildings'].items():
            spec = self.data['buildings'][kind]
            result[spec['workforce']] += spec['workers'] * level
        return result

    def province_result(self, province):
        gross = operating = capacity = exports = crafts = 0.
        for kind, level in province['buildings'].items():
            spec = self.data['buildings'][kind]
            gross += level * spec['output']; operating += level * spec['upkeep']
            capacity += level * spec['army_capacity']; exports += level * spec['export_capacity']
            crafts += level * spec['craft_levels']
        households = (province['urban'] + province['rural']) / 1000 * self.data['rules']['household_upkeep_per_1000']
        return dict(gross=gross, operating=operating, households=households,
                    upkeep=operating + households, net=gross - operating - households,
                    army_capacity=capacity, exports=exports, crafts=crafts, labor=self.labor(province))

    def region_results(self):
        rules = self.data['rules']
        result = {key:dict(population=0, gross=0., upkeep=0., net=0., crafts=0.,
                          export_capacity=rules['base_export_capacity'], owners=defaultdict(float))
                  for key in self.data['regions']}
        for p in self.data['provinces'].values():
            row = self.province_result(p); region = result[p['region']]
            region['population'] += p['urban'] + p['rural']
            for key in ('gross', 'upkeep', 'net', 'crafts'): region[key] += row[key]
            region['export_capacity'] += row['exports']
            region['owners'][p['owner']] += row['net']
        for region in result.values():
            region['pool'] = sum(max(0, v) for v in region['owners'].values())
            region['demand'] = region['population'] / 1000 * rules['demand_per_1000']
            region['craft_bonus'] = min(rules['maximum_craft_bonus'], region['crafts'] * rules['craft_bonus_per_level'])
        return result

    def factor(self, route, regions):
        margin = (regions[route['source']]['craft_bonus'] - regions[route['target']]['craft_bonus']
                  + route['direction_bonus'] - route['transport_cost'])
        return max(0., 1 + margin) * (1 - route['risk'])

    def forecast(self):
        """One simultaneous allocation; no incoming value is re-exportable."""
        regions = self.region_results(); offers = {}; incoming = defaultdict(float)
        for source in regions:
            routes = [(key, r) for key, r in sorted(self.data['routes'].items()) if r['source'] == source]
            available = min(regions[source]['pool'], regions[source]['export_capacity'])
            if self.data['regions'][source]['player_controlled']:
                # Shares refer to local surplus, then share the source capacity.
                requested = {key:regions[source]['pool'] * r['share'] / 100 for key, r in routes}
            else:
                # Fill profitable routes in expected-return order. Reserve nominal
                # target demand, then resolve competing sources simultaneously.
                requested = dict.fromkeys((key for key, _ in routes), 0.)
                for key, r in sorted(routes, key=lambda pair:(-self.factor(pair[1], regions), pair[0])):
                    if self.factor(r, regions) <= 1: continue
                    amount = min(available, regions[r['target']]['demand'])
                    requested[key] = amount; available -= amount
            total = sum(requested.values()); cap = min(regions[source]['pool'], regions[source]['export_capacity'])
            scale = min(1., cap / total) if total else 1.
            for key, route in routes:
                amount = requested[key] * scale
                offers[key] = dict(requested=requested[key], offered=amount, factor=self.factor(route, regions))
                incoming[route['target']] += amount
        income = {key:0. for key in self.data['nations']}; rows = {}
        for p in self.data['provinces'].values(): income[p['owner']] += self.province_result(p)['net']
        for key, route in sorted(self.data['routes'].items()):
            row = offers[key]; target = route['target']; source = regions[route['source']]
            scale = min(1., regions[target]['demand'] / incoming[target]) if incoming[target] else 1.
            accepted = row['offered'] * scale; returned = accepted * row['factor']; profit = returned - accepted
            rows[key] = dict(**row, accepted=accepted, returned=returned, profit=profit,
                             unsold=row['offered'] - accepted, source=route['source'], target=target)
            for nation, base in source['owners'].items():
                if base > 0 and source['pool']: income[nation] += profit * base / source['pool']
        return dict(regions=regions, routes=rows, income=income)

    def advance(self):
        report = self.forecast()
        for nation, income in report['income'].items(): self.data['nations'][nation]['treasury'] += income
        self.data['month'] += 1
        return report

    def build(self, province_id, kind, delta=1):
        if isinstance(delta, bool) or not isinstance(delta, int) or delta not in (-1, 1): raise ValueError('Change one building level at a time')
        p = self.data['provinces'][province_id]; spec = self.data['buildings'][kind]
        level = p['buildings'].get(kind, 0)
        if level + delta < 0: raise ValueError('No level to remove')
        treasury = self.data['nations'][p['owner']]['treasury']
        if delta > 0:
            if self.labor(p)[spec['workforce']] + spec['workers'] > p[spec['workforce']]: raise ValueError('Not enough free workforce')
            if treasury < spec['cost']: raise ValueError('Not enough ducats to construct')
        p['buildings'][kind] = level + delta
        if delta > 0: self.data['nations'][p['owner']]['treasury'] -= spec['cost']
        # No demolition refund: prevents build/demolish cash loops.

    def set_population(self, province_id, urban, rural):
        for value in (urban, rural):
            number(value, 'population')
            if isinstance(value, bool) or not isinstance(value, int): raise ValueError('Use whole people')
        p = self.data['provinces'][province_id]; labor = self.labor(p)
        if urban < labor['urban'] or rural < labor['rural']: raise ValueError('Remove buildings before reducing their workforce')
        p.update(urban=urban, rural=rural)

    def set_share(self, route_id, share):
        number(share, 'share'); route = self.data['routes'][route_id]
        if share > 100: raise ValueError('Share must be <= 100%')
        total = share + sum(r['share'] for key, r in self.data['routes'].items() if key != route_id and r['source'] == route['source'])
        if total > 100.0000001: raise ValueError('Source allocations may total at most 100%')
        route['share'] = share

    def save(self, path):
        path = Path(path)
        if path.suffix.lower() != '.wctrade': raise ValueError('Use a separate .wctrade prototype save')
        path.write_text(json.dumps(self.data, indent=2) + '\n', encoding='utf-8')

    @classmethod
    def load(cls, path):
        if Path(path).suffix.lower() != '.wctrade': raise ValueError('Only .wctrade prototype saves are supported')
        return cls(json.loads(Path(path).read_text(encoding='utf-8')))
