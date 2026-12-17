"""Build or verify the Korean dry-road subset. Ferries never count as detours.

    python tools/korea_network.py                    # fast, no GIS libraries
    python tools/korea_network.py --rebuild          # offline only
    python tools/korea_network.py --solve --limit inf  # unrestricted minimum

The campaign builder consumes highways.json. Rebuilding can use an optional
--geometry path to a full set of road curves, otherwise the same terrain
router as the campaign supplies the lengths directly from source data.
"""
import argparse
import heapq
import json
import math
from pathlib import Path
import random

REGION = Path(__file__).resolve().parents[1] / 'data/regions/korea'
MAX_DETOUR = 6.0


def _districts(region):
    land = json.loads((region / 'coasts.json').read_bytes())
    start = json.loads((region / 'region.json').read_bytes())['province_start']
    ids = {p['name']: f'JPN-{i:06d}' for i, p in enumerate(land, start)}
    if len(land) != len(ids):
        raise ValueError('Duplicate Korean settlement name')
    districts = {ids[p['name']]: p for p in land}
    graph = {u: {ids[v] for v in p['neighbors']} for u, p in districts.items()}
    for u, near in graph.items():
        if u in near or any(u not in graph[v] for v in near):
            raise ValueError(f'Invalid adjacency at {u}')
    return districts, graph


def _borders(graph):
    return sorted((u, v) for u, near in graph.items() for v in near if u < v)


def _verify(graph, roads):
    # Replacing each original edge with a 1- or 2-edge path preserves every
    # connected component, including peninsulas and isolated islands.
    kept = {u: set() for u in graph}
    if roads != sorted(set(roads)):
        raise ValueError('Roads must be sorted and unique')
    for u, v in roads:
        if u >= v or v not in graph.get(u, ()):
            raise ValueError(f'Invalid dry connection {u} to {v}')
        kept[u].add(v)
        kept[v].add(u)
    for u, v in _borders(graph):
        if v not in kept[u] and kept[u].isdisjoint(kept[v]):
            raise ValueError(f'No two-road alternative between {u} and {v}')
    return kept


def check(region=REGION):
    """Return canonical pairs after checking against original land borders."""
    region = Path(region)
    data = json.loads((region / 'highways.json').read_bytes())
    if data['schema'] != 1:
        raise ValueError('Unknown Korean road schema')
    pairs = [tuple(p) for p in data['roads']]
    _verify(_districts(region)[1], pairs)
    return pairs


def _lengths(region, districts, borders, geometry):
    if geometry:
        curves = json.loads(geometry.read_bytes())['march_routes']
        return [sum(map(math.dist, line, line[1:]))
                for edge in borders for line in (curves['|'.join(edge)],)]

    # No dependency on an earlier campaign. Use the same town-containing land
    # parts, river shoulders and elevation grid as korea_roads.build.
    import korea_roads
    import numpy as np
    import shapely as g

    heights = korea_roads.heightfield(region)
    rivers = json.loads((region / 'rivers.json').read_bytes())['rivers']
    water = g.union_all([g.LineString(r['points']).buffer(
        r['width_map_units'] * .53, quad_segs=3) for r in rivers])
    g.prepare(water)
    towns = {k: np.array(d['center']) for k, d in districts.items()}
    parts = {}
    for k, d in districts.items():
        area = g.union_all([g.Polygon(ring) for ring in d['rings']])
        parts[k] = next(piece for piece in g.get_parts(area)
                        if piece.contains(g.Point(towns[k])))
    return [korea_roads.trail(towns[u], towns[v], parts[u].union(parts[v]),
                              heights, water).length for u, v in borders]


def _order(graph, seed):
    """Greedy fill order. Tie-breaking affects peak memory, never optimality."""
    rng = random.Random(seed)
    pending, priority, order = [], {}, []
    graph = {i: row.copy() for i, row in graph.items()}

    def update(i):
        neighbors = graph[i]
        missing = sum(len(neighbors - graph[j]) - 1 for j in neighbors)
        priority[i] = missing + .2 * len(neighbors) + 2.8 * rng.random()
        heapq.heappush(pending, (priority[i], i))

    for i in graph:
        update(i)
    while graph:
        score, i = heapq.heappop(pending)
        if i not in graph or score != priority[i]:
            continue
        row = graph.pop(i)
        order.append((i, len(row)))
        for j in row:
            graph[j] = (graph[j] | row) - {i, j}
        for j in row.union(*(graph[k] for k in row)):
            update(j)
    return order


def _minimize(tables, dependencies):
    """Exact binary variable elimination. Store one bit per traceback choice."""
    import numpy as np
    order = _order(dependencies, 16)
    if max(width for _, width in order) > 27:
        order = min((_order(dependencies, seed) for seed in range(32)),
                    key=lambda seq: sum(1 << width for _, width in seq))
    if max(width for _, width in order) > 27:
        raise ValueError('Road graph too wide for offline table budget')
    choices = []
    for i, _ in order:
        bucket = [(keys, t) for keys, t in tables if i in keys]
        tables = [(keys, t) for keys, t in tables if i not in keys]
        remaining = tuple(sorted(set.union(*(set(k) for k, _ in bucket)) - {i}))
        off = np.zeros((2,) * len(remaining), dtype=np.int32)
        on = off.copy()
        for keys, table in bucket:
            shape = tuple(2 if k in keys else 1 for k in remaining)
            left, right = np.moveaxis(table, keys.index(i), 0)
            off += left.reshape(shape)
            on += right.reshape(shape)
        choices.append((i, remaining, np.packbits((on < off).ravel())))
        if remaining:
            np.minimum(off, on, out=off)
            tables.append((remaining, off))
        del bucket, on, off, left, right, table
    centers = set()
    for i, remaining, bits in reversed(choices):
        index = 0
        for k in remaining:
            index = 2 * index + int(k in centers)
        if bits[index // 8] & (128 >> (index % 8)):
            centers.add(i)
    return centers


def select(graph, edges, lengths, limit=MAX_DETOUR):
    """One binary variable per triangle, including non-facial triangles.

    Every omitted border needs a witness triangle with both other edges kept.
    No triangle can witness two omissions. Mark unused triangles as centers.
    Each witness can independently omit one edge whose OTHER triangles are
    all centers. This is necessary (two witnesses cannot use a missing side)
    and sufficient (no other witness can delete either of its required sides).
    Hence minimizing centers exactly minimizes road count. On ties, omit the
    longest feasible total length, rounded to 1/32 of a map unit per edge.
    """
    import numpy as np
    index = {e: k for k, e in enumerate(edges)}
    triangles = [(index[u, v], index[v, w], index[u, w])
                 for u, v in edges for w in sorted(graph[u] & graph[v]) if v < w]
    incident = [set() for _ in edges]
    for i, tri in enumerate(triangles):
        for e in tri:
            incident[e].add(i)
    weights = [round(x * 32) for x in lengths]
    penalty = sum(weights) + 1
    if 2 * penalty * len(triangles) > np.iinfo(np.int32).max:
        raise ValueError('Road cost exceeds integer budget')
    candidates, tables = [], []
    dependencies = {i: set() for i in range(len(triangles))}
    for i, tri in enumerate(triangles):
        perimeter = sum(lengths[e] for e in tri)
        eligible = [e for e in tri if perimeter - lengths[e] <= limit * lengths[e]]
        options = sorted(eligible, key=lambda e: (weights[e], e), reverse=True)
        candidates.append(options)
        keys = {i}
        for e in options:
            keys.update(incident[e])
            if len(incident[e]) == 1:
                break  # Free boundary edge dominates any shorter option.
        for k in keys:
            dependencies[k].update(keys - {k})
        keys = tuple(sorted(keys))
        # An impossible witness costs twice a center, so switching it to a
        # center strictly improves cost and cannot invalidate any neighbor.
        cost = np.full((2,) * len(keys), penalty * 2, dtype=np.int32)
        cost[tuple(1 if k == i else slice(None) for k in keys)] = penalty
        for e in reversed(options):
            mask = tuple(0 if k == i else 1 if k in incident[e] else slice(None)
                         for k in keys)
            cost[mask] = -weights[e]
        tables.append((keys, cost))
    centers = _minimize(tables, dependencies)
    removed = {next(e for e in opt if incident[e] - {i} <= centers)
               for i, opt in enumerate(candidates) if i not in centers}
    return [edge for j, edge in enumerate(edges) if j not in removed]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild', action='store_true', help='replace highways.json')
    parser.add_argument('--solve', action='store_true', help='solve without writing')
    parser.add_argument('--limit', type=float, default=MAX_DETOUR)
    parser.add_argument('--geometry', type=Path, help='optional full road geometry')
    args = parser.parse_args()
    districts, graph = _districts(REGION)
    edges = _borders(graph)
    if not (args.rebuild or args.solve):
        roads = check()
    else:
        lengths = _lengths(REGION, districts, edges, args.geometry)
        roads = select(graph, edges, lengths, args.limit)
        kept = _verify(graph, roads)
        weights = dict(zip(edges, lengths))

        def distance(u, v):
            return weights[tuple(sorted((u, v)))]

        ratios = [min(distance(u, k) + distance(k, v) for k in kept[u] & kept[v])
                  / distance(u, v) for u, v in edges if v not in kept[u]]
        if max(ratios, default=0) > args.limit + 1e-8:
            raise ValueError('Detour limit exceeded')
        print('Kept length: {:.4%}. Maximum detour: {:.3f}x'.format(
            sum(weights[e] for e in roads) / sum(lengths), max(ratios, default=0)))
        if args.rebuild:
            content = ',\n'.join('  ' + json.dumps(p, separators=(',', ':')) for p in roads)
            (REGION / 'highways.json').write_text(
                '{"schema":1,"roads":[\n' + content + '\n]}\n', encoding='utf-8')
    print(f'{len(roads)} of {len(edges)} dry roads. '
          f'All {len(edges) - len(roads)} omitted links have two-road alternatives.')


if __name__ == '__main__':
    main()
