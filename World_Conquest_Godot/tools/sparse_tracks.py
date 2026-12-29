"""Compile a compact land network from the existing regional road surveys.

Physical province neighbours still drive exploration and settlement. Armies,
road upgrades, market traffic and the meshes use the same reduced network.
"""
from collections import defaultdict
import json
import math
import shapely as g


def read(path):
    return json.loads(path.read_bytes())


def detour(graph, a, b, ps, length, hops):
    # A bypass may use the two original owners, never require a third border.
    allowed = {ps[a]['owner'], ps[b]['owner']}
    best = {a: 0.}
    layer = best.copy()
    for _ in range(hops):
        new = {}
        for u, cost in layer.items():
            for n, weight in graph[u].items():
                d = cost + weight
                if d > length or d >= best.get(n, math.inf):
                    continue
                if n == b:
                    return True
                if ps[n]['owner'] in allowed:
                    new[n] = best[n] = d
        layer = new
        if not layer:
            break
    return False


def retain_village_access(ps, roads, towns, drop):
    # The simulation station and the visible village need not coincide.
    # Preserve the shortest surveyed approach if the village lost its last one.
    access = defaultdict(list)
    for key, route in roads.items():
        for pid in key.split('|'):
            if pid in towns:
                site = g.Point(towns[pid]['site'][:2])
                if route.distance(site) < .003:
                    access[pid].append((route.length, key))
    for pid in sorted(access):
        choices = access[pid]
        if all(key in drop for _, key in choices):
            _, key = min(choices)
            drop.remove(key)
            # A rebuild may start from a campaign already thinned on disk.
            a,b = key.split('|')
            for u,v in ((a,b), (b,a)):
                p = ps[u]
                if v not in p['neighbors']:
                    raise ValueError(f'Invalid village approach {key}')
                if 'travel_neighbors' in p and v not in p['travel_neighbors']:
                    p['travel_neighbors'].append(v)
                    p['travel_neighbors'].sort()


def prunable(ps, module, bridges, frontier, towns=None):
    routes = module['march_routes']
    gates = {'|'.join(sorted(pair)) for pair in module['ferries']}
    roads = {key:g.LineString(q) for key,q in routes.items() if key not in gates}
    decks = g.STRtree([g.LineString(p) for rec in bridges for p in rec['deck_paths']])
    graph = defaultdict(dict)
    def add(a,b,length):
        graph[a][b] = graph[b][a] = length

    # Existing Chinese roads offer short connections between gateway towns.
    if frontier:
        for a,p in ps.items():
            if p.get('region_pack') != 'ming':
                continue
            for b in p.get('travel_neighbors',p['neighbors']):
                q = ps[b]
                if q.get('region_pack')=='ming' and b not in p.get('ferry_neighbors',{}):
                    add(a,b,math.hypot(p['x']-q['x'], p['y']-q['y']))

    ranked = []
    for key,line in roads.items():
        a,b = key.split('|')
        p,q = ps[a],ps[b]
        gateway = p.get('region_pack') != q.get('region_pack')
        length = line.length
        if (len(decks.query(line, predicate='dwithin',distance=.003)) or
                gateway and (not frontier or p.get('region_pack')!='ming') or
                frontier and p.get('frontier_chart') == 'north' and
                all(-1100 < r['x'] < 1100 and -450 < r['y'] < 1100 for r in (p,q))):
            # Keep existing bridge approaches, the Korean network and its northern passes.
            add(a,b,length)
            continue
        sparse = 'Neutral' in (p['owner'],q['owner']) or p.get('frontier_chart')=='north' or gateway
        # Connect towns before adding foreign passes. A gateway meeting an
        # existing village spur comes first at Southwest Laoha Valley.
        if key in ('JPN-002871|JPN-007014','JPN-006168|JPN-007014','JPN-007014|JPN-007123'):
            add(a,b,length)
            continue
        rank = 2 if gateway else int(p['owner']!=q['owner'])
        ranked.append((rank,length,key,sparse))
    drop = set()
    for rank,length,key,sparse in sorted(ranked):
        a,b = key.split('|')
        hops = 6 if sparse else 4
        if detour(graph,a,b,ps,length*(5.2 if sparse else 3.2),hops):
            drop.add(key)
        else:
            add(a,b,length)
    if towns:
        retain_village_access(ps, roads, towns, drop)
    return drop


def strip_mask(routes, removed, table):
    """Match the whole strip, since several paths may share a village approach."""
    keys = list(routes)
    index = g.STRtree([g.LineString(path) for path in routes.values()])
    areas = g.buffer(index.geometries,.003)
    g.prepare(areas)
    skip = defaultdict(list)
    for pid, rows in table.items():
        for i,row in enumerate(rows):
            line = g.LineString([p[:2] for p in row])
            candidates = index.query(line.interpolate(.5, normalized=True),predicate='dwithin',distance=.003)
            matches = {keys[j] for j in candidates if areas[j].covers(line)}
            if not matches:
                raise ValueError(f'No march for {pid} strip {i}')
            if matches <= removed:
                skip[pid].append(i)
    return dict(skip)


def remove_links(ps, retired):
    for key in sorted(retired):
        a,b = key.split('|')
        for u,v in [(a,b),(b,a)]:
            p = ps[u]
            if v in p.get('ferry_neighbors',{}):
                raise ValueError(f'Cannot retire ferry {key}')
            active = p.setdefault('travel_neighbors',list(p['neighbors']))
            if v in active:
                active.remove(v)


def trim_south(ps, module):
    retired = prunable(ps,module,module['bridges'],False)
    for field in ('road_paths','road_joins'):
        table = module[field]
        for pid,skip in strip_mask(module['march_routes'], retired, table).items():
            table[pid] = [row for i,row in enumerate(table[pid]) if i not in skip]
    for key in retired:
        del module['march_routes'][key]
    remove_links(ps,retired)
    print('Removed alternate southern roads',len(retired),flush=True)

def bend(a, c, d, b):
    # Include the branch point but leave the rejoin station to the original strip.
    points = []
    for i in range(10):
        t = i/10
        s = 1-t
        points.append([round(s**3*u+3*s*s*t*v+3*s*t*t*w+t**3*z,6)
                       for u,v,w,z in zip(a,c,d,b)])
    return points


def northern_junctions(module, finish, retired):
    """Reuse village streets on the Chinese border, keeping all surveyed bridgeheads."""
    routes = module['march_routes']
    paths = finish['road_paths']
    rows = []

    def approach(pid, other, join, lead, heading, shared=False):
        # Work outwards from the province station. Retain the outer strip and
        # its original cut at the province boundary (including the edge normal).
        key = '|'.join(sorted((pid, other)))
        direction = 1 if pid < other else -1
        old = routes[key][::direction]
        matches = []
        for i, strip in enumerate(paths[pid]):
            part = strip[::direction]
            if len(part) > join+1 and [p[:2] for p in part[:join+2]] == old[:join+2]:
                matches.append((i, strip))
        if key in retired or len(matches) != 1:
            raise ValueError(f'Check surveyed bend {key}')
        index, strip = matches[0]
        a = lead[-1] if lead else old[0]
        b, nxt = old[join:join+2]
        tangent = .32*math.dist(a,b)/math.dist(b,nxt)
        tail = [x+tangent*(x-y) for x,y in zip(b,nxt)]
        arc = bend(a,heading,tail,b)[1:]
        march = [old[0], *lead, *arc, *old[join:]]
        # Only draw the fork after it leaves a shared street. A marching
        # army still covers the full length, including the common approach.
        local = g.union_all([g.Polygon(p) for p in module['polygons'][pid]])
        if not local.buffer(.003).covers(g.LineString(march[:len(lead)+len(arc)+2])):
            raise ValueError(f'Bend outside province {key}')
        outer = strip[::direction][join:]
        road = march[len(lead) if shared else 0:len(lead)+len(arc)+1] + [v[:2] for v in outer]
        road = road[::direction]
        mesh = []
        dist = 0.
        for i, point in enumerate(road):
            if i:
                dist += math.dist(point,road[i-1])
            before = road[max(i-1,0)]
            after = road[min(i+1,len(road)-1)]
            d = math.dist(before,after)
            mesh.append(point+[(before[1]-after[1])/d,(after[0]-before[0])/d,dist])
        mesh[-1 if direction==1 else 0][2:4] = outer[-1][2:4]
        rows.append(dict(pid=pid, index=index, strip=mesh, key=key, path=march[::direction]))
        return march

    # Southwest Daling. Fan out after the village, before the five bridges.
    sw = 'JPN-007059'
    west = routes[sw+'|JPN-009672'][1:4]
    approach(sw,'JPN-003904',5,west,[-1473,624],True)
    south = approach(sw,'JPN-001266',5,[],[-1434,636])
    approach(sw,'JPN-005248',3,south[1:4],[-1433,638],True)
    eastern_fork = approach(sw,'JPN-001632',4,[],[-1414,620])
    approach(sw,'JPN-005543',4,eastern_fork[1:7],[-1401,632],True)
    approach(sw,'JPN-002392',3,eastern_fork[1:3],[-1418,624],True)

    # Central Daling. A single main street serves both southern crossings.
    mid = 'JPN-006169'
    town = finish['towns'][mid]['site'][:2]
    approach(mid,'JPN-006816',3,[],[-1318,531])
    trunk = approach(mid,'JPN-001632',5,[town],[-1319,570],True)
    approach(mid,'JPN-002347',5,trunk[1:7],[-1315,585],True)
    approach(mid,'JPN-001780',5,[town],[-1305,565],True)

    # East Daling. Turn through the village on the way to Qiansidaogou.
    east = 'JPN-007167'
    approach(east,'JPN-003944',1,[],[-1158,530])
    approach(east,'JPN-005922',5,[],[-1173,539])

    # The two Taoer waystations previously doubled back across the village.
    tao = 'JPN-007034'
    town = finish['towns'][tao]['site'][:2]
    approach(tao,'JPN-009670',6,[],[-944,449])
    approach(tao,'JPN-002261',4,[town],[-892,471],True)
    approach('JPN-009667','JPN-006520',7,[],[-796,356])
    return rows


def trim_frontier(ps, root):
    # The original survey remains independently usable by pre-expansion maps.
    # Compile a small index patch for its clipped paths and both border halves.
    folder = root/'data/regions'
    module = read(folder/'frontier/geometry.json')
    finish = read(folder/'visual_scenery.json')['packs']['frontier']
    joins = read(folder/'frontier/road_joins.json')
    bridges = read(folder/'frontier/bridges.json')['bridges'] + joins['bridges']
    routes = module['march_routes']
    retired = prunable(ps,module,bridges,True,finish['towns'])
    paths = finish['road_paths']
    skip = strip_mask(routes,retired,paths)
    seams = strip_mask(routes,retired,joins['roads'])
    # The north-west track ran backwards through the village, forming a
    # closed loop. Leave the shared southern access in place. The north-west
    # turn now departs from the actual junction and rejoins before the bridge.
    pid = 'JPN-007014'
    key = pid+'|JPN-007123'
    old = routes[key]
    loops = [i for i,s in enumerate(paths[pid]) if s[0][:2] == s[-1][:2]]
    if len(loops)!=1 or key in retired:
        raise ValueError('Check the Southwest Laoha survey')
    loop = loops[0]
    skip.setdefault(pid,[]).append(loop)
    index = next(i for i,s in enumerate(paths[pid]) if s[0][:2] == paths[pid][loop][-1][:2] and i!=loop)
    strip = paths[pid][index]
    if old[7]!=strip[2][:2]:
        raise ValueError('Displaced Laoha junction')
    # Pass between the two waystation tents, then rejoin the survey
    # before the neighbouring province seam.
    a,b = old[0],old[10]
    c = [-1806,498]
    d = [x+.95*(x-y) for x,y in zip(b,old[11])]
    points = bend(a,c,d,b)
    if strip[5][:2]!=b:
        raise ValueError('Displaced Laoha turn')
    def normal(a,b):
        d = math.dist(a,b)
        return [(a[1]-b[1])/d,(b[0]-a[0])/d]
    changed = []
    arc = 0.
    for i,point in enumerate(points):
        nxt = points[i+1] if i+1<len(points) else b
        changed.append(point+normal(points[i-1] if i else old[1],nxt)+[arc])
        arc += math.dist(point,nxt)
    changed.extend(p[:4]+[p[4]-strip[5][4]+arc] for p in strip[5:])
    remove_links(ps, retired)
    print('Removed alternate frontier roads',len(retired),'Laoha',ps[pid]['travel_neighbors'],flush=True)
    unused = [k for k in joins['waystations'] if len(ps[k]['travel_neighbors'])<3]
    return dict(retired=sorted(retired),road_paths=skip,road_joins=seams,stations=unused,
                replacements=[dict(pid=pid, index=index, strip=changed, key=key, path=points+old[10:])] + northern_junctions(module, finish, retired))

