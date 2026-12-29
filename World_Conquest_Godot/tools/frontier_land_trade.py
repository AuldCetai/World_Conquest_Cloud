"""Bake shared market corridors from the campaign's trade ledger and surveyed roads.

Run after frontier_campaign.py. This generator needs only the Python standard
library and never changes gameplay data. The Maritime layer handles water legs.
"""
import collections
import hashlib
import heapq
import json
import math
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/scenarios/japan_1400/campaign_frontier.json'
OUTPUT = ROOT / 'data/regions/frontier/overland.bin'
CELL = 480


def graph_for(provinces):
    graph = collections.defaultdict(dict)
    for pid, region in provinces.items():
        if region['water']:
            continue
        for other in region.get('travel_neighbors', region['neighbors']):
            neighbor = provinces.get(other)
            if not neighbor or neighbor['water']:
                continue
            length = math.hypot(region['x'] - neighbor['x'], region['y'] - neighbor['y'])
            graph[pid][other] = graph[other][pid] = length
    return graph


def shortest(graph, origin):
    queue = [(0., origin)]
    costs, previous = {origin: 0.}, {}
    while queue:
        cost, a = heapq.heappop(queue)
        if cost != costs[a]:
            continue
        for b, distance in graph[a].items():
            new = cost + distance
            if new < costs.get(b, math.inf):
                previous[b] = a
                costs[b] = new
                heapq.heappush(queue, (new, b))
    return previous


def select_pairs(ledger, charts):
    # All local routes, plus nearest trunk connections to the neighbouring
    # charts. Omit faraway alternatives that would blanket the whole mainland.
    selected, connectors = set(), {}
    joins = {'southern': ('north','vietnam','philippines','ming'), 'north': ('korea', 'ming'), 'vietnam': ('ming', 'philippines'),
             'taiwan': ('ming', 'philippines', 'ryukyu'), 'philippines': ('ryukyu',)}
    for key, route in ledger.items():
        if not route.get('available'):
            continue
        a, b = key.split('|')
        left, right = charts[a], charts[b]
        if left == right and left in joins:
            selected.add(key)
        if left not in joins or right not in joins[left]:
            left, right, a, b = right, left, b, a
        if right not in joins.get(left, ()):
            continue
        connector = (left, right)
        # A gateway on either side of the long Ming frontier.
        if right == 'ming' and left in ('north', 'vietnam'):
            connector += (b in ('xian', 'chengdu'),)
        choice = route['total_length'], key
        connectors[connector] = min(choice, connectors.get(connector, choice))
    # Two local markets per outer hub keep traffic legible, with a connection
    # to each adjoining older chart. Ferry legs are drawn at sea separately.
    for hub, region in charts.items():
        if region!='southern': continue
        near = sorted((v['total_length'],key) for key,v in ledger.items() if v.get('available') and hub in key.split('|') and all(charts[t]=='southern' for t in key.split('|')))
        selected.update(pair for _,pair in near[:2])
    selected.update(key for cost, key in connectors.values())
    return sorted(selected)


def route_order(key, provinces, hubs):
    order = {name:i for i,name in enumerate(hubs)}
    return sorted(key.split('|'),key=lambda k:(not provinces[hubs[k]].get('frontier_chart'), order[k]))


def corridors(world, paths, ferries):
    provinces = world['provinces']
    ledger = world['regional_trade_roads']['routes']
    hubs = {k: v['province'] for k, v in world['market_centres'].items()}
    charts = {k: provinces[v].get('frontier_chart', provinces[v].get('region_pack'))
              for k, v in hubs.items()}
    pairs = select_pairs(ledger, charts)
    graph = graph_for(provinces)
    if world.get('southern_expansion_version'):
        for pid in list(graph):
            if not provinces[pid].get('habitable',True) or provinces[pid].get('impassable'):
                for neighbor in graph.pop(pid):graph[neighbor].pop(pid,None)
    previous = {}
    roads = {}
    crossings = set()
    for key in pairs:
        # The campaign compiler visits new sources in book order. Using the
        # same endpoint here also resolves ties in exactly the same direction.
        a, b = route_order(key, provinces, hubs)
        start, dest = hubs[a], hubs[b]
        if start not in previous:
            previous[start] = shortest(graph, start)
        via = previous[start]
        coast = 0.
        legs = collections.defaultdict(float)
        while dest != start:
            other = via[dest]
            edge = '|'.join(sorted((dest, other)))
            length = graph[dest][other]
            if other in provinces[dest].get('ferry_neighbors', {}):
                crossings.add(edge)
                coast += length
            else:
                # The march path and road use the same surveyed centreline.
                # This also follows unpaved tracks in neutral territories.
                if edge in ferries or edge not in paths:
                    raise ValueError(f'No safe road for {key} at {edge}')
                roads[edge] = paths[edge]
                legs[other] += length / 2
                legs[dest] += length / 2
            dest = other
        actual = ledger[key]
        weights = actual['province_lengths']
        if (set(weights) != set(legs) or abs(coast - actual['sea_leg']['length']) > .0001 or
                any(abs(weights[u] - size) > .0001 for u, size in legs.items())):
            raise ValueError(f'Market ledger changed at {key}. Check routing rules.')
    print(f'{len(pairs)} market corridors, {len(roads)} distinct land links, {len(crossings)} ferry links omitted')
    return roads, set(hubs.values())


def trails(roads, hubs):
    # Join through-roads before baking so the two-way traffic runs smoothly
    # through intermediate villages, including those on tile boundaries.
    adjacent = collections.defaultdict(set)
    for edge in roads:
        a, b = edge.split('|')
        adjacent[a].add(b)
        adjacent[b].add(a)
    remaining = set(roads)
    stops = {a for a, near in adjacent.items() if len(near) != 2 or a in hubs}
    for first in sorted(stops) + sorted(adjacent.keys() - stops):
        for second in sorted(adjacent[first]):
            points = []
            a, b = first, second
            while True:
                key = '|'.join(sorted((a, b)))
                if key not in remaining:
                    break
                remaining.remove(key)
                trace = roads[key] if a < b else roads[key][::-1]
                if points and math.dist(points[-1], trace[0]) > .05:
                    raise ValueError(f'Disjoint road at {key}')
                points.extend(trace[1:] if points else trace)
                if b in stops:
                    break
                a, b = b, next(iter(adjacent[b] - {a}))
            if points:
                yield points
    assert not remaining


def strips(points):
    # Miter vectors in vertex colour let the GPU expand the ribbon in screen
    # pixels. The two sides share a continuous road-distance coordinate.
    normals, along = [], [0.]
    for (x, y), (u, v) in zip(points, points[1:]):
        length = math.hypot(u-x, v-y)
        normals.append(((y-v)/length, (u-x)/length))
        along.append(along[-1] + length)
    rows = []
    for i, (x, y) in enumerate(points):
        a, b = normals[max(0, i-1)], normals[min(i, len(normals)-1)]
        factor = max(.54, 1 + a[0]*b[0] + a[1]*b[1])
        rows.append((x, y, along[i], (a[0]+b[0])/factor, (a[1]+b[1])/factor))
    return rows


def bake(roads, hubs):
    tiles = collections.defaultdict(list)
    for points in trails(roads, hubs):
        rows = strips(points)
        groups = []
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            key = (int((a[0]+b[0])//(2*CELL)), int((a[1]+b[1])//(2*CELL)))
            if not groups or groups[-1][0] != key:
                groups.append((key, [a]))
            groups[-1][1].append(b)
        for key, piece in groups:
            tiles[key].append(piece)
    return tiles


def encode(pieces):
    coords, uv, colors, indices = [bytearray() for _ in range(4)]
    margin = 0.
    for piece in pieces:
        for i, (x, y, d, nx, ny) in enumerate(piece):
            n = len(coords)//8
            if i:
                indices.extend(struct.pack('<6I', n-2, n-1, n, n-1, n+1, n))
                margin = max(margin, .5*math.dist(piece[i-1][:2], (x, y)))
            for side in (-1, 1):
                # A nonzero width matters for horizontal and vertical AABBs.
                coords.extend(struct.pack('<2f', x + .2*side*nx, y + .2*side*ny))
                uv.extend(struct.pack('<2f', d, side))
                colors.extend(struct.pack('<4f', .5+nx/4, .5+ny/4, 0., 1.))
    raw = coords + uv + colors + indices
    return len(coords)//8, len(indices)//4, zlib.compress(raw, 9), margin


def main():
    world = json.loads(SOURCE.read_text(encoding='utf-8'))
    paths, ferries = {}, set()
    for module in world['region_modules']:
        source = (ROOT / module['geometry'].removeprefix('res://')).read_bytes()
        if hashlib.sha256(source).hexdigest() != module['sha256']:
            raise ValueError(f"Stale geometry for {module['id']}")
        geometry = json.loads(source)
        paths.update(geometry.get('march_routes', {}))
        for row in geometry.get('frontier_tracks', {}).get('replacements', []):
            paths[row['key']] = row['path']
        ferries.update('|'.join(sorted(edge)) for edge in geometry.get('ferries', []))
    if world.get('southern_expansion_version'):
        extra=json.loads((ROOT/'data/regions/visual_scenery.json').read_bytes())['packs']['frontier']
        paths.update(extra.get('island_marches',{}))
    tiles = bake(*corridors(world, paths, ferries))
    index, payload = bytearray(), bytearray()
    pad = 0
    for (x, y), pieces in sorted(tiles.items()):
        vertices, indices, block, margin = encode(pieces)
        pad = max(pad, math.ceil(margin))
        index.extend(struct.pack('<iiIII', x, y, vertices, indices, len(block)))
        payload.extend(block)
    fingerprint = next(r['sha256'] for r in world['region_modules'] if r['id'] == 'frontier')
    header = struct.pack('<8sIII32s', b'WCLAND01', CELL, len(tiles), pad, bytes.fromhex(fingerprint))
    OUTPUT.write_bytes(header + index + payload)
    from scenery_cache_manifest import refresh
    refresh(ROOT, ('overland_markets',))
    print(f'{len(tiles)} tiles, {pad} units overlap, {OUTPUT.stat().st_size} bytes')


if __name__ == '__main__':
    main()
