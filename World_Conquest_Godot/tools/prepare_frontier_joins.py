"""Bake the missing landward halves of Frontier inter-regional roads.

Run after changing the regional surveys or refreshing visual_scenery.json.
Only the small presentation sidecar is generated. Road links, travel clocks and
property ownership remain those of the authored campaign.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import shapely as geo
import frontier_bridges as spans


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = 'frontier/road_joins.json'
SOURCES = ('frontier/geometry.json', 'frontier/water.json', 'frontier/bridges.json',
           'korea/rivers.json', 'ming/water.json', 'korea/geometry.json', 'ming/geometry.json')
TOL = .001


def ribbon(line, ends, stations):
    xy = np.array(geo.remove_repeated_points(line, TOL).coords)
    xy[0], xy[-1] = line.coords[0], line.coords[-1]
    delta = np.diff(xy, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    if min(lengths) < TOL:
        raise ValueError(f'Collapsed border approach at {xy[0]}')
    tangents = delta / lengths[:, None]
    normals = np.column_stack((-tangents[:, 1], tangents[:, 0]))
    left, right = np.vstack((normals[0], normals)), np.vstack((normals, normals[-1]))
    miter = (left + right) / (1 + (left * right).sum(1)).clip(.65)[:, None]
    miter /= np.clip(np.linalg.norm(miter, axis=1), 1e-8, 1.)[:, None]
    # Snap to the actual neighbouring station including its edge vertices.
    # This avoids even a subpixel triangular notch when the road turns.
    for i in [0, -1]:
        candidates = ends.query(geo.Point(xy[i]), predicate='dwithin', distance=TOL)
        if not len(candidates):
            continue  # the other endpoint is the province's own settlement
        match = max(candidates, key=lambda j: abs(miter[i] @ stations[j][2:4]))
        station = stations[match]
        xy[i] = station[:2]
        miter[i] = np.sign(miter[i] @ station[2:4]) * np.array(station[2:4])
    result = np.column_stack((xy, miter, np.r_[0., lengths.cumsum()])).round(6)
    if not np.isfinite(result).all() or np.linalg.norm(miter, axis=1).min() < .9:
        raise ValueError(f'Invalid approach vectors at {xy}: {miter}')
    return result.tolist()


def approaches(module, finished, provinces):
    keys = set(module['polygons'])
    maritime = {'|'.join(sorted(pair)) for pair in module['ferries']}
    cells = geo.STRtree([geo.Polygon(ring).buffer(0) for rings in module['polygons'].values()
                         for ring in rings])
    strips = [path for paths in finished['road_paths'].values() for path in paths]
    stations = [strip[i] for strip in strips for i in (0, -1)]
    ends = geo.STRtree([geo.Point(p[:2]) for p in stations])
    roads = geo.STRtree([geo.LineString([p[:2] for p in strip]) for strip in strips])
    joins, routes = defaultdict(list), []
    for key, path in sorted(module['march_routes'].items()):
        a, b = key.split('|')
        if key in maritime or (a in keys) == (b in keys):
            continue
        if b not in keys:
            a, b, path = b, a, path[::-1]
        if provinces[a].get('region_pack') not in ('korea', 'ming'):
            raise ValueError(f'Unsupported new gateway {key}')
        line = geo.LineString(path)
        # Subtract the actual Frontier footprint instead of clipping to the
        # opposite shore. The two surveys can differ by a few hundredths.
        cut = geo.union_all(cells.geometries[cells.query(line, predicate='intersects')])
        parts = [ribbon(q, ends, stations) for q in geo.get_parts(line.difference(cut))
                 if q.geom_type == 'LineString' and q.length > TOL]
        existing = roads.geometries[roads.query(line, predicate='dwithin', distance=TOL)]
        extra = [geo.LineString([p[:2] for p in strip]) for strip in parts]
        if not extra or not geo.union_all([*existing, *extra]).buffer(TOL).covers(line):
            raise ValueError(f'Incomplete road at {key}')
        if geo.union_all(existing).buffer(TOL).intersection(geo.union_all(extra)).length > .1:
            raise ValueError(f'Duplicate approach at {key}')
        joins[a].extend(parts)
        routes.append(dict(id=key, province=a, points=path, land=cut, opposite=b))
    return dict(joins), routes


def bridges(routes, authored, rivers):
    existing = [geo.LineString(path) for row in authored['bridges'] for path in row['deck_paths']]
    deck_index = geo.STRtree(existing)
    result = []
    # Survey the whole crossing, including both banks. Yalu has two nearly
    # identical surveys, which need a single deck with both recorded hits.
    for group in spans.crossing_groups(routes, rivers):
        for span in group:
            road = span['road']
            hits = span['hits']
            if not hits or all(len(deck_index.query(p, predicate='dwithin', distance=TOL)) for p in hits):
                continue
            deck = span['deck']
            if len(deck_index.query(deck, predicate='dwithin', distance=2 * spans.CLEARANCE)):
                raise ValueError(f"Existing bridge overlaps {road['id']}")
            point = hits[len(hits)//2]
            pid = road['opposite'] if road['land'].covers(point) else road['province']
            (x0, y0), (x1, y1) = deck.coords[0], deck.coords[-1]
            result.append(dict(id=f"frontier_join:{road['id']}:{len(result)}", province=pid,
                               point=spans.rounded(point), lane_kind='intercity',
                               angle=round(math.atan2(y1-y0, x1-x0), 8),
                               width_map_units=spans.WIDTH, road_ids=[road['id']],
                               deck_paths=[np.array(deck.coords).round(6).tolist()],
                               river_ids=sorted(span['river_ids']),
                               crossings=sorted(spans.rounded(p) for p in hits)))
    extra = [geo.LineString(d['deck_paths'][0]) for d in result]
    for i, deck in enumerate(extra):
        if any(deck.distance(other) <= 2 * spans.CLEARANCE for other in extra[:i]):
            raise ValueError('Overlapping border bridges')
    return result


def waystations(module, terrain, provinces, survey, rivers, joins):
    # Some road hubs are far from the village that serves them. Place a
    # small shelter in the open wedges between spokes, clear of the track.
    roads = [geo.LineString(np.array(line)[:,:2]) for table in (terrain['road_paths'],joins)
             for strips in table.values() for line in strips]
    tracks = geo.STRtree(roads)
    waterways = geo.STRtree(
        [geo.LineString(r['points']).buffer(r['width_map_units']*.55) for r in rivers] +
        [geo.make_valid(geo.Polygon(q['rings'][0], q['rings'][1:])) for q in survey['lakes']])
    out = {}
    for pid, row in terrain['towns'].items():
        province = provinces[pid]
        point = np.array([province['x'],province['y']])
        if math.dist(row['site'][:2],point)<12.:continue
        pin = geo.Point(point)
        if len(tracks.query(pin,predicate='dwithin',distance=.025))<3:continue
        ground = geo.union_all([geo.Polygon(ring) for ring in module['polygons'][pid]])
        slots = []
        for step in range(32):
            a = step*math.pi/16.
            p = geo.Point(point+3.1*np.array([math.cos(a),math.sin(a)]))
            if not ground.contains(p) or p.distance(ground.boundary)<1.9:continue
            if len(waterways.query(p,predicate='dwithin',distance=2.)):continue
            radius = p.distance(roads[tracks.nearest(p)])
            if radius<1.38 or any(math.dist(tree[:2],p.coords[0])<2.1 for tree in row.get('grove',[])):continue
            slots.append((radius,a,p))
        chosen = []
        for _,a,p in sorted(slots,reverse=True):
            if all(p.distance(q)>3.4 for _,q in chosen):chosen.append((a,p))
            if len(chosen)==2:break
        if chosen:
            out[pid] = [[round(p.x,5),round(p.y,5),round(a,5)] for a,p in chosen]
    return out


def build(root):
    base = root / 'data/regions'
    def read(name):
        return json.loads((base / name).read_bytes())
    module = read('frontier/geometry.json')
    terrain = read('visual_scenery.json')['packs']['frontier']
    sources = {path: hashlib.sha256((base / path).read_bytes()).hexdigest() for path in SOURCES}
    if terrain['geometry_sha256'] != sources['frontier/geometry.json']:
        raise ValueError('Stale visual scenery')
    provinces = read('../scenarios/japan_1400/campaign_frontier.json')['provinces']
    joins, routes = approaches(module, terrain, provinces)
    rivers = spans.channels(read('frontier/water.json'))
    for region, name in [('korea', 'rivers.json'), ('ming', 'water.json')]:
        for i, river in enumerate(read(f'{region}/{name}')['rivers']):
            rivers.append(dict(id=f'{region}_river:{i:04}', points=river['points'],
                               width_map_units=river['width'], start_lake=True))
    decks = bridges(routes, read('frontier/bridges.json'), rivers)
    print(f'{len(routes)} crossings, {sum(map(len, joins.values()))} approaches, {len(decks)} bridges')
    stations = waystations(module, terrain, provinces, read('frontier/water.json'), rivers, joins)
    print(f'{len(stations)} isolated crossroads with wayside shelters')
    return dict(schema=1, sources=sources, roads=joins, bridges=decks, waystations=stations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output = args.output or args.root / 'data/regions' / OUTPUT
    payload = json.dumps(build(args.root), separators=(',', ':'), sort_keys=True, allow_nan=False)
    if args.check:
        if not output.exists() or output.read_text(encoding='utf-8').strip() != payload:
            raise SystemExit('Stale approaches. Run tools/prepare_frontier_joins.py.')
    else:
        output.write_bytes(payload.encode('utf-8'))

