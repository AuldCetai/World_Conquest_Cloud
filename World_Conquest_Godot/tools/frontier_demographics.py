"""Apply moddable 1400 affiliation estimates to the four new frontier charts.

No population, geography, ownership or earlier-chart records are changed.
Affiliation shares are design estimates; sources/limits accompany the rules.
"""
import argparse
import copy
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / 'data/scenarios/japan_1400/campaign_frontier.json'
RULES = ROOT / 'data/regions/frontier/demographics_1400.json'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def dominant(shares):
    return max(shares, key=lambda key: (shares[key], key))


def percentages(weights):
    total = sum(weights.values())
    scaled = {k: 10000 * v / total for k, v in weights.items() if v > 0}
    units = {k: int(v) for k, v in scaled.items()}
    for k in sorted(units, key=lambda k: (-(scaled[k] - units[k]), k))[:10000-sum(units.values())]:
        units[k] += 1
    return {k: units[k] / 100 for k in sorted(units) if units[k]}


def distance(a, b):
    # Original Japanese equirectangular projection; continuous past the dateline.
    lat = math.radians((a['latitude'] + b['latitude']) / 2)
    dx = (a['x'] - b['x']) * 17.8 / 3000 * math.cos(lat)
    return 111.2 * math.hypot(dx, a['latitude'] - b['latitude'])


def apply(world, rules):
    ps = world['provinces']
    local = {k: p for k, p in ps.items() if p.get('region_pack') == 'frontier'}
    base = {k: (dominant(p['demographics']['cultures']), dominant(p['demographics']['religions']))
            for k, p in local.items()}
    mixes = {}
    for k, p in local.items():
        culture = base[k][0]
        neighbors = Counter()
        for n in p.get('neighbors', []):
            if n not in local or local[n]['frontier_chart'] != p['frontier_chart']:
                continue
            if n in p.get('ferry_neighbors', {}) or k in local[n].get('ferry_neighbors', {}):
                continue
            km = distance(p, local[n])
            if km <= rules['border_radius_km'] and base[n][0] != culture:
                neighbors[base[n][0]] += 1 / (20 + km)
        share = rules['border_minority_percent'] if neighbors else 0
        nearby = dict(neighbors.most_common(rules['maximum_neighbor_cultures']))
        weights = {culture: 100-share}
        for name, weight in nearby.items():
            weights[name] = share * weight / sum(nearby.values())
        mixes[k] = percentages(weights)
    def faiths(culture, fallback, p, k):
        profile = rules['culture_religions'].get(culture, {fallback: 100})
        if culture in ['Sama', 'Tausug']:
            lon = 128.5 + p['x'] * 17.8 / 3000
            profile = (rules['sulu_island_religions'] if p['latitude'] < 6.6 and lon < 122
                       else rules['mindanao_sama_religions'])
        if k in rules['province_religion_overrides']:
            profile = rules['province_religion_overrides'][k]
        return profile
    changed = Counter()
    for k, p in local.items():
        old = copy.deepcopy(p['demographics'])
        religion = Counter()
        for culture, share in mixes[k].items():
            # A neighboring culture's own anchor supplies its local ritual name.
            fallback = base[k][1]
            if culture != base[k][0]:
                candidates = [n for n in p['neighbors'] if n in base and base[n][0] == culture]
                fallback = base[min(candidates, key=lambda n: (distance(p, local[n]), n))][1]
            for name, amount in faiths(culture, fallback, p, k).items():
                religion[name] += share * amount
        p['demographics']['cultures'] = mixes[k]
        p['demographics']['religions'] = percentages(religion)
        if old != p['demographics']:
            changed[p['frontier_chart']] += 1
    # Keep authored national identities; normalize the broad Islam label only.
    for c in world['countries'].values():
        if c.get('region_pack') == 'frontier' and c.get('primary_religion') == 'Islam':
            c['primary_religion'] = 'Sunni Islam'
    return dict(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True)
    args = parser.parse_args()
    args.backup.mkdir(parents=True, exist_ok=True)
    original = CAMPAIGN.read_bytes()
    backup = args.backup / CAMPAIGN.name
    if not backup.exists():
        backup.write_bytes(original)
    world = json.loads(original)
    report = apply(world, read(RULES))
    CAMPAIGN.write_text(json.dumps(world, ensure_ascii=False, separators=(',', ':'))+'\n', encoding='utf-8')
    (args.backup/'changes.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
