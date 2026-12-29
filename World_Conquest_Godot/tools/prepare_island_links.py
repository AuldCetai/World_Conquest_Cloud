"""Close the retained island routes in the active East Asia survey.

Bake into the existing, hash-checked visual scenery package. No routing work
during play. A ferry follows the town road and quay on BOTH sides of the sea.
"""
import json
import math
from pathlib import Path

import numpy as np
import shapely as geo
from shapely.ops import substring

from prepare_japan_marches import road_graph, path
from japan_strait_paths import _water_path, _round_turns

BASE = Path('data/scenarios/japan_1400')
NEW_FERRIES = ((386, 387), (325, 341), (167, 500), (540, 545), (166, 656))
GATEWAYS = ((287, 6071), (685, 7235), (685, 7981))
EPS = .0005


def key(n):
    return f'JPN-{n:06d}'


def load(file):
    return json.loads(file.read_bytes())


def neighbours(province):
    return province.get('travel_neighbors', province['neighbors'])


def install_links(provinces, lengths):
    """Apply the additive campaign change, also safe on an already updated survey."""
    for index in (287, 685):
        district = provinces[key(index)]
        for other in district['neighbors']:
            if provinces[other].get('habitable') and other not in neighbours(district):
                district['travel_neighbors'].append(other)
    for left, right in NEW_FERRIES:
        a, b = key(left), key(right)
        for p, q in ((a, b), (b, a)):
            place = provinces[p]
            if q not in place['neighbors']:
                place['neighbors'].append(q)
            if 'travel_neighbors' in place and q not in place['travel_neighbors']:
                place['travel_neighbors'].append(q)
            place.setdefault('ferry_neighbors', {})[q] = lengths[a+'|'+b]


def approach(point, harbor, lines, ends, graph, towns, start):
    """Find a path on retained roads to a connector, including partial edges."""
    attach = harbor['connector'][0]
    routes = []
    if math.dist(point, attach) <= EPS:
        routes.append([point])
    else:
        for i in lines.query(geo.Point(attach), predicate='dwithin', distance=EPS):
            line = lines.geometries[i]
            station = line.project(geo.Point(attach))
            for node, offset in zip(ends[i], [0., line.length]):
                if node == start:
                    walk = [point]
                elif not node:
                    continue
                else:
                    walk = path(graph, towns, start, node)
                partial = list(substring(line, offset, station).coords)
                route = walk + partial[1:]
                if len(route) > 1 and geo.LineString(route).is_simple:
                    routes.append(route)
    if not routes:
        raise ValueError(f'No road approach at {start}')
    road = min(routes, key=lambda ln: sum(map(math.dist, ln, ln[1:])))
    road = [list(pt) for pt in road]
    return road + harbor['connector'][1:] + [harbor['point']]


def ferry(left, right, terrain, harbors, a, b):
    """Reuse the island visibility graph. Stay beyond the shore between the two quays."""
    frame = geo.LineString([left[-1], right[-1]]).envelope.buffer(42.)
    around = terrain.query(frame, predicate='intersects')
    local = geo.union_all(geo.intersection(terrain.geometries[around], frame))
    barrier = local.buffer(.2, quad_segs=4)
    offshore = local.buffer(1., quad_segs=5)
    geo.prepare(barrier)
    candidates = np.unique(geo.get_coordinates(offshore.simplify(.26)), axis=0)

    def buoy(pid):
        h = harbors[pid]
        normal = np.array([-math.sin(h['angle']), math.cos(h['angle'])])
        for distance in (3.8, 2.8, 1.8, 1.1, .7):
            end = h['point'] + normal * h['scale'] * distance
            if not barrier.covers(geo.Point(end)):
                return end
        raise ValueError(f'No embarkation point at {pid}')

    route = _water_path(buoy(a), buoy(b), candidates, barrier)
    if route is None:
        raise ValueError(f'No safe water between {a} and {b}')
    voyage = geo.LineString(_round_turns(route, barrier))
    water = np.round(voyage.coords, 6).tolist()
    route = left + water + right[::-1]
    if not geo.LineString(np.float32(route)).is_simple or barrier.intersects(geo.LineString(np.float32(water))):
        raise ValueError(f'Invalid ferry {a}, {b}')
    return route, round(voyage.length, 5)


def bake(root, world, packs):
    ps = world['provinces']
    roads = load(root/BASE/'roads.json')
    towns = load(root/BASE/'settlement_sites.json')
    points = {v['id']:v['point'] for v in roads['nodes'] if v['kind']=='town'}
    graph = road_graph(roads)
    paths = {}
    saved = load(root/BASE/'map.json')['provinces']
    for p in sorted(towns):
        for q in sorted(neighbours(ps[p])):
            if q <= p or q not in towns or q in saved[p]['neighbors'] or q in ps[p].get('ferry_neighbors', {}):
                continue
            paths[p+'|'+q] = path(graph, towns, p, q)

    ports = {h['province']: h for h in load(root/BASE/'harbors.json')['harbors']}
    lines = geo.STRtree([geo.LineString(e['points']) for e in roads['edges']])
    ends = [(e['from'], e['to']) for e in roads['edges']]
    polygons = load(root/BASE/'polygons_current.json')['polygons']
    for name in ('ryukyu', 'frontier'):
        pack = packs[name]
        polygons.update(pack['polygons'])
        ports.update({h['province']:h for h in pack['harbors']})
    terrain = geo.STRtree([geo.Polygon(r).buffer(0) for rings in polygons.values() for r in rings if len(r) >= 3])

    lengths = {}
    approaches = {}
    for first, last in NEW_FERRIES + GATEWAYS:
        a, b = key(first), key(last)
        for p in (a, b):
            if p in points:
                network, nodes, anchor = lines, ends, points[p]
            else:
                anchor = [ps[p]['x'], ps[p]['y']]
                strips = packs[ps[p]['region_pack']]['road_paths'].get(p, [])
                network = geo.STRtree([geo.LineString([s[:2] for s in strip]) for strip in strips])
                nodes = [[p if math.dist(anchor, pt[:2]) < EPS else None for pt in (strip[0],strip[-1])] for strip in strips]
            approaches[p] = approach(anchor, ports[p], network, nodes, graph, towns, p)
        paths[a+'|'+b], lengths[a+'|'+b] = ferry(approaches[a], approaches[b], terrain, ports, a, b)
    return {'island_marches': paths, 'ferry_approaches': sorted(p for p in approaches if not ports[p].get('public_road'))}, lengths

