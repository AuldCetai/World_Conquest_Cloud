"""Offline province roads, coastal lots and landings for the Southern campaign.

No timetable or dependency on frame-time queries. March geometry is ordered by
lexicographic ID and every visible strip is cut from the same centerline.
Requires Shapely 2.1 (constrained triangulation) and NumPy.
"""
from collections import defaultdict
import heapq
import json
import math
from pathlib import Path
import zlib

import numpy as np
import shapely as g
from shapely.ops import clip_by_rect, nearest_points, substring
from prepare_japan_harbors import choose_site, port_bounds

ROOT = Path(__file__).resolve().parents[1]
EPS = .001
P, L = g.Point, g.LineString
DIST = math.dist


def _xy(p):
    return p['x'], p['y']


def _main(cell, point):
    parts = [q for q in g.get_parts(cell) if q.geom_type == 'Polygon' and not q.is_empty]
    return min(parts, key=lambda q: q.distance(P(point)))


def _path(points):
    """Stable float coordinates; tiny edges collapse in Godot's float vectors."""
    result = []
    for p in points:
        q = [round(float(x), 6) for x in p[:2]]
        if not result or DIST(q, result[-1]) >= EPS:
            result.append(q)
    if len(result) > 1:
        result[-1] = [round(float(x), 6) for x in points[-1][:2]]
    return result


def _ribbon(points):
    xy = np.array(points, float)
    vectors = np.diff(xy, axis=0)
    lengths = np.linalg.norm(vectors, axis=1)
    if not len(lengths) or min(lengths) < EPS * .75:
        raise ValueError(f'Collapsed street at {xy[0]}')
    normals = np.column_stack((-vectors[:, 1], vectors[:, 0])) / lengths[:, None]
    left = np.vstack([normals[0], normals])
    right = np.vstack([normals, normals[-1]])
    shifts = (left + right) / (1 + (left * right).sum(1)).clip(.65)[:, None]
    return np.column_stack((xy, shifts, np.r_[0., lengths.cumsum()])).round(6).tolist()


def _ease(path, area):
    """Trim sharp corners only if every chord of the rounded bend is safe."""
    if len(path) < 3:
        return path
    p = np.array(path)
    out = [p[0]]
    t = np.linspace(0., 1., 6)[:, None]
    for a, corner, b in zip(p, p[1:], p[2:]):
        left, right = a - corner, b - corner
        before, after = np.linalg.norm(left), np.linalg.norm(right)
        radius = min(14., .44 * before, .44 * after)
        if radius < .02:
            out.append(corner)
            continue
        for frac in [1., .42, .12]:
            curve = corner + radius * frac * ((1-t)**2*left/before + t**2*right/after)
            if area.covers(L(curve)):
                out.extend(curve)
                break
        else:
            out.append(corner)
    out.append(p[-1])
    return _path(out)


def _channel(area, start, end):
    """Navigate a concave peninsula or narrow channel using triangle portals."""
    if area.covers(L([start, end])):
        return [start, end]
    a, b = P(start), P(end)
    part = next((p for p in g.get_parts(area) if p.geom_type == 'Polygon'
                 and p.covers(a) and p.covers(b)), None)
    if part is None:
        return None
    triangles = g.get_parts(g.constrained_delaunay_triangles(part))
    si, ei = np.flatnonzero(g.covers(triangles, a)), np.flatnonzero(g.covers(triangles, b))
    if not len(si) or not len(ei):
        return None
    first, last = int(si[0]), int(ei[0])
    graph, free = defaultdict(dict), {}
    # Pair vertices exactly: triangulation never inserts duplicate boundary gates.
    for i, coords in enumerate(g.get_coordinates(triangles).reshape(-1, 4, 2).tolist()):
        for p, q in zip(coords, coords[1:]):
            key = tuple(p+q if p < q else q+p)
            other = free.pop(key, None)
            if other is None:
                free[key] = i
            else:
                graph[i][other] = graph[other][i] = ((p[0]+q[0])*.5, (p[1]+q[1])*.5)
    queue = [(DIST(start, end), 0., first, start)]
    costs, via = {first: 0.}, {}
    while queue:
        _, length, here, pt = heapq.heappop(queue)
        if here == last:
            break
        if length > costs[here]:
            continue
        for near, gate in graph[here].items():
            value = length + DIST(pt, gate)
            if value < costs.get(near, math.inf):
                via[near] = here
                costs[near] = value
                heapq.heappush(queue, (value+DIST(gate, end), value, near, gate))
    if last not in via:
        return None
    portals = [end]
    while last != first:
        portals.append(graph[last][via[last]])
        last = via[last]
    portals.append(start)
    portals.reverse()
    g.prepare(part)
    # Skip as many portals as possible; huge coastal triangulations are common.
    route, i = [start], 0
    while i < len(portals)-1:
        left, right = i+1, len(portals)-1
        if part.covers(L([portals[i], portals[right]])):
            left = right
        else:
            while left+1 < right:
                mid = (left+right)//2
                if part.covers(L([portals[i], portals[mid]])):
                    left = mid
                else:
                    right = mid
        route.append(portals[left])
        i = left
    return _ease(route, part)


def _gate(a, b, start, end):
    shared = g.line_merge(a.boundary.intersection(b.boundary))
    if shared.length <= .02:
        return None
    center = P((np.array(start)+end)*.5)
    # Keep narrow contacts, but avoid the very tips of shared segments.
    direct = L([start, end])
    line = min(g.get_parts(shared),
               key=lambda line: (line.distance(direct), line.distance(center), -line.length))
    x, y = nearest_points(line, direct)
    d = line.project(x)
    inset = min(1.7, line.length*.23)
    return tuple(line.interpolate(max(inset, min(line.length-inset, d))).coords[0])


def _trace(start, gate, end, land_a, land_b):
    """Join both halves using a shared tangent and one shared gate station."""
    a, mid, b = np.array(start), np.array(gate), np.array(end)
    if min(DIST(a, mid), DIST(b, mid)) < .01:
        raise ValueError('Settlement is on its boundary')
    direction = (b-a) / DIST(a, b)
    normal = np.array([-direction[1], direction[0]])
    phase = 1 if int(sum(mid)*17) % 2 else -1
    t = np.linspace(0., 1., 9)[:, None]
    def half(origin, sign, polygon):
        length = DIST(origin, mid)
        for bend, handle in ((.13, .32), (-.08, .27), (.03, .14)):
            c = origin + (mid-origin)*.31 + normal*min(8., length*abs(bend))*sign*phase*np.sign(bend)
            k = mid - sign*direction*min(26., length*handle)
            path = ((1-t)**3*origin + 3*(1-t)**2*t*c + 3*(1-t)*t**2*k + t**3*mid)
            line = L(path)
            if polygon.covers(line) and line.is_simple:
                return _path(path)
        path = _channel(polygon, origin, mid)
        if not path:
            raise ValueError(f'No dry corridor from {origin} to {mid}')
        return _path(path)
    left, right = half(a, 1, land_a), half(b, -1, land_b)
    path = left + right[-2::-1]
    if not L(path).is_simple:
        raise ValueError(f'Self-crossing gateway at {gate}')
    return path, len(left)-1


class _Groups:
    def __init__(self, ids):
        self.parents = {i: i for i in ids}
    def find(self, i):
        while self.parents[i] != i:
            self.parents[i] = self.parents[self.parents[i]]
            i = self.parents[i]
        return i
    def merge(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        self.parents[max(a, b)] = min(a, b)
        return True


def _spokes(ids, contacts, ps):
    """Short national trees, a regional tree and sparse local alternatives."""
    domestic, regional = _Groups(ids), _Groups(ids)
    selected, adjacency = set(), defaultdict(set)
    def add(a, b):
        selected.add((a, b))
        adjacency[a].add(b)
        adjacency[b].add(a)
        regional.merge(a, b)
    for _, a, b in contacts:
        if ps[a].get('owner') == ps[b].get('owner') != 'Neutral' and domestic.merge(a, b):
            add(a, b)
    for _, a, b in contacts:
        if regional.find(a) != regional.find(b):
            add(a, b)
    for _, a, b in contacts:
        if (min(len(adjacency[a]), len(adjacency[b])) < 2 or
                not adjacency[a].intersection(adjacency[b])):
            add(a, b)
    return selected


def _link(ps, module, a, b, path, ferry=False):
    if b < a:
        a, b, path = b, a, path[::-1]
    key = a+'|'+b
    if key in module['march_routes']:
        raise ValueError('Duplicate route '+key)
    if DIST(path[0], _xy(ps[a])) > EPS or DIST(path[-1], _xy(ps[b])) > EPS:
        raise ValueError('Displaced approach '+key)
    module['march_routes'][key] = path
    if ferry:
        module['ferries'].append([a, b])
    for u, v in [(a, b), (b, a)]:
        row = ps[u]
        row.setdefault('travel_neighbors', list(row.get('neighbors', [])))
        for field in ('neighbors', 'travel_neighbors'):
            if v not in row.setdefault(field, []):
                row[field].append(v)
        if ferry:
            row.setdefault('ferry_neighbors', {})[v] = round(L(path).length, 5)


def _old_districts(root, ps):
    for pack in ('frontier', 'ming'):
        path = root/'data/regions'/pack/'geometry.json'
        if not path.exists():
            continue
        source = json.loads(path.read_bytes())
        for k, rings in source['polygons'].items():
            if k not in ps or ps[k].get('water') or ps[k].get('impassable'):
                continue
            center = P(_xy(ps[k]))
            for ring in rings:
                face = g.Polygon(ring)
                if not face.is_valid:
                    face = face.buffer(0)
                if face.covers(center):
                    yield k, _main(face, _xy(ps[k]))
                    break


def _contacts(ps, districts, ids, old, sea):
    """Find real, connected boundaries, ignoring detached pieces and point contacts."""
    local, gateways, gates = [], [], {}
    tree = g.STRtree(list(districts.values()))
    order = list(districts)
    for i, j in tree.query([districts[k] for k in ids], predicate='dwithin', distance=.05).T:
        a, b = ids[i], order[j]
        if b not in old and a >= b:
            continue
        pa, pb = _xy(ps[a]), _xy(ps[b])
        gate = _gate(districts[a], districts[b], pa, pb)
        if gate is None and b in old:
            # ISG2 shore coordinates are 32-bit; old regional borders retain
            # their decimal originals. Reconcile only long, parallel seams.
            band = districts[b].boundary.buffer(.0012, quad_segs=1)
            seam = g.line_merge(districts[a].boundary.intersection(band))
            if seam.length < 1.:
                continue
            best = max(g.get_parts(seam), key=lambda q:q.length)
            edge = best.interpolate(.5, normalized=True)
            opposite = nearest_points(edge, districts[b].boundary)[1]
            gate = ((edge.x+opposite.x)*.5, (edge.y+opposite.y)*.5)
            if sea.covers(P(gate)):
                continue
        if gate is None:
            continue
        gates[a, b] = gate
        cost = DIST(pa, gate) + DIST(pb, gate)
        if b in old:
            gateways.append((cost, a, b))
        else:
            local.append((cost, a, b))
    selected = _spokes(ids, sorted(local), ps)
    # Avoid a dense fan of parallel tracks at interfaces. Keep one connection
    # per distinct contact area plus occasional additional mountain passes.
    previous = defaultdict(list)
    for cost, a, b in sorted(gateways):
        chart = ps[b].get('frontier_chart', ps[b].get('region_pack'))
        if all(DIST(gates[a, b], prior)>200 for prior in previous[chart]):
            previous[chart].append(gates[a, b])
            selected.add((a, b))
    return [(a, b, gates[a, b]) for a, b in sorted(selected)]

def _water(root):
    packed = (root/'data/regions/seaways/water_geometry.json.z').read_bytes()
    shapes = json.loads(zlib.decompress(packed))
    sea = max(g.get_parts(g.union_all(g.from_wkb(list(shapes.values())))), key=lambda p:p.area)
    g.prepare(sea)
    return sea


class _Coast:
    """Only real open coast is eligible; neither survey cuts nor lakes count."""
    def __init__(self, sea, cells):
        self.real = g.coverage_union_all(list(cells.values()))
        g.prepare(self.real)
        self.sea = sea
        self.land = sea.envelope.buffer(5).difference(sea)
        g.prepare(self.land)
        self.wet = self.street = g.STRtree([])
        self.book = defaultdict(list)
        chunks = []
        bounds = sea.envelope.boundary
        for line in g.get_parts(sea.boundary):
            xy = g.get_coordinates(line)
            for i in range(0,len(xy)-1,48):
                section = L(xy[i:i+49])
                if section.distance(bounds) < .02:
                    section = section.difference(bounds.buffer(.02))
                if not section.is_empty:
                    chunks.append(section)
        self.chunks = g.STRtree(chunks)
        self.lakes = g.Polygon()

    def site(self, k, cell, seat):
        parts = self.chunks.geometries[self.chunks.query(cell, predicate='dwithin', distance=1.1)]
        if not len(parts):
            return None
        coast = g.line_merge(cell.boundary.intersection(g.union_all(parts).buffer(1.1,quad_segs=2)))
        if coast.length < .5:
            return None
        x, y, u, v = cell.bounds
        nearby = [q for i in range(math.floor((x-8)/64),math.floor((u+8)/64)+1)
                  for j in range(math.floor((y-8)/64),math.floor((v+8)/64)+1) for q in self.book[i,j]]
        # The visual survey and the sea-navigation surface differ slightly.
        # Require a full-size lot on dry land and a berth clear of both shores.
        current = self.real if self.real.covers(P(seat)) else self.land
        for attempt in range(2):
            try:
                row = choose_site(k, P(seat), cell, coast, current, self.wet,
                                  self.street, self.lakes, nearby.copy())
            except ValueError:
                break
            berth, yard = port_bounds(row)
            if self.sea.covers(berth) and self.real.disjoint(berth) and cell.covers(yard):
                self.book[tuple(math.floor(z/64) for z in row["point"])].append(berth.buffer(.15))
                return row
            box = (x-8, y-8, u+8, v+8)
            current = g.union_all([clip_by_rect(p, *box).buffer(0) for p in (self.real,self.land)])
            g.prepare(current)
        if self.real.covers(P(seat)):
            return self._narrow(k, cell, seat, coast, nearby)
        return None

    def _narrow(self, k, cell, seat, coast, nearby):
        # A steep cove may have just a few units of usable frontage. Rotate a
        # small floating jetty into open water instead of cutting through land.
        for segment in g.get_parts(coast):
            if segment.length < .35:
                continue
            for t in np.linspace(.5*segment.length,.18,12).tolist()+np.linspace(.52*segment.length,segment.length-.18,12).tolist():
                if not (.17 < t < segment.length-.17):
                    continue
                shore = np.array([segment.interpolate(s).coords[0] for s in np.linspace(t-.08,t+.08,17)])
                point = shore[8]
                tangent = shore[-1]-shore[0]
                angle = math.atan2(tangent[1],tangent[0])
                if self.real.covers(P(point + np.array([-tangent[1],tangent[0]])*.5)):
                    angle += math.pi
                    shore = shore[::-1]
                for delta in [0.,.20,-.20,.42,-.42]:
                    for scale in [.68,.45,.30,.21,.15,.1]:
                        row = dict(province=k, scale=scale, point=point.round(6).tolist(), narrow=True,
                                   shoreline=shore.round(6).tolist(), angle=round(angle+delta,8), spans=[])
                        berth,yard = port_bounds(row)
                        if not self.real.disjoint(berth) or not cell.covers(yard):
                            continue
                        # The navigation mask is coarser than the rendered land.
                        # Require the seaward part to reach fully into navigable water.
                        end = point + _seaward(row)*scale*4.4
                        if not self.sea.covers(P(end)) or any(q.intersects(berth) for q in nearby):
                            continue
                        path = _channel(cell, seat, tuple(point-_seaward(row)*scale*.6))
                        if path:
                            row['connector'] = _path(path)
                            self.book[tuple(math.floor(z/64) for z in point)].append(berth.buffer(.15))
                            return row
        return None


def _seaward(row):
    angle = row['angle']
    return np.array([-math.sin(angle), math.cos(angle)])


def _waterline(sea, start, end):
    """Choose a sheltered crossing where possible; detour around headlands."""
    a, b = np.array(start), np.array(end)
    d = DIST(a, b)
    if d < .05:
        return None
    t = np.linspace(0, 1, 21)[:, None]
    normal = np.array([a[1]-b[1], b[0]-a[0]]) / d
    for bow in [.085, -.065, .027, 0.]:
        walk = a + t*(b-a) + np.sin(t*math.pi)*normal*min(d,1100.)*bow
        if sea.covers(L(walk)):
            return _path(walk)
    for pad in [max(15., d*.18), max(75., d*.62), max(380.,d*1.6)]:
        area = clip_by_rect(sea, *(np.minimum(a,b)-pad), *(np.maximum(a,b)+pad))
        if not area.is_valid:
            area = area.buffer(0)
        path = _channel(area, tuple(a), tuple(b))
        if path and sea.covers(L(path)) and L(path).is_simple:
            return _path(path)
    return None


def _landings(ids, old, ps, districts, sea, root, cells):
    coast = _Coast(sea, cells)
    sites = {}
    for k in ids:
        site = coast.site(k, districts[k], _xy(ps[k]))
        if site:
            sites[k] = site
    # Retain existing quays. On the Chukchi shore an unbuilt beach landing
    # still allows the narrow passage, rather than a detour via Kamchatka.
    prior = json.loads((root/'data/regions/visual_scenery.json').read_bytes())['packs']
    # Kinmen faces the Min coast. Use its local ferry before distant straits.
    for row in prior['ming']['harbors']:
        k = row['province']
        if k in old and ps[k].get('owner')=='JM15' and row.get('connector'):
            if sea.covers(P(np.array(row['point']) + _seaward(row)*row['scale']*1.12)):
                sites[k] = row
    for row in prior['frontier']['harbors']:
        k = row['province']
        if k in old and ps[k].get('frontier_chart') in ('philippines', 'vietnam', 'north'):
            if sea.covers(P(np.array(row['point']) + _seaward(row)*row['scale'])):
                sites[k] = row
    for k in sorted(old):
        if k not in sites and ps[k].get('frontier_chart')=='north' and ps[k]['x']>5650:
            row = coast.site(k, districts[k], _xy(ps[k]))
            if row:
                row['unbuilt_landing'] = True
                sites[k] = row
    return sites


def _ferry_links(ps, districts, sites, sea, groups, old, module, mask):
    """Kruskal across land components, with extra Sulu and Arctic landings."""
    keys = sorted(sites)
    points = np.array([sites[k]['point'] for k in keys])
    labels = np.array([groups.find(k) for k in keys])
    candidates, special = [], defaultdict(list)
    for i, a in enumerate(keys):
        if a in old:
            continue
        distances = np.linalg.norm(points-points[i], axis=1)
        near = np.flatnonzero(labels != labels[i])
        if not len(near):
            continue
        order = near[np.argsort(distances[near], kind='stable')]
        # One close port per neighbouring component, plus fallback approaches.
        counts = defaultdict(int)
        for j in order[:100]:
            b = keys[j]
            if b not in old and b < a:
                continue
            if counts[labels[j]] >= 3:
                continue
            counts[labels[j]] += 1
            candidates.append((float(distances[j]), a, b))
        for j in order[:32]:
            b = keys[j]
            if b not in old:
                continue
            kind = ps[b].get('landing_network',ps[b].get('owner'))
            if kind in ('PSUL', 'PPAL') and distances[j]<500:
                special[kind].append((float(distances[j]),a,b))
            if ps[b].get('frontier_chart')=='north' and ps[b]['x']>8000 and distances[j]<900:
                special['bering'].append((float(distances[j]),a,b))
    drawn, touched = set(), set()
    def landing(k):
        row = sites[k]
        head, coast = row['connector'][0], row['point']
        seat = _xy(ps[k])
        prefix = []
        if DIST(seat,head)>EPS:
            reach = _channel(districts[k].buffer(.03),seat,head)
            if not reach:
                return None
            prefix = reach[:-1]
        return _path(prefix + row['connector'] + [coast])
    def connect_pair(entry):
        distance, a, b = entry
        if (a,b) in drawn:
            return False
        ramps = [landing(k) for k in (a,b)]
        if any(not p for p in ramps):
            return False
        legs = [np.array(sites[k]['point']) + _seaward(sites[k])*sites[k]['scale']*1.12 for k in (a,b)]
        if not all(sea.covers(P(pt)) for pt in legs):
            return False
        water = _waterline(sea, *legs)
        if not water:
            return False
        route = _path(ramps[0]+water+ramps[1][::-1])
        if not L(route).is_simple or L(water).length > max(190., 2.6*distance):
            return False
        _link(ps,module,a,b,route,True)
        groups.merge(a,b)
        drawn.add((a,b))
        for k,ramp in zip((a,b),ramps):
            if k not in touched and (k not in old or sites[k].get('unbuilt_landing')):
                sites[k]['public_road'] = True
                module['road_joins' if k in old else 'road_paths'].setdefault(k,[]).append(_ribbon(ramp))
                _bridges(module, mask, ramp, k, k, len(ramp)-1)
            touched.add(k)
        return True
    for kind in sorted(special):
        for entry in sorted(special[kind])[:15]:
            if connect_pair(entry):
                break
    for entry in sorted(candidates):
        _, a, b = entry
        if groups.find(a) != groups.find(b):
            connect_pair(entry)
    # Clusters with many very close ports may not see other islands in their
    # hundred nearest neighbours. Resolve these by the shortest external edge.
    while len({groups.find(k) for k in keys})>1:
        labels = np.array([groups.find(k) for k in keys])
        near = []
        for i,a in enumerate(keys):
            if a in old:continue
            distances = np.linalg.norm(points-points[i], axis=1)
            distances[labels==labels[i]]=math.inf
            for j in np.argsort(distances,kind='stable')[:5]:
                if np.isfinite(distances[j]):
                    near.append((distances[j], a, keys[j]))
        if not any(connect_pair(edge) for edge in sorted(near)):
            raise ValueError(f'No navigable approach for {sorted(set(labels))[:8]}')
    return touched


def _bridges(module, mask, path, a, b, joint):
    """Bridge the painted channel/bank intervals, including both abutments."""
    if mask is None:
        return
    line = L(path)
    if not mask.intersects(line):
        return
    pieces = []
    for part in g.get_parts(line.intersection(mask)):
        if part.geom_type != 'LineString' or part.length<.05:
            continue
        lo, hi = sorted(line.project(P(p)) for p in [part.coords[0],part.coords[-1]])
        pieces.append((lo,hi))
    merged = []
    for lo,hi in sorted(pieces):
        if merged and lo-merged[-1][1] < 1.15:
            merged[-1][1] = max(merged[-1][1],hi)
        else:
            merged.append([lo,hi])
    for lo,hi in merged:
        deck = substring(line, max(0.,lo-.28),min(line.length,hi+.28))
        pt = line.interpolate((lo+hi)*.5)
        pid = a if (lo+hi)*.5 <= L(path[:joint+1]).length else b
        xy = _path(list(deck.coords))
        module['bridges'].append(dict(id='southern_span:%05d'%len(module['bridges']),
            province=pid, point=[round(pt.x,6),round(pt.y,6)], lane_kind='intercity',
            width_map_units=.53, deck_paths=[xy], angle=round(math.atan2(
                xy[-1][1]-xy[0][1],xy[-1][0]-xy[0][0]),8)))


def connect(provinces, cells, module, campaign, root=None):
    """Build the complete regional survey in place from final settlement sites."""
    root = Path(root or ROOT)
    from bake_island_hydro import water_mask
    mask = water_mask(root/'data/regions/bluewater/island_hydro.bin')
    sea = _water(root)
    ids = sorted(cells)
    old = dict(_old_districts(root, provinces))
    districts = {k:_main(cells[k], _xy(provinces[k])) for k in ids}
    districts.update(old)
    groups = _Groups(districts)
    if not old:
        raise ValueError('Missing previous land surveys')
    for k in old:
        groups.merge(k, next(iter(old)))
    module.update(march_routes={}, road_paths={}, road_joins={}, bridges=[], ferries=[], harbors=[])
    contacts = _contacts(provinces, districts, ids, old, sea)
    areas = {k: districts[k].buffer(.0012, quad_segs=1) for k in {v for a,b,q in contacts for v in (a,b)}}
    for area in areas.values():
        g.prepare(area)
    for a,b,gate in contacts:
        path, joint = _trace(_xy(provinces[a]),gate,_xy(provinces[b]),areas[a],areas[b])
        _link(provinces,module,a,b,path)
        groups.merge(a,b)
        edge = _ribbon(path)
        for k,strip in [(a,edge[:joint+1]),(b,edge[joint:])]:
            module['road_joins' if k in old else 'road_paths'].setdefault(k,[]).append(strip)
        _bridges(module,mask,path,a,b,joint)
    print(f'Southern roads {len(contacts)} including {sum(b in old for a,b,q in contacts)} inherited borders',flush=True)
    sites = _landings(ids,old,provinces,districts,sea,root,cells)
    print('Southern coastal berths',sum(k not in old for k in sites),flush=True)
    _ferry_links(provinces,districts,sites,sea,groups,old,module,mask)
    module['harbors'] = [sites[k] for k in ids if k in sites]
    # Privately built quays receive their own short footbridges when occupied.
    for site in module['harbors']:
        if not site.get('public_road'):
            lane = L(site['connector'])
            if mask.intersects(lane):
                spans = []
                for item in g.get_parts(lane.intersection(mask)):
                    if item.geom_type == 'LineString' and item.length > .05:
                        lo,hi = sorted(lane.project(P(p)) for p in (item.coords[0],item.coords[-1]))
                        deck = substring(lane,max(0.,lo-.17),min(lane.length,hi+.17))
                        spans.append(_path(list(deck.coords)))
                site['spans'] = spans
    if len({groups.find(k) for k in districts}) != 1:
        missing=[k for k in ids if groups.find(k)!=groups.find(next(iter(old)))]
        raise ValueError(f'Isolated settlements without landing: {missing[:8]}')
    for k in ids:
        provinces[k]['travel_neighbors'].sort()
        provinces[k]['neighbors'].sort()
    print('Southern ferries',len(module['ferries']),'bridges',len(module['bridges']),flush=True)
    return module

