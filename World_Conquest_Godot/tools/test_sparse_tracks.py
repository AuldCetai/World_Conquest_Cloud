"""Audit the published frontier road selection without calling the generator.

Run python tools/test_sparse_tracks.py [--root PROJECT] with Shapely 2.x.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

import shapely as g


EPS = .003  # Shared station tolerance in map units, well below a road width.
LAOHA = 'JPN-007014'


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def read(path):
    return json.loads(path.read_bytes())


def apply_patch(region, patch, finishing, joins):
    """Mirror MapData._apply_frontier_tracks, with indices in the original strips."""
    routes = region['march_routes']
    routes.update(finishing.get('island_marches', {}))
    tables = {'road_paths': finishing['road_paths'], 'road_joins': joins['roads']}
    retired = set(patch['retired'])
    check(retired and len(retired) == len(patch['retired']), 'Missing or duplicate retirements')
    for row in patch['replacements']:
        pid, i, key = row['pid'], row['index'], row['key']
        check(key in routes and key not in retired, f'Invalid replacement route {key}')
        check(0 <= i < len(tables['road_paths'][pid]) and i not in patch['road_paths'].get(pid, []),
              f'Invalid replacement index {pid}/{i}')
        tables['road_paths'][pid][i] = row['strip']
        routes[key] = row['path']
    for field, table in tables.items():
        for pid, remove in patch[field].items():
            check(len(set(remove)) == len(remove), f'Repeated index in {field} {pid}')
            for i in sorted(remove, reverse=True):
                check(0 <= i < len(table[pid]), f'Invalid strip {field} {pid}/{i}')
                del table[pid][i]
    for key in retired:
        del routes[key]
    ferries = {'|'.join(sorted(pair)) for pair in region['ferries']}
    check(ferries <= routes.keys(), 'Missing ferry')
    # Supplemental island marches have their own surveyed approaches.
    dry = routes.keys() - ferries - finishing.get('island_marches', {}).keys()
    return {key: g.LineString(routes[key]) for key in sorted(dry)}, tables, retired


def check_mesh(roads, tables, bridges, towns):
    # Match each entire strip. A single village approach can serve several
    # routes, whereas checking just its endpoints can hide an obsolete bend.
    keys = list(roads)
    index = g.STRtree(list(roads.values()))
    footprints = g.buffer(index.geometries, EPS)
    g.prepare(footprints)
    fragments = defaultdict(list)
    strips = []
    for field, table in tables.items():
        for pid, rows in table.items():
            for i, row in enumerate(rows):
                name = f'{field} {pid}/{i}'
                check(len(row) >= 2 and all(len(v) == 5 and all(map(math.isfinite, v)) for v in row),
                      f'Invalid stations on {name}')
                for a, b in zip(row, row[1:]):
                    check(a[4] < b[4] and abs(b[4] - a[4] - math.dist(a[:2], b[:2])) < EPS,
                          f'Broken texture distance on {name}')
                line = g.LineString([v[:2] for v in row])
                check(line.is_simple and not line.is_closed, f'Self-intersection on {name}')
                candidates = index.query(line.interpolate(.5, normalized=True), predicate='dwithin', distance=EPS)
                matches = [keys[j] for j in candidates if footprints[j].covers(line)]
                check(matches, f'Strip left without an active march on {name}')
                strips.append(line)
                for key in matches:
                    fragments[key].append(line)
    drawn = g.STRtree(strips)
    for key, route in roads.items():
        # A fork can reuse the first part of a longer, already drawn main
        # street. Check physical coverage without requiring a duplicate mesh.
        if not g.union_all(fragments[key]).buffer(EPS).covers(route):
            near = drawn.query(route, predicate='dwithin', distance=EPS)
            check(g.union_all(drawn.geometries[near]).buffer(EPS).covers(route),
                  f'Gap in rendered road {key}')
    # A province's army station can be far from its visible village. Check
    # the actual rendered strips of a serving route, not just its endpoints.
    served = defaultdict(list)
    for key, route in roads.items():
        for pid in key.split('|'):
            if pid in towns:
                served[pid].append(route)
    for pid, routes in served.items():
        site = g.Point(towns[pid]['site'][:2])
        check(any(route.distance(site) < EPS for route in routes)
              and len(drawn.query(site, predicate='dwithin', distance=EPS)), f'Village bypassed by roads {pid}')
    check(bridges, 'Missing frontier bridges')
    for bridge in bridges:
        check(bridge['deck_paths'], f'Empty bridge {bridge["id"]}')
        for points in bridge['deck_paths']:
            deck = g.LineString(points)
            near = drawn.query(deck, predicate='dwithin', distance=EPS)
            check(g.union_all(drawn.geometries[near]).buffer(EPS).covers(deck),
                  f'Unsupported bridge {bridge["id"]}')
    return len(strips), len(served)


def bypass_length(graph, provinces, a, b):
    owners = {provinces[a]['owner'], provinces[b]['owner']}
    seen = layer = {a}
    for steps in range(1, 7):
        layer = {v for u in layer for v in graph[u] if v not in seen and provinces[v]['owner'] in owners}
        if b in layer:
            return steps
        seen.update(layer)
    raise AssertionError(f'No two-way land bypass within six steps using only original owners for {a}|{b}')


def check_graph(ps, roads, retired):
    travel = {pid: set(p.get('travel_neighbors', p['neighbors'])) for pid, p in ps.items()}
    graph = defaultdict(set)
    land = {pid for pid, p in ps.items() if not p['water'] and p.get('habitable') and not p.get('impassable')}
    for u in land:
        for v in travel[u] & land:
            if u not in travel[v] or v in ps[u].get('ferry_neighbors', {}) or u in ps[v].get('ferry_neighbors', {}):
                continue
            # The original Ming network connects the mainland ends of the gateways.
            if ps[u].get('region_pack') == ps[v].get('region_pack') == 'ming' or '|'.join(sorted((u, v))) in roads:
                graph[u].add(v)
    for key, line in roads.items():
        a, b = key.split('|')
        check(b in graph[a], f'No reciprocal land travel for {key}')
        for pid, end in [(a, 0), (b, -1)]:
            check(math.dist(line.coords[end], (ps[pid]['x'], ps[pid]['y'])) < EPS, f'Wrong endpoint on {key}')
    counts = Counter()
    for key in sorted(retired):
        a, b = key.split('|')
        check(b not in travel[a] and a not in travel[b], f'Retired road still traversable {key}')
        check(b in ps[a]['neighbors'] and a in ps[b]['neighbors'], f'Lost geographic adjacency {key}')
        counts[bypass_length(graph, ps, a, b)] += 1
    check(travel[LAOHA] == {'JPN-002871', 'JPN-006168', 'JPN-007123'}, 'Unexpected Southwest Laoha junction')
    check(roads[LAOHA + '|JPN-007123'].is_simple, 'Loop on the northwest Laoha turn')
    return dict(sorted(counts.items()))


def audit(root):
    regions = root/'data/regions'
    ps = read(root/'data/scenarios/japan_1400/campaign_frontier.json')['provinces']
    patch = read(regions/'southern/geometry.json')['frontier_tracks']
    frontier = read(regions/'frontier/geometry.json')
    finishing = read(regions/'visual_scenery.json')['packs']['frontier']
    joins = read(regions/'frontier/road_joins.json')
    bridges = read(regions/'frontier/bridges.json')['bridges'] + joins['bridges']
    roads, tables, retired = apply_patch(frontier, patch, finishing, joins)
    expected = {pid for pid in joins['waystations'] if len(ps[pid]['travel_neighbors']) < 3}
    check(set(patch['stations']) == expected, 'Stale junction waystations')
    # Every other surveyed village must have a ferry instead of a missing road.
    endpoints = {pid for key in roads for pid in key.split('|')}
    for pid in finishing['towns'].keys() - endpoints:
        neighbors = set(ps[pid].get('travel_neighbors', ps[pid]['neighbors']))
        check(neighbors and neighbors == set(ps[pid].get('ferry_neighbors', {})),
              f'Village without surveyed access {pid}')
    for row in patch['replacements']:
        check(roads[row['key']].is_simple, f"Loop on revised road {row['key']}")
        for x, y, _ in joins['waystations'].get(row['pid'], []):
            check(roads[row['key']].distance(g.Point(x,y)) > 1.3,
                  f"Road running into a waystation {row['key']}")
    distances = check_graph(ps, roads, retired)
    strips, villages = check_mesh(roads, tables, bridges, finishing['towns'])
    print(f'Frontier | roads {len(roads)} | strips {strips} | villages {villages} | bridges {len(bridges)} | '
          f'retired {len(retired)} | bypass steps {distances} | Southwest Laoha checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    audit(parser.parse_args().root)
