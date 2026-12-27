"""Deterministic administrative regrouping; never edits geometry or travel links.

Run with --apply after reviewing the report. The explicit region policy is
moddable. Area membership is baked once, not calculated during simulation.
"""
import argparse
import colorsys
from collections import Counter, defaultdict
from itertools import combinations
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / 'data/scenarios/japan_1400/campaign_frontier.json'
POLICY = ROOT / 'data/regions/frontier/administrative_regions.json'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def connected(ids, graph):
    if not ids:
        return False
    found = {min(ids)}
    queue = list(found)
    for key in queue:
        for neighbor in graph[key] & ids - found:
            found.add(neighbor)
            queue.append(neighbor)
    return found == ids


def distance(a, b, ps):
    return (ps[a]['x'] - ps[b]['x']) ** 2 + (ps[a]['y'] - ps[b]['y']) ** 2


def graph_for(ids, ps):
    """Land adjacency plus shortest administrative bridges between islands.

    Bridges exist ONLY in this offline grouping graph. They are reported;
    no neighbor, ferry, exploration, or army movement link is written.
    """
    graph = {k: set(ps[k].get('neighbors', [])) & ids for k in ids}
    for k in ids:
        for n in list(graph[k]):
            graph[n].add(k)
    pending = set(ids)
    components = []
    while pending:
        group = {min(pending)}
        queue = list(group)
        for k in queue:
            for n in graph[k] - group:
                group.add(n)
                queue.append(n)
        components.append(group)
        pending -= group
    bridges = []
    while len(components) > 1:
        _, a, b, i, j = min(
            (distance(a, b, ps), a, b, i, j)
            for i, left in enumerate(components) for j in range(i + 1, len(components))
            for a in left for b in components[j])
        graph[a].add(b)
        graph[b].add(a)
        bridges.append([a, b])
        components[i] |= components.pop(j)
    return graph, bridges


def exact_partition(ids, graph):
    """Small local repair: exact cover using connected sets of 3-5 nodes."""
    options = defaultdict(list)
    for size in (4, 3, 5):
        for nodes in combinations(sorted(ids), size):
            group = frozenset(nodes)
            if connected(group, graph):
                for k in nodes:
                    options[k].append(group)
    failed = set()

    def solve(left):
        if not left:
            return []
        if left in failed:
            return None
        key = min(left, key=lambda k: (sum(g <= left for g in options[k]), k))
        for group in options[key]:
            if group <= left:
                rest = solve(left - group)
                if rest is not None:
                    return [set(group), *rest]
        failed.add(left)
        return None
    return solve(frozenset(ids))


def partition(ids, ps, graph):
    pending = set(ids)
    groups = []
    while pending:
        seed = min(pending, key=lambda k: (len(graph[k] & pending), k))
        group = {seed}
        pending.remove(seed)
        while len(group) < 4:
            frontier = set.union(*(graph[k] for k in group)) & pending
            if not frontier:
                break
            node = min(frontier, key=lambda k: (
                len(graph[k] & pending), sum(distance(k, p, ps) for p in group), k))
            group.add(node)
            pending.remove(node)
        groups.append(group)
    while any(len(g) < 3 for g in groups):
        bad = min((g for g in groups if len(g) < 3), key=min)
        nearby = [g for g in groups if g is not bad and
                  any(graph[k] & g for k in bad)]
        repaired = False
        # Usually one neighboring area is sufficient. Up to three allows a
        # stranded boundary pair to borrow a connected path without moving it.
        for count in (1, 2, 3):
            for neighbors in combinations(sorted(nearby, key=min), count):
                selected = [bad, *neighbors]
                merged = set.union(*selected)
                if len(merged) > 17:
                    continue
                replacement = exact_partition(merged, graph)
                if replacement is not None:
                    groups = [g for g in groups if all(g is not old for old in selected)] + replacement
                    repaired = True
                    break
            if repaired:
                break
        if not repaired:
            # Expand the local neighborhood once; never fall back to an
            # oversized area or silently add a simulation connection.
            second = [g for g in groups if g is not bad and g not in nearby and
                      any(graph[k] & g for near in nearby for k in near)]
            for first in nearby:
                for other in second:
                    merged = bad | first | other
                    replacement = exact_partition(merged, graph)
                    if replacement is not None:
                        groups = [g for g in groups if g is not bad and g is not first and g is not other] + replacement
                        repaired = True
                        break
                if repaired:
                    break
        if not repaired:
            raise ValueError(f'Cannot partition local area at {min(bad)}')
    assert set.union(*groups) == ids
    assert all(3 <= len(g) <= 5 and connected(g, graph) for g in groups)
    return sorted(groups, key=min)


def muted_color(key):
    raw = hashlib.sha256(key.encode('ascii')).digest()
    # Japanese area hues, softened to a narrow pastel/earth luminance band.
    return '#%02x%02x%02x' % tuple(round(c * 255) for c in colorsys.hls_to_rgb(
        int.from_bytes(raw[:2], 'big') / 65535, .59 + raw[2] / 255 * .07, .20))


def province_footprints(world):
    result = {}
    for module in world['region_modules']:
        if module['id'] != 'frontier':
            continue
        geometry = read(ROOT / module['geometry'].removeprefix('res://'))
        for key, triangles in geometry['triangles'].items():
            result[key] = sum(abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
                for a, b, c in zip(triangles[::3], triangles[1::3], triangles[2::3]))
    return result


def regional_groups(ids, ps, graph, footprints, target):
    """Use geographic footprint, not population/province count, for size.

    Siberia's much lower density should not make one region many times the
    geographic size of a Chinese province. Never split the actual locations.
    """
    pending = set(ids)
    groups = []
    while pending:
        seed = min(pending, key=lambda k: (len(graph[k] & pending), k))
        group = {seed}
        pending.remove(seed)
        total = footprints[seed]
        while pending and (total < target or len(group) < 3):
            frontier = set.union(*(graph[k] for k in group)) & pending
            if not frontier:
                break
            node = min(frontier, key=lambda k: (sum(distance(k, p, ps) for p in group)/len(group), k))
            group.add(node)
            pending.remove(node)
            total += footprints[node]
        groups.append(group)
    for group in list(groups):
        if len(group) >= 3:
            continue
        neighbors = [g for g in groups if g is not group and any(graph[k] & g for k in group)]
        target_group = min(neighbors, key=lambda g: (sum(footprints[k] for k in g), min(g)))
        target_group.update(group)
        groups.remove(group)
    assert all(len(g) >= 3 and connected(g, graph) for g in groups)
    return sorted(groups, key=min)


def apply(world, policy):
    ps = world['provinces']
    report = {'old_regions': {}, 'regions': {}, 'administrative_island_bridges': {}, 'tundra': []}
    old = Counter(p.get('region', '') for p in ps.values() if not p.get('water'))
    report['old_regions'] = dict(old)
    look = {a: name for name, row in policy['regions'].items() for a in row['source_areas']}
    for k, p in ps.items():
        if p.get('water'):
            continue
        if p.get('region') == policy['source_region']:
            source = p.get('administrative_source_area', p.get('area'))
            if source not in look:
                raise ValueError(f'Unmapped source area: {k} {source}')
            p['administrative_source_area'] = source
            p['region'] = look[source]
        if p.get('region') in policy['regions']:
            p['region_color'] = policy['regions'][p['region']]['color']
            lat = p.get('latitude', 45.8 - p['y'] * 16.1 / 2400)
            # Approximate treeline: Taymyr and the Arctic coastal belt, with
            # the colder northeastern peninsula extending farther south.
            threshold = 66 if p['region'] == 'Chukotka' else 69
            if lat >= threshold:
                if p.get('vegetation') != 'Tundra':
                    report['tundra'].append(k)
                p['vegetation'] = 'Tundra'
                p['climate'] = 'Polar'
    footprints = province_footprints(world)
    macro_regions = {name: {k for k, p in ps.items() if not p.get('water') and p.get('region') == name}
                     for name in policy['regions']}
    regional_names = set()
    report['new_region_footprints'] = {}
    for macro, ids in macro_regions.items():
        graph, _ = graph_for(ids, ps)
        groups = regional_groups(ids, ps, graph, footprints, policy['region_target_map_area'])
        for group in groups:
            # Retain recognizable local geographic names rather than numbered
            # generic districts. Repeated basins receive compass qualifiers.
            source = max(Counter({a: sum(footprints[k] for k in group if ps[k]['administrative_source_area'] == a)
                                  for a in {ps[k]['administrative_source_area'] for k in group}}).items(), key=lambda row: row[1])[0]
            name = source
            if name in regional_names:
                original = {k for k in ids if ps[k]['administrative_source_area'] == source}
                gx = sum(ps[k]['x'] for k in group) / len(group)
                gy = sum(ps[k]['y'] for k in group) / len(group)
                ox = sum(ps[k]['x'] for k in original) / len(original)
                oy = sum(ps[k]['y'] for k in original) / len(original)
                prefix = ('Northern' if gy < oy else 'Southern') if abs(gy-oy) > abs(gx-ox) else ('Western' if gx < ox else 'Eastern')
                # Avoid contradictory compounds such as Western Eastern Sayan.
                stem = re.sub(r'^(Northern|Southern|Western|Eastern|North|South|West|East) ', '', source)
                name = prefix + ' ' + stem
                if name in regional_names:
                    anchor = max(group, key=lambda k: (footprints[k], k))
                    name = ps[anchor]['name'] + ' District'
            if name in regional_names:
                raise ValueError(f'Duplicate geographic region name: {name}')
            regional_names.add(name)
            report['new_region_footprints'][name] = round(sum(footprints[k] for k in group), 2)
            for k in group:
                ps[k]['region'] = name
                ps[k]['region_color'] = muted_color('REGION-' + name)
    # A source basin can have small mainland outliers. Reassign them to their
    # actual neighboring region, rather than inventing administrative bridges
    # over intervening land. True offshore islands retain their regional home.
    report['regional_outliers'] = []
    for region in sorted(regional_names):
        ids = {k for k, p in ps.items() if not p.get('water') and p.get('region') == region}
        pending = set(ids)
        components = []
        while pending:
            component = {min(pending)}
            queue = list(component)
            for k in queue:
                for n in set(ps[k].get('neighbors', [])) & ids - component:
                    component.add(n)
                    queue.append(n)
            components.append(component)
            pending -= component
        for component in sorted(components, key=len, reverse=True)[1:]:
            neighbors = Counter(ps[n]['region'] for k in component for n in ps[k].get('neighbors', [])
                                if n in ps and not ps[n].get('water') and ps[n].get('region') in regional_names
                                and ps[n]['region'] != region)
            if not neighbors:
                continue
            target = neighbors.most_common(1)[0][0]
            for k in component:
                ps[k]['region'] = target
                ps[k]['region_color'] = muted_color('REGION-' + target)
                report['regional_outliers'].append(dict(province=k, old=region, region=target))
    report['new_region_footprints'] = {name: round(sum(footprints[k] for k, p in ps.items()
        if not p.get('water') and p.get('region') == name), 2) for name in sorted(regional_names)}
    by_region = defaultdict(set)
    for k, p in ps.items():
        if not p.get('water'):
            by_region[p.get('region', 'Unassigned')].add(k)
    catalog = {}
    for region, ids in sorted(by_region.items()):
        graph, bridges = graph_for(ids, ps)
        groups = partition(ids, ps, graph)
        slug = re.sub('[^A-Z0-9]+', '-', region.upper()).strip('-')
        for index, group in enumerate(groups, 1):
            key = f'AR-{slug}-{index:03d}'
            anchor = max(group, key=lambda k: (ps[k].get('urban', 0) + ps[k].get('rural', 0), k))
            label = ps[anchor].get('name', region) + ' District'
            ink = muted_color(key)
            catalog[key] = dict(name=label, region=region, provinces=sorted(group), color=ink)
            for k in group:
                ps[k].update(area=key, area_name=label, area_color=ink)
                ps[k].pop('area_id', None)
        report['regions'][region] = dict(provinces=len(ids), areas=len(groups), sizes=dict(Counter(map(len, groups))))
        if bridges:
            report['administrative_island_bridges'][region] = bridges
    world['areas'] = catalog
    visibility = world.setdefault('initial_visibility', {})
    visibility.pop(policy['source_region'], None)
    for region in sorted(regional_names):
        visibility[region] = [region]
    world.setdefault('initial_known_water', {}).pop(policy['source_region'], None)
    # Water bordering each new home region follows the existing coastal rule.
    for region in sorted(regional_names):
        world['initial_known_water'][region] = sorted({n for k in by_region[region]
            for n in ps[k].get('neighbors', []) if n in ps and ps[n].get('water')})
    world['initial_visibility'] = dict(sorted(world['initial_visibility'].items()))
    world['initial_known_water'] = dict(sorted(world['initial_known_water'].items()))
    world['administrative_setup_revision'] = policy['revision']
    report['locations'] = len(ps)
    report['land'] = sum(not p.get('water', False) for p in ps.values())
    report['areas'] = len(catalog)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--backup', type=Path)
    args = parser.parse_args()
    world = read(CHART)
    if world.get('administrative_setup_revision') == read(POLICY)['revision']:
        raise SystemExit('Already applied; use a reviewed source checkpoint to rebuild.')
    report = apply(world, read(POLICY))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if args.apply:
        if not args.backup:
            parser.error('--apply requires --backup')
        if args.backup.exists():
            raise SystemExit('Backup exists; refusing to overwrite the checkpoint.')
        args.backup.parent.mkdir(parents=True, exist_ok=True)
        args.backup.write_bytes(CHART.read_bytes())
        CHART.write_text(json.dumps(world, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('tundra', 'administrative_island_bridges')}, indent=2))
    print('Tundra changes:', len(report['tundra']))


if __name__ == '__main__':
    main()
