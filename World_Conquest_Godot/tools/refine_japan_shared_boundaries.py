r"""Bounded shared-chain refinement of ORIGINAL Japan geometry.

Requires numpy, shapely>=2 and mapbox_earcut. No runtime dependency is added.
Shipped command (run from the existing game project; output map.json must exist):
  python tools/refine_japan_shared_boundaries.py --source-dir ORIGINAL/Japan \
    --output-dir data/scenarios/japan_1400 --window 10 --max-deviation 3 \
    --tolerance 0.1 --report reports/japan_refinement.json --write
Without --write, only the complete validated result/report is computed. Always
read an original source directory; the tool rejects already-refined input.
"""
from __future__ import annotations
import argparse
import base64
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import zlib
import numpy as np
import mapbox_earcut
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def edge(a, b):
    return tuple(sorted((tuple(a), tuple(b))))


def topology(polygons, land):
    occurrences = defaultdict(list)
    for pid, rings in polygons.items():
        for ri, ring in enumerate(rings):
            for i, a in enumerate(ring):
                b = ring[(i + 1) % len(ring)]
                if a != b:
                    occurrences[edge(a, b)].append((pid, ri, i))
    shared = {e: rows for e, rows in occurrences.items()
              if len(rows) == 2 and len({r[0] for r in rows}) == 2 and all(r[0] in land for r in rows)}
    fixed = {p for e in occurrences if e not in shared for p in e}
    adjacent = defaultdict(list)
    pairs = {}
    for e, rows in shared.items():
        pairs[e] = tuple(sorted(r[0] for r in rows))
        for p in e:
            adjacent[p].append(e)
    for p, es in adjacent.items():
        if len(es) != 2 or pairs[es[0]] != pairs[es[1]]:
            fixed.add(p)
    return occurrences, shared, fixed, adjacent, pairs


def chains(shared, fixed, adjacent, pairs):
    result, visited = [], set()
    for first in sorted(shared):
        if first in visited:
            continue
        start = next((p for p in first if p in fixed), first[0])
        points, current, e = [start], start, first
        while True:
            visited.add(e)
            current = e[1] if e[0] == current else e[0]
            points.append(current)
            if current in fixed or current == start:
                break
            next_edges = [candidate for candidate in adjacent[current] if candidate not in visited]
            if not next_edges:
                break
            e = next_edges[0]
        # If the first edge was in the middle, extend backwards to its endpoint.
        if start not in fixed and points[-1] != start:
            reverse, current = [], start
            while current not in fixed:
                remaining = [candidate for candidate in adjacent[current] if candidate not in visited]
                if not remaining:
                    break
                e = remaining[0]
                visited.add(e)
                current = e[1] if e[0] == current else e[0]
                reverse.append(current)
            points = list(reversed(reverse)) + points
        result.append({'old': points, 'owners': pairs[first]})
    return result


def arc_smoothed_chain(points, window, tolerance, maximum):
    """Gaussian smoothing at uniform arc-length, with pinned endpoints.

    Unlike adjacent-edge corner cuts, this sees the same physical neighbourhood
    on sparsely sampled long straights and densely sampled original curves.
    A single displacement blend enforces the symmetric Hausdorff limit without
    shortening the visible transition width around a sharp bend.
    """
    original = LineString(points)
    xy = np.asarray(points, dtype=float)
    distances = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))))
    if distances[-1] < .01:
        return points, 0.
    count = max(3, math.ceil(distances[-1]) + 1)
    arc = np.linspace(0., distances[-1], count)
    sampled = np.column_stack([np.interp(arc, distances, xy[:, axis]) for axis in (0, 1)])
    step = distances[-1] / (count - 1)
    radius = max(1, math.ceil(window / step))
    offsets = np.arange(-radius, radius + 1) * step
    weights = np.exp(-.5 * (offsets / (window / 2.5)) ** 2)
    weights /= weights.sum()
    smooth = np.column_stack([np.convolve(np.pad(sampled[:, axis], radius, mode='edge'), weights, mode='valid') for axis in (0, 1)])
    smooth[0], smooth[-1] = sampled[0], sampled[-1]
    blend = 1.
    for _attempt in range(10):
        candidate = sampled + (smooth - sampled) * blend
        path = list(LineString(candidate).simplify(tolerance, preserve_topology=True).coords)
        path = [tuple(round(float(v), 6) for v in p) for p in path]
        path[0], path[-1] = points[0], points[-1]
        shape = LineString(path)
        deviation = original.hausdorff_distance(shape)
        if shape.is_simple and (not original.is_ring or shape.is_ring) and deviation <= maximum:
            return path, deviation
        blend *= min(.8, maximum / max(deviation, 1e-8) * .98)
    return points, 0.


def rebuild_rings(original, changed, edge_chains):
    output = dict(original)
    for pid, rings in original.items():
        rebuilt = []
        for ring in rings:
            closed = len(ring) > 1 and ring[0] == ring[-1]
            pts = [tuple(p) for p in (ring[:-1] if closed else ring)]
            affected = [i for i in range(len(pts)) if edge_chains.get(edge(pts[i], pts[(i + 1) % len(pts)])) in changed]
            if not affected:
                rebuilt.append(ring)
                continue
            starts = [i for i in affected if pts[i] in (changed[edge_chains[edge(pts[i], pts[(i + 1) % len(pts)])]]['old'][0],
                                                        changed[edge_chains[edge(pts[i], pts[(i + 1) % len(pts)])]]['old'][-1])]
            if not starts:
                raise ValueError(f'No shared-chain endpoint in {pid}')
            i, walked, result = starts[0], 0, []
            while walked < len(pts):
                a, b = pts[i % len(pts)], pts[(i + 1) % len(pts)]
                cid = edge_chains.get(edge(a, b))
                if cid in changed:
                    chain = changed[cid]
                    forward = a == chain['old'][0] and b == chain['old'][1]
                    reverse = a == chain['old'][-1] and b == chain['old'][-2]
                    if not forward and not reverse:
                        raise ValueError(f'Noncontiguous chain in {pid}')
                    path = chain['new'] if forward else list(reversed(chain['new']))
                    result.extend(path[:-1])
                    count = len(chain['old']) - 1
                    walked += count
                    i += count
                else:
                    result.append(a)
                    walked += 1
                    i += 1
            if walked != len(pts):
                raise ValueError(f'Chain traversed a ring boundary in {pid}')
            if closed:
                result.append(result[0])
            rebuilt.append([list(p) for p in result])
        output[pid] = rebuilt
    return output


def shapes(polygons, ids):
    return {pid: unary_union([Polygon(r) for r in polygons[pid]]) for pid in ids}


def validate(original, updated, before, land, anchors, chain_owners):
    bad = set()
    for pid in land:
        if any(len({tuple(p) for p in r}) < 3 for r in updated[pid]):
            bad.add(pid)
            continue
        rings = [Polygon(r) for r in updated[pid]]
        if any(not p.is_valid or p.area <= 0. for p in rings):
            bad.add(pid)
    if bad:
        return bad, None
    after = shapes(updated, land)
    for pid, shape in after.items():
        if not shape.is_valid or not shape.covers(anchors[pid]) or abs(shape.area - before[pid].area) > max(.2, before[pid].area * .015):
            bad.add(pid)
    ids = sorted(land)
    tree = STRtree([after[pid] for pid in ids])
    for i, a in enumerate(ids):
        for j in tree.query(after[a], predicate='intersects'):
            if int(j) <= i:
                continue
            b = ids[int(j)]
            increase = after[a].intersection(after[b]).area - before[a].intersection(before[b]).area
            if increase > 2e-7:
                bad.update((a, b))
    return bad, after


def triangles(geometry, provinces):
    output, removed = {}, 0
    for water, key in ((False, 'land_raster_cache'), (True, 'water_raster_cache')):
        parts = {p: rings for p, rings in geometry['polygons'].items() if bool(provinces[p]['water']) == water}
        cache = geometry.get(key, {})
        fills = cache.get('polygons', {}) if cache.get('source_sha256') == digest(parts) else {}
        if set(fills) != set(parts) or (not water and cache.get('schema') != 1):
            fills = {}
        for pid, rings in parts.items():
            chunks = []
            for ring in fills.get(pid, rings):
                xy = np.asarray(ring, dtype=np.float64)
                indices = mapbox_earcut.triangulate_float64(xy, np.array([len(ring)], dtype=np.uint32))
                tris = xy[indices].astype('<f4').reshape(-1, 3, 2)
                cross = ((tris[:, 1, 0] - tris[:, 0, 0]).astype(float) * (tris[:, 2, 1] - tris[:, 0, 1]) -
                         (tris[:, 1, 1] - tris[:, 0, 1]).astype(float) * (tris[:, 2, 0] - tris[:, 0, 0]))
                keep = np.abs(cross) > 1e-12
                removed += int((~keep).sum())
                chunks.append(tris[keep].reshape(-1, 2))
            output[pid] = np.concatenate(chunks).tolist() if chunks else []
    return {'triangles': output}, removed


def refine(source_dir, output_dir, maximum=3., tolerance=.1, window=10.):
    original_bytes = (source_dir / 'polygons.json').read_bytes()
    geometry = json.loads(original_bytes)
    if 'shared_chain_refinement' in geometry:
        raise ValueError('Input was already refined. Supply the original baseline directory.')
    world = json.loads((output_dir / 'map.json').read_text(encoding='utf-8-sig'))
    source_world = json.loads((source_dir / 'map.json').read_text(encoding='utf-8-sig'))
    if world['provinces'] != source_world['provinces']:
        raise ValueError('Province metadata differs from the original baseline; review anchors first.')
    old = geometry['polygons']
    ids = sorted(old)
    land = {pid for pid in ids if not world['provinces'][pid]['water']}
    anchors = {pid: Point(world['provinces'][pid]['x'], world['provinces'][pid]['y']) for pid in land}
    occurrences, shared, fixed, adjacent, pairs = topology(old, land)
    # Protect city-near vertices in addition to every nonshared edge and junction.
    cells = defaultdict(list)
    protection = maximum * 2 + .5
    for p in anchors.values():
        cells[(math.floor(p.x / protection), math.floor(p.y / protection))].append(p)
    for vertex in adjacent:
        cx, cy = math.floor(vertex[0] / protection), math.floor(vertex[1] / protection)
        if any((vertex[0] - p.x) ** 2 + (vertex[1] - p.y) ** 2 < protection ** 2
               for x in range(cx - 1, cx + 2) for y in range(cy - 1, cy + 2) for p in cells[(x, y)]):
            fixed.add(vertex)
    all_chains = chains(shared, fixed, adjacent, pairs)
    edge_chains, proposed = {}, {}
    for cid, chain in enumerate(all_chains):
        for a, b in zip(chain['old'], chain['old'][1:]):
            edge_chains[edge(a, b)] = cid
        path, deviation = arc_smoothed_chain(chain['old'], window, tolerance, maximum)
        if path != chain['old']:
            chain.update(new=path, deviation=deviation)
            proposed[cid] = chain
    # The source render network quantizes to .001, unlike raw float64 outlines.
    # Match by province pair and buffered original support, retaining all other
    # cached rows byte-for-byte, notably every coast and every water boundary.
    rows = list(struct.iter_unpack('<6f', zlib.decompress(base64.b64decode(geometry['render_borders']['data']))))
    matching = defaultdict(list)
    buffers = {cid: LineString(c['old']).buffer(.005) for cid, c in proposed.items()}
    by_pair = defaultdict(list)
    for cid, chain in proposed.items():
        by_pair[chain['owners']].append(cid)
    row_chain = {}
    for index, row in enumerate(rows):
        if row[4] < 0 or row[5] < 0:
            continue
        pair = tuple(sorted((ids[int(row[4])], ids[int(row[5])])))
        candidates = by_pair.get(pair, ())
        if not candidates:
            continue
        line = LineString((row[:2], row[2:4]))
        for cid in candidates:
            if buffers[cid].covers(line):
                row_chain[index] = cid
                matching[cid].append(index)
                break
    proposed = {cid: chain for cid, chain in proposed.items() if matching[cid]}
    before = shapes(old, land)
    rejected = set()
    for _attempt in range(12):
        updated = rebuild_rings(old, proposed, edge_chains)
        bad, after = validate(old, updated, before, land, anchors, proposed)
        if not bad:
            break
        remove = {cid for cid, chain in proposed.items() if any(pid in bad for pid in chain['owners'])}
        if not remove:
            details = [(p, old[p] != updated[p], None if after is None else after[p].is_valid,
                        None if after is None else after[p].covers(anchors[p]),
                        None if after is None else after[p].area - before[p].area) for p in sorted(bad)]
            raise ValueError(f'Invalid geometry cannot be repaired: {details}')
        rejected.update(remove)
        for cid in remove:
            del proposed[cid]
    else:
        raise ValueError('Geometry validation did not converge.')
    old_union, new_union = unary_union(list(before.values())), unary_union(list(after.values()))
    coast_difference = old_union.symmetric_difference(new_union).area
    if coast_difference > 1e-5:
        raise ValueError(f'Land support changed by {coast_difference}; no files written.')
    for pid in set(ids) - land:
        assert updated[pid] == old[pid], 'Water polygons changed'
    network, done = [], set()
    for index, row in enumerate(rows):
        cid = row_chain.get(index)
        if cid not in proposed:
            network.append(row)
        elif cid not in done:
            done.add(cid)
            chain = proposed[cid]
            left, right = (float(ids.index(pid)) for pid in chain['owners'])
            for a, b in zip(chain['new'], chain['new'][1:]):
                a, b = tuple(round(v, 3) for v in a), tuple(round(v, 3) for v in b)
                if a != b:
                    network.append(tuple(np.asarray((*a, *b, left, right), dtype='<f4').tolist()))
    packed = b''.join(struct.pack('<6f', *row) for row in network)
    geometry['polygons'] = updated
    land_parts = {pid: updated[pid] for pid in sorted(land)}
    geometry['land_raster_cache'] = {'schema': 1, 'radius': 0., 'source_sha256': digest(land_parts), 'polygons': land_parts,
        'authoring_release': 'bounded-shared-chain-refinement', 'coast_support_difference': coast_difference}
    geometry['render_borders'] = {'schema': 1, 'ids_sha256': hashlib.sha256('\n'.join(ids).encode()).hexdigest(),
        'count': len(network), 'suppressed_micro_edges': geometry['render_borders'].get('suppressed_micro_edges', 0),
        'data': base64.b64encode(zlib.compress(packed, 9)).decode()}
    geometry['method'] = 'Bounded shared land-chain refinement; exact original coasts, water, islands and junctions'
    source_hash = hashlib.sha256(original_bytes).hexdigest()
    geometry['shared_chain_refinement'] = {'source_sha256': source_hash, 'algorithm': 'arc_length_gaussian', 'window': window,
        'maximum_deviation': maximum,
        'simplification_tolerance': tolerance, 'accepted_chains': len(proposed), 'fixed_vertices': len(fixed)}
    world['render_edges'] = [[*(round(float(v), 4) for v in row[:4]), ids[int(row[4])] if row[4] >= 0 else '',
                              ids[int(row[5])] if row[5] >= 0 else ''] for row in network]
    baked, removed = triangles(geometry, world['provinces'])
    report = {'source_sha256': source_hash, 'algorithm': 'arc_length_gaussian', 'window': window, 'province_count': len(ids), 'shared_land_edges': len(shared),
        'chains_total': len(all_chains), 'chains_accepted': len(proposed), 'chains_rollback': len(rejected),
        'max_chain_deviation': max((c['deviation'] for c in proposed.values()), default=0),
        'changed_provinces': sum(old[pid] != updated[pid] for pid in land),
        'raw_points_before': sum(len(r) for rs in old.values() for r in rs),
        'raw_points_after': sum(len(r) for rs in updated.values() for r in rs),
        'land_fill_points_before': sum(len(r) for rs in json.loads(original_bytes)['land_raster_cache']['polygons'].values() for r in rs),
        'land_fill_points_after': sum(len(r) for rs in land_parts.values() for r in rs),
        'render_edges_before': len(rows), 'render_edges_after': len(network),
        'triangles_after': sum(len(v) // 3 for v in baked['triangles'].values()), 'zero_float32_triangles_removed': removed,
        'land_support_symmetric_difference': coast_difference, 'city_anchors_preserved': len(anchors),
        'maximum_province_area_change_percent': max(abs(after[p].area - before[p].area) / before[p].area * 100 for p in land)}
    return geometry, world, baked, report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--max-deviation', type=float, default=3.)
    parser.add_argument('--tolerance', type=float, default=.1)
    parser.add_argument('--window', type=float, default=10.)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.source_dir.resolve() == args.output_dir.resolve():
        parser.error('Original source and output directories must differ.')
    if min(args.max_deviation, args.window, args.tolerance) <= 0:
        parser.error('All distances must be positive.')
    geometry, world, baked, report = refine(args.source_dir, args.output_dir, args.max_deviation, args.tolerance, args.window)
    if args.write:
        files = {'polygons.json': geometry, 'map.json': world, 'render_triangles.json': baked}
        temporary = []
        for name, value in files.items():
            path = args.output_dir / (name + '.refinement.tmp')
            path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            temporary.append((path, args.output_dir / name))
        for path, target in temporary:
            path.replace(target)
    report['written'] = args.write
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
