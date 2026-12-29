"""Current-format regional rebuild: deterministic constrained cells + visual finishing.

This never invokes the frozen v264 density compiler. Work in a staged project
root, review the report, and publish its explicit changed-file list together.
"""
import argparse
from collections import Counter, defaultdict
import copy
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
import shapely as g
from shapely.ops import split

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = Path('data/scenarios/japan_1400/campaign_frontier.json')
GRID = .0001


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=True, separators=(',', ':'))+'\n', encoding='utf-8')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parts(shape):
    return [p for p in g.get_parts(shape) if p.geom_type == 'Polygon' and p.area > 1e-6]


def polygon(rings):
    return g.set_precision(g.union_all([part for r in rings for part in parts(g.make_valid(g.Polygon(r)))]), GRID)


def rings(shape):
    if any(p.interiors for p in parts(shape)):
        raise ValueError('A renderer fill cannot silently discard holes')
    return [np.asarray(p.exterior.coords)[:-1].round(4).tolist() for p in parts(shape)]


def triangle_vertices(shape):
    triangles = g.constrained_delaunay_triangles(shape)
    if abs(triangles.area-shape.area) > .05:
        raise ValueError('Triangulation does not cover its province')
    return g.get_coordinates(triangles).reshape(-1, 4, 2)[:, :3].reshape(-1, 2).round(4).tolist()


def apportion(total, weights):
    weights = np.asarray(weights, float)
    if total < 0 or weights.sum() <= 0:
        raise ValueError('Invalid apportionment')
    exact = total*weights/weights.sum()
    result = np.floor(exact).astype(int)
    for i in np.argsort(-(exact-result), kind='stable')[:total-int(result.sum())]:
        result[i] += 1
    return result.tolist()


def river_basins(domain, rivers, target):
    basins = parts(domain)
    used = []
    for name, line in sorted(rivers, key=lambda row: -row[1].intersection(domain).length):
        proposed = []
        changed = False
        for basin in basins:
            if not line.intersects(basin):
                proposed.append(basin)
                continue
            pieces = parts(split(basin, line))
            if len(pieces) > 1 and min(p.area for p in pieces) >= domain.area/target*.65:
                proposed.extend(pieces)
                changed = True
            else:
                proposed.append(basin)
        if changed and len(proposed) <= max(2, target//5):
            basins = proposed
            used.append(name)
    return basins, used


def tessellate(domain, count, anchors, seed):
    """Relax complete cells, not a recursive grid split. Keep important seats."""
    if count == 1:
        return [domain]
    rng = np.random.default_rng(seed)
    bounds = domain.bounds
    candidates = rng.uniform(bounds[:2], bounds[2:], (max(1500, count*100), 2))
    candidates = candidates[g.contains_xy(domain, candidates[:, 0], candidates[:, 1])]
    fixed = [np.asarray(a, float) for a in anchors if domain.covers(g.Point(a))]
    if len(fixed) > count:
        raise ValueError('Requested count cannot preserve fixed seats')
    points = list(fixed)
    if not points:
        points.append(np.asarray(domain.representative_point().coords[0]))
    while len(points) < count:
        distance = np.min(np.sum((candidates[:, None]-np.asarray(points)[None, :])**2, axis=2), axis=1)
        points.append(candidates[int(np.argmax(distance))])
    points = np.asarray(points)
    cells = []
    for iteration in range(10):
        chart = g.voronoi_polygons(g.MultiPoint(points), extend_to=domain.envelope.buffer(1), ordered=True)
        cells = [g.intersection(g.set_precision(cell, GRID), domain) for cell in g.get_parts(chart)]
        if len(cells) != count or any(len(parts(cell)) != 1 for cell in cells):
            raise ValueError('Disconnected Voronoi catchment; choose a different seed or basin')
        if iteration < 9:
            for i, cell in enumerate(cells):
                if i < len(fixed): continue
                centroid = cell.centroid
                points[i] = centroid.coords[0] if cell.covers(centroid) else cell.representative_point().coords[0]
    if min(cell.area for cell in cells) < domain.area/count*.18:
        raise ValueError('Microprovince rejected')
    return cells


def node_borders(cells):
    """Existing lattice-safe ledger builder, scoped to a local neighborhood."""
    from regional_density_rebuild import boundaries
    return boundaries(cells)


def naturalize(cells, selected, domain, amplitude=3.0):
    """Warp one noded shared network, including both sides of national borders.

    Compact support keeps the outer working-ring boundary unchanged. A smooth
    low-amplitude field cannot independently pull apart shared vertices.
    """
    support = domain.buffer(45)
    local = {pid: shape for pid, shape in cells.items() if not shape.disjoint(support)}
    network = g.union_all([shape.boundary for shape in local.values()], grid_size=GRID)
    def warp(points):
        xy = np.asarray(points, float)
        distance = g.distance(g.points(xy), domain)
        t = np.clip(distance/45, 0, 1)
        fade = 1-t*t*(3-2*t)
        x, y = xy.T
        delta = np.column_stack(((np.sin(y/31)+.45*np.sin((x+y)/17+1.23))/1.45,
                                 (np.sin(x/37)+.35*np.sin((x-y)/19+.72))/1.35))
        return np.round(xy+amplitude*fade[:, None]*delta, 4)
    lines = []
    for line in g.get_parts(network):
        if line.geom_type != 'LineString': continue
        points = []
        coordinates = list(line.coords)
        for a, b in zip(coordinates, coordinates[1:]):
            n = max(1, math.ceil(math.dist(a, b)/7))
            points.extend(np.linspace(a, b, n+1)[:-1])
        points.append(coordinates[-1])
        lines.append(g.LineString(warp(points)))
    faces = parts(g.polygonize(g.get_parts(g.union_all(lines, grid_size=GRID))))
    tree = g.STRtree(faces)
    result = {}
    for pid, shape in local.items():
        point = g.Point(warp([shape.representative_point().coords[0]])[0])
        hits = tree.query(point, predicate='within')
        if len(hits) != 1:
            raise ValueError(f'Naturalized face ambiguity {pid}: {len(hits)}')
        result[pid] = faces[int(hits[0])]
    if len({s.wkb for s in result.values()}) != len(local):
        raise ValueError('Naturalization merged provinces')
    old_union = g.union_all(list(local.values()))
    new_union = g.union_all(list(result.values()))
    if old_union.symmetric_difference(new_union).area > .2:
        raise ValueError('Naturalization moved the outer working boundary')
    changed = {pid for pid in local if not local[pid].equals(result[pid])}
    if any(len(parts(result[pid])) != 1 or result[pid].area < local[pid].area*.65 for pid in selected):
        raise ValueError('Naturalization produced a disconnected or tiny province')
    return result, changed


def centre(shape):
    circle = g.maximum_inscribed_circle(shape, tolerance=1)
    return tuple(np.round(circle.coords[0], 4))


def identities(old, new_shapes, provinces, anchors, next_id):
    assigned = {}
    remaining = set(range(len(new_shapes)))
    for pid in sorted(anchors & set(old)):
        point = g.Point(provinces[pid]['x'], provinces[pid]['y'])
        hits = [i for i in remaining if new_shapes[i].covers(point)]
        if not hits: raise ValueError(f'Anchor not preserved: {pid}')
        choice = max(hits, key=lambda i: old[pid].intersection(new_shapes[i]).area)
        assigned[pid] = choice; remaining.remove(choice)
    pairs = sorted((old[pid].intersection(new_shapes[i]).area, pid, i)
                   for pid in old if pid not in assigned for i in remaining)
    for overlap, pid, i in reversed(pairs):
        if pid not in assigned and i in remaining:
            assigned[pid] = i; remaining.remove(i)
    if len(set(old)-set(assigned)):
        raise ValueError('An existing ID would be lost')
    for i in sorted(remaining):
        assigned[f'JPN-{next_id:06d}'] = i
        next_id += 1
    return {pid: new_shapes[i] for pid, i in assigned.items()}, next_id


def redistribute(old, fresh, provinces, anchors, used_names):
    ids = sorted(fresh)
    overlap = {pid: np.asarray([old[pid].intersection(fresh[k]).area for k in ids]) for pid in old}
    result = {}
    for j, pid in enumerate(ids):
        source = max(old, key=lambda k: (overlap[k][j], k))
        p = copy.deepcopy(provinces[pid] if pid in old else provinces[source])
        p.update(id=pid, neighbors=[], travel_neighbors=[], urban=0, rural=0, development={}, buildings={}, island_survey={})
        for key in ['ferry_neighbors', 'sea_id', 'area', 'area_name', 'area_color']:
            p.pop(key, None)
        if pid not in old:
            base = provinces[source]['name']
            labels = ['Upper '+base, 'Lower '+base, 'East '+base, 'West '+base, base+' Hills', base+' Valley']
            p['name'] = next((name for name in labels if name not in used_names), base+' Uplands')
            if p['name'] in used_names:raise ValueError('Duplicate geographic display name')
            used_names.add(p['name'])
        point = (provinces[pid]['x'], provinces[pid]['y']) if pid in anchors else centre(fresh[pid])
        if not fresh[pid].covers(g.Point(point)): raise ValueError('Seat outside its province')
        p['x'], p['y'] = point
        p['latitude'] = round(45.8-point[1]/(2400/16.1), 6)
        result[pid] = p
    for source, weights in overlap.items():
        for field in ['urban', 'rural']:
            for pid, count in zip(ids, apportion(provinces[source].get(field, 0), weights)):
                result[pid][field] += count
        for field in ['development', 'island_survey']:
            for key, value in provinces[source].get(field, {}).items():
                if not isinstance(value, int):continue
                for pid, count in zip(ids, apportion(value, weights)):
                    result[pid][field][key] = result[pid][field].get(key, 0)+count
        # Any inherited historic title remains present on affected successor land.
        for j, pid in enumerate(ids):
            if weights[j] < .01:continue
            for kind in ['cores', 'claims']:
                result[pid].setdefault(kind, {}).update(copy.deepcopy(provinces[source].get(kind, {})))
    # Allocate existing production sites within real available labor. No free
    # buildings, lost population or impossible initial staffing is introduced.
    catalog = read(ROOT/'data/content/trade_type_1.json')['buildings']
    used = {pid: Counter() for pid in ids}
    for source in sorted(old, key=lambda k: k not in anchors):
        for key, level in provinces[source].get('buildings', {}).items():
            spec = catalog.get(key, {})
            kind, workers = spec.get('workforce', 'urban'), spec.get('workers', 0)
            if key in ['Fort', 'Harbor']:
                point = g.Point(provinces[source]['x'], provinces[source]['y'])
                target = next((pid for pid in ids if fresh[pid].covers(point)), max(ids, key=lambda pid: overlap[source][ids.index(pid)]))
                if result[target]['buildings'].get(key, 0):raise ValueError('Fixed service sites collided')
                result[target]['buildings'][key] = level
                used[target][kind] += workers*level
                continue
            for unit in range(level):
                available = [pid for pid in ids if result[pid][kind]-used[pid][kind] >= workers]
                if not available:
                    # Redistribution is authored setup, not an in-play migration:
                    # consolidate unused workforce to fit an indivisible building
                    # while preserving this Region's urban/rural totals exactly.
                    target = max(ids,key=lambda pid:result[pid][kind]-used[pid][kind])
                    deficit = workers-(result[target][kind]-used[target][kind])
                    for donor in sorted(ids,key=lambda pid:-(result[pid][kind]-used[pid][kind])):
                        if donor == target:continue
                        other = 'urban' if kind == 'rural' else 'rural'
                        minimum = max(used[donor][kind],100 if result[donor][other] == 0 else 0)
                        amount = min(deficit,max(0,result[donor][kind]-minimum))
                        result[donor][kind]-=amount;result[target][kind]+=amount;deficit-=amount
                        if deficit == 0:break
                    if deficit:raise ValueError(f'Cannot preserve {key}: insufficient regional workforce')
                    available = [target]
                target = max(available, key=lambda pid: (overlap[source][ids.index(pid)]/(1+result[pid]['buildings'].get(key, 0)), result[pid][kind]-used[pid][kind], pid))
                result[target]['buildings'][key] = result[target]['buildings'].get(key, 0)+1
                used[target][kind] += workers
    for pid, p in result.items():
        if p['urban']+p['rural'] <= 0:raise ValueError('Rebuild created uninhabited cells')
        deficit=max(0,p['buildings'].get('Farm',0)-p['island_survey'].get('arable',0))
        for donor in ids:
            if donor==pid or not deficit:continue
            other=result[donor]
            amount=min(deficit,max(0,other['island_survey'].get('arable',0)-other['buildings'].get('Farm',0)))
            other['island_survey']['arable']=other['island_survey'].get('arable',0)-amount
            p['island_survey']['arable']=p['island_survey'].get('arable',0)+amount
            deficit-=amount
        if deficit:raise ValueError('Cannot preserve farmland capacity')
        p.pop('population', None)
    return result


def ribbons(path):
    q = np.asarray(path, float)
    segments = np.diff(q, axis=0)
    lengths = np.linalg.norm(segments, axis=1)
    keep = np.r_[True, lengths > .0001]
    q = q[keep];segments = np.diff(q, axis=0);lengths = np.linalg.norm(segments, axis=1)
    if len(q) < 2:return []
    normals = np.column_stack((-segments[:, 1], segments[:, 0]))/lengths[:, None]
    left, right = np.vstack((normals[0], normals)), np.vstack((normals, normals[-1]))
    vectors = (left+right)/(1+(left*right).sum(1)).clip(.65)[:, None]
    return np.column_stack((q, vectors, np.r_[0, np.cumsum(lengths)])).round(5).tolist()


def inside_path(shape, start, end):
    """Shortest visible polygon path for a displaced settlement road endpoint."""
    import heapq
    land=shape.buffer(.02)
    if land.covers(g.LineString([start,end])):return [start,end]
    if not land.covers(g.Point(start)) or not land.covers(g.Point(end)):
        raise ValueError('Settlement road endpoint lies outside its province')
    points=np.vstack([start,end,np.asarray(shape.exterior.coords)[:-1]])
    pairs=np.asarray([(i,j) for i in range(len(points)) for j in range(i+1,len(points))])
    visible=g.covers(land,g.linestrings(points[pairs]));graph=defaultdict(list)
    for i,j in pairs[visible]:
        distance=float(np.linalg.norm(points[i]-points[j]));graph[i].append((j,distance));graph[j].append((i,distance))
    queue=[(0.,0)];cost={0:0.};previous={}
    while queue:
        total,i=heapq.heappop(queue)
        if total!=cost[i]:continue
        if i==1:break
        for j,distance in graph[i]:
            value=total+distance
            if value<cost.get(j,math.inf):cost[j]=value;previous[j]=i;heapq.heappush(queue,(value,j))
    if 1 not in previous:raise ValueError('Cannot reconnect settlement inside province')
    path=[1]
    while path[-1]!=0:path.append(previous[path[-1]])
    return points[path[::-1]].round(4).tolist()


def refresh_roads(module, cells, selected, ps):
    """Retain surveyed old paths; add a local tree/spokes for new district seats."""
    from shapely.ops import linemerge
    ids = sorted(cells)
    tree = g.STRtree([cells[i] for i in ids])
    def containing(point):
        hits = tree.query(g.Point(point), predicate='covered_by')
        return min((ids[int(i)] for i in hits), default=None)
    old_routes = module['march_routes']
    routes = {}
    ferries = set()
    old_ferries = {tuple(sorted(pair)) for pair in module.get('ferries', [])}
    for key, path in old_routes.items():
        a, b = key.split('|')
        if a in selected or b in selected:
            a = containing(path[0]) or a;b = containing(path[-1]) or b
        if a != b:
            pair = tuple(sorted((a, b)))
            routes['|'.join(pair)] = path if a == pair[0] else path[::-1]
            if tuple(key.split('|')) in old_ferries:ferries.add(pair)
    # Geometric contacts plus existing surveyed links; no water/impassable transit.
    contacts = []
    for i in sorted(selected):
        for j in ps[i]['neighbors']:
            if j not in cells or ps[j].get('water') or ps[j].get('impassable'):continue
            if ps[i].get('impassable'):continue
            key = '|'.join(sorted((i, j)))
            if key in routes:continue
            shared = cells[i].boundary.intersection(cells[j].boundary)
            lines = [p for p in g.get_parts(shared) if p.geom_type == 'LineString' and p.length > .1]
            if not lines:continue
            mid = max(lines, key=lambda line: line.length).interpolate(.5, normalized=True)
            a, b = np.array([ps[i]['x'], ps[i]['y']]), np.array([ps[j]['x'], ps[j]['y']])
            m = np.asarray(mid.coords[0])
            t = np.linspace(0, 1, 21)[:, None]
            path = ((1-t)*a+t*b+4*t*(1-t)*(m-(a+b)*.5)).round(4).tolist()
            if not cells[i].union(cells[j]).buffer(.05).covers(g.LineString(path)):
                path = [a.tolist(), m.tolist(), b.tolist()]
            if not cells[i].union(cells[j]).buffer(.05).covers(g.LineString(path)):continue
            contacts.append((math.dist(a, b), key, path if i < j else path[::-1]))
    parent = {pid: pid for pid in cells}
    def find(i):
        while parent[i] != i:parent[i] = parent[parent[i]];i = parent[i]
        return i
    degrees = Counter()
    for key in routes:
        a, b = key.split('|')
        if a not in parent or b not in parent:continue
        parent[find(a)] = find(b);degrees[a] += 1;degrees[b] += 1
    for distance, key, path in sorted(contacts):
        a, b = key.split('|')
        if find(a) != find(b) or min(degrees[a], degrees[b]) < 2:
            routes[key] = path;parent[find(a)] = find(b);degrees[a] += 1;degrees[b] += 1
    # A connection through a foreign realm does not guarantee domestic access.
    # Build an additional minimum tree inside the selected country's footprint.
    parent = {pid: pid for pid in selected}
    for key in routes:
        a, b = key.split('|')
        if a in selected and b in selected:parent[find(a)] = find(b)
    for distance, key, path in sorted(contacts):
        a, b = key.split('|')
        if a in selected and b in selected and find(a) != find(b):
            routes[key] = path;parent[find(a)] = find(b);degrees[a] += 1;degrees[b] += 1
    if len({find(pid) for pid in selected}) != 1:
        raise ValueError('Rebuilt country has disconnected domestic movement')
    for pid in selected:
        if not degrees[pid]:raise ValueError(f'No traversable local road for {pid}')
    for key,path in list(routes.items()):
        a,b=key.split('|');start=[ps[a]['x'],ps[a]['y']];end=[ps[b]['x'],ps[b]['y']]
        if math.dist(start,path[0])>.001:path=inside_path(cells[a],start,path[0])[:-1]+path
        if math.dist(end,path[-1])>.001:path=path+inside_path(cells[b],path[-1],end)[1:]
        routes[key]=path
    module['march_routes'] = routes;module['ferries'] = [list(pair) for pair in sorted(ferries)]
    # Rebuild small retained road ribbons from these actual centreline routes.
    paths = defaultdict(list)
    for key, path in routes.items():
        if tuple(key.split('|')) in ferries:continue
        line = g.LineString(path)
        candidates = tree.query(line, predicate='intersects')
        for idx in candidates:
            pid = ids[int(idx)]
            for piece in g.get_parts(line.intersection(cells[pid])):
                if piece.geom_type == 'LineString' and piece.length > .05:
                    strip = ribbons(list(piece.coords))
                    if strip:paths[pid].append(strip)
    module['road_paths'] = dict(paths)
    for p in ps.values():
        if p['id'] in selected:p.pop('ferry_neighbors',None)
        elif 'ferry_neighbors' in p:
            p['ferry_neighbors']={n:d for n,d in p['ferry_neighbors'].items() if n not in selected}
        if 'travel_neighbors' in p:
            p['travel_neighbors'] = [n for n in p['travel_neighbors'] if n not in selected]
        if p['id'] in selected:p['travel_neighbors'] = []
    for key in routes:
        a, b = key.split('|')
        if a not in selected and b not in selected:continue
        if a not in ps or b not in ps:raise ValueError('Road endpoint missing')
        if ps[a].get('water') or ps[b].get('water') or ps[a].get('impassable') or ps[b].get('impassable'):continue
        for i, j in [(a, b), (b, a)]:
            if j not in ps[i]['neighbors']:ps[i]['neighbors'].append(j)
            if j not in ps[i].setdefault('travel_neighbors', list(ps[i]['neighbors'])):ps[i]['travel_neighbors'].append(j)
            ps[i]['neighbors'].sort();ps[i]['travel_neighbors'].sort()
            if tuple(sorted((i,j))) in ferries:ps[i].setdefault('ferry_neighbors',{})[j]=round(g.LineString(routes['|'.join(sorted((i,j)))]).length,4)
    return len(routes)


def refresh_trade_routes(world):
    """Recalculate existing market routes from the updated movement graph.

    Keep the authored markets, assignments and available route pairs. Use the
    same source ordering as the independent road-scenery validator.
    """
    from frontier_land_trade import graph_for, shortest
    ps=world['provinces'];hubs={k:v['province'] for k,v in world['market_centres'].items()}
    graph=graph_for(ps);previous={};changed=0
    for key, route in world['regional_trade_roads']['routes'].items():
        if not route.get('available'):continue
        a,c=sorted(key.split('|'),key=lambda k:(not ps[hubs[k]].get('frontier_chart'),list(hubs).index(k)))
        start,dest=hubs[a],hubs[c]
        if start not in previous:previous[start]=shortest(graph,start)
        via=previous[start];legs=defaultdict(float);sea=0.
        while dest!=start:
            if dest not in via:raise ValueError(f'Market route disconnected: {key}')
            other=via[dest];length=graph[dest][other]
            if other in ps[dest].get('ferry_neighbors',{}):sea+=length
            else:legs[dest]+=length/2;legs[other]+=length/2
            dest=other
        fresh=dict(route,total_length=round(sum(legs.values())+sea,6),
                   sea_leg=dict(route.get('sea_leg',{}),length=round(sea,6)),
                   province_lengths={k:round(v,6) for k,v in legs.items()})
        if fresh!=route:changed+=1
        world['regional_trade_roads']['routes'][key]=fresh
    return changed


def rebuild(root, tag, increase, revision, seed=291):
    root = Path(root)
    world = read(root/CAMPAIGN)
    if world['id'] != 'japan_1400' or world.get('province_setup_revision', 0) < 273:
        raise ValueError('Requires the current coordinated Japan-branch chart')
    original = copy.deepcopy(world)
    ps = world['provinces']
    selected = {i for i, p in ps.items() if p.get('owner') == tag and not p.get('water') and not p.get('impassable')}
    if not selected:raise ValueError('No habitable target provinces')
    target = math.floor(len(selected)*(1+increase)+.5)
    modules, cells, pack_of = {}, {}, {}
    for pack in world['region_modules']:
        path = root/pack['geometry'].removeprefix('res://')
        if sha(path) != pack['sha256']:raise ValueError('Input geometry hash mismatch')
        module = modules[pack['id']] = read(path)
        for pid, raw in module['polygons'].items():
            cells[pid] = polygon(raw);pack_of[pid] = pack['id']
    if any(pack_of[i] != 'frontier' for i in selected):raise ValueError('This pilot supports frontier land only')
    before_cells = {i: cells[i] for i in selected}
    anchors = {c.get('capital') for c in world['countries'].values()} | {c.get('province') for c in world['market_centres'].values()}
    anchors |= {i for i in selected if ps[i].get('buildings', {}).get('Fort') or ps[i].get('buildings', {}).get('Harbor')}
    by_region = defaultdict(set)
    for i in selected:by_region[ps[i]['region']].add(i)
    region_targets = dict(zip(sorted(by_region), apportion(target, [len(by_region[r]) for r in sorted(by_region)])))
    water = read(root/'data/regions/frontier/water.json')
    rivers = [(r['name'], g.LineString(r['points'])) for r in water['rivers']]
    next_id = max(int(pid[4:]) for pid in ps if re.fullmatch(r'JPN-\d{6}', pid))+1
    used_names = {p['name'] for p in ps.values() if not p.get('water')}
    fresh_all, updates, report = {}, {}, {'tag': tag, 'before': len(selected), 'target': target, 'regions': {}}
    for region in sorted(by_region):
        old = {i: cells[i] for i in sorted(by_region[region])}
        domain = g.union_all(list(old.values()), grid_size=GRID)
        basins, barriers = river_basins(domain, rivers, region_targets[region])
        counts = apportion(region_targets[region], [basin.area for basin in basins])
        if min(counts) < 1:raise ValueError('River basin would become a microprovince')
        output = []
        for k, (basin, count) in enumerate(zip(basins, counts)):
            fixed = [[ps[i]['x'], ps[i]['y']] for i in sorted(set(old) & anchors) if basin.covers(g.Point(ps[i]['x'], ps[i]['y']))]
            output.extend(tessellate(basin, count, fixed, seed+k+int(hashlib.sha256(region.encode()).hexdigest()[:6], 16)))
        fresh, next_id = identities(old, output, ps, anchors, next_id)
        updates.update(redistribute(old, fresh, ps, anchors, used_names));fresh_all.update(fresh)
        report['regions'][region] = {'before': len(old), 'after': len(fresh), 'river_barriers': barriers}
    ps.update(updates)
    cells.update(fresh_all)
    for pid in fresh_all:pack_of[pid] = 'frontier'
    # National borders are deliberately part of the same deformation.
    local, changed = naturalize({i: s for i, s in cells.items() if not ps[i].get('water')}, set(fresh_all), g.union_all(list(before_cells.values())))
    cells.update(local)
    for pid in changed:
        if not cells[pid].covers(g.Point(ps[pid]['x'], ps[pid]['y'])):
            if pid in anchors:raise ValueError('Naturalization moved an anchor outside')
            ps[pid]['x'], ps[pid]['y'] = centre(cells[pid])
    patch = g.union_all([cells[k] for k in changed]).buffer(.1)
    neighborhood = {i for i, shape in cells.items() if not shape.disjoint(patch)}
    ledger, links = node_borders({i: cells[i] for i in neighborhood})
    replacement = [edge for edge in ledger if edge[4] in changed or edge[5] in changed]
    for module in modules.values():
        module['render_edges'] = [edge for edge in module.get('render_edges', []) if edge[4] not in changed and edge[5] not in changed]
    modules['seaways']['render_edges'].extend(replacement)
    for i, p in ps.items():
        p['neighbors'] = [n for n in p['neighbors'] if n not in changed]
        if i in changed:p['neighbors'] = []
    for i, neighbors in links.items():
        for j in neighbors:
            if i not in changed and j not in changed:continue
            for a, b in [(i, j), (j, i)]:
                if (ps[a].get('impassable') and not ps[a].get('water')) or (ps[b].get('impassable') and not ps[b].get('water')):continue
                if b not in ps[a]['neighbors']:ps[a]['neighbors'].append(b)
    touched_packs = set()
    for pid in changed:
        pack = pack_of[pid];touched_packs.add(pack)
        modules[pack]['polygons'][pid] = rings(cells[pid])
        modules[pack]['triangles'][pid] = triangle_vertices(cells[pid])
    frontier = modules['frontier']
    for pid in fresh_all:
        if pid not in frontier['towns']:
            x, y = ps[pid]['x'], ps[pid]['y']
            frontier['towns'][pid] = {'site': [x,y,x,y,9.], 'style': ps[pid].get('local_style','steppe'), 'seed': int(hashlib.sha256(pid.encode()).hexdigest()[:8],16), 'port': False, 'capital': False, 'scale': .75, 'grove': [], 'camp': True}
    report['march_routes'] = refresh_roads(frontier, cells, set(fresh_all), ps)
    report['updated_trade_routes'] = refresh_trade_routes(world)
    for pid in ps:
        ps[pid]['neighbors'] = sorted(set(ps[pid]['neighbors']))
        if pid in changed and ps[pid].get('impassable') and not ps[pid].get('water'):
            ps[pid]['neighbors'] = [];ps[pid]['travel_neighbors'] = []
    from rebuild_administrative_areas import graph_for, partition, muted_color
    regions = set(by_region)
    world['areas'] = {i: a for i, a in world['areas'].items() if a['region'] not in regions}
    for region in sorted(regions):
        ids = {i for i,p in ps.items() if p.get('region') == region and not p.get('water')}
        graph, bridges = graph_for(ids, ps)
        if bridges:raise ValueError('New mainland Areas require no artificial island bridges')
        groups = partition(ids, ps, graph)
        for n, group in enumerate(sorted(groups,key=min), 1):
            key = 'AR-'+re.sub('[^A-Z0-9]+','-',region.upper()).strip('-')+f'-{n:03d}'
            anchor = max(group,key=lambda i:(ps[i]['urban']+ps[i]['rural'],i))
            entry = {'name': ps[anchor]['name']+' District', 'region': region, 'provinces': sorted(group), 'color': muted_color(key)}
            world['areas'][key] = entry
            for i in group:ps[i].update(area=key, area_name=entry['name'], area_color=entry['color'])
    old_people = Counter();new_people = Counter()
    for p in original['provinces'].values():old_people[p['owner']]+=p.get('urban',0)+p.get('rural',0)
    for p in ps.values():new_people[p['owner']]+=p.get('urban',0)+p.get('rural',0)
    if old_people != new_people:raise ValueError('Owner population conservation failed')
    for i in fresh_all:
        if not cells[i].is_valid or len(parts(cells[i])) != 1:raise ValueError('Invalid/disconnected province')
        if cells[i].area < 1500:raise ValueError('Microprovince rejected')
        if not ps[i]['travel_neighbors']:raise ValueError('Province lacks travel access')
    world['province_setup_revision'] = revision
    world['administrative_setup_revision'] = revision
    for pack in world['region_modules']:
        if pack['id'] in touched_packs or pack['id'] in ['seaways','frontier']:
            path = root/pack['geometry'].removeprefix('res://');save(path, modules[pack['id']]);pack['sha256'] = sha(path)
    save(root/CAMPAIGN, world)
    report.update(after=len(fresh_all), new_ids=sorted(set(fresh_all)-selected), changed_geometry=len(changed), changed_other_owner_cells=sum(ps[i]['owner']!=tag for i in changed),
                  old_population=old_people[tag], new_population=new_people[tag], min_area=min(cells[i].area for i in fresh_all), max_area=max(cells[i].area for i in fresh_all), new_campaign_required=True,
                  province_setup_revision=revision, administrative_setup_revision=revision)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--increase', type=float, required=True)
    parser.add_argument('--revision', type=int, required=True)
    parser.add_argument('--seed', type=int, default=291)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.root.resolve() == ROOT.resolve():
        parser.error('Run in an external staged root, then validate/finish and publish together.')
    result = rebuild(args.root, args.tag, args.increase, args.revision, args.seed)
    save(args.report, result)
    print(json.dumps(result, indent=2))
