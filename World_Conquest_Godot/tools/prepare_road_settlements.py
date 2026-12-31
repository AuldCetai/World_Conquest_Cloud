"""Bind the retained atlas, bridge plans and cart rows to surveyed land endpoints.

Run after publishing roads and visual scenery. No ownership, population or game
state is baked. All paths are relative to the project. Python standard library.
"""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import math
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
J = 'data/scenarios/japan_1400/'
R = 'data/regions/'
sources, slots, strips, bridges, meshes, ming = {}, {}, {}, {}, {}, {}
markets, routes_by_pair = {}, {}


def read(path):
    raw = (ROOT / path).read_bytes()
    sources['res://' + path] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw) if path.endswith('.json') else raw


def slot(owner, others=()):
    key = (owner, *sorted(set(others) - {owner}))
    return slots.setdefault(key, len(slots))


def segments(path):
    for a, b in zip(path, path[1:]):
        p, q = complex(*a[:2]), complex(*b[:2])
        if abs(p-q) > 1e-8:
            yield p, q-p


def nearest(point, lines):
    def distance(item):
        a, d, tag = item
        t = min(1., max(0., ((point-a)/d).real))
        return abs(point-a-t*d)
    obj = min(lines, key=distance)
    return distance(obj), obj[-1]


class Survey:
    def __init__(self):
        self.cells = defaultdict(list)

    def add(self, path, tag):
        for p, d in segments(path):
            q = p+d
            for x in range(math.floor(min(p.real, q.real)-1), math.ceil(max(p.real, q.real)+1)):
                for y in range(math.floor(min(p.imag, q.imag)-1), math.ceil(max(p.imag, q.imag)+1)):
                    self.cells[x, y].append((p, d, tag))

    def locate(self, x, y):
        error, tag = nearest(complex(x, y), self.cells[math.floor(x), math.floor(y)])
        assert error < .6, (x, y, error)
        return tag


def clipped(name, survey, ids, binary, sections):
    # A single indexed triangle may not mix lookup keys. Flood shared
    # indices (the clipped province and edge fans), then vote by centroid.
    result = {}
    for layer, (start, n, k) in sections.items():
        vertices = list(struct.iter_unpack('<6f', binary[start:start+n*24]))
        faces = list(struct.iter_unpack('<III', binary[start+n*24:start+n*24+k*4]))
        root = list(range(n))

        def group(i):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i

        for a,b,c in faces:
            root[group(b)] = root[group(a)]
            root[group(c)] = root[group(a)]
        votes = defaultdict(Counter)
        for a,b,c in faces:
            x,y = [(vertices[a][i]+vertices[b][i]+vertices[c][i])/3 for i in [0,1]]
            votes[group(a)][survey.locate(x,y)] += 1
        chosen = {g: counter.most_common(1)[0][0] for g,counter in votes.items()}
        result[layer] = [(ids[int(v[4])], chosen[group(i)]) for i, v in enumerate(vertices)]
    meshes[name] = result


def japan():
    config = read(J+'road_provinces.json')
    roads = read(J+'roads.json')
    survey = Survey()
    for e in roads['edges']:
        survey.add(e['points'], e['id'])
    clipped('japan', survey, config['province_ids'], read(J+'road_provinces.bin'),
            {m['name']:(m['offset']+8, m['vertices'], m['indices']) for m in config['meshes']})
    # The Japanese network has junctions between towns. Each uninterrupted
    # branch is gated by ALL provinces crossed by its centreline/surface.
    owners = defaultdict(set)
    for pid, edge in meshes['japan']['surface']:
        owners[edge].add(pid)
    for layer, rows in meshes['japan'].items():
        meshes['japan'][layer] = [slot(pid,owners[edge]) for pid,edge in rows]
    atlas = []
    for x,y,_,_,u,v,_,_,code in struct.iter_unpack('<9f',read(J+'atlas_roads.bin')[68:]):
        edge = survey.locate((x+u)/2, (y+v)/2)
        atlas.append(slot(config['province_ids'][int(code)//4], owners[edge]))
    meshes['japan']['atlas'] = atlas
    for b in read(J+'bridges.json')['bridges']:
        others = set().union(*(owners[e] for e in b.get('road_ids',[])))
        bridges[b['id']] = slot(b['province'], others)
    raw = read(J+'wagon_routes.bin')
    n, count = struct.unpack_from('<II',raw)
    assert n == 96
    carts = []
    for row in range(count):
        votes = Counter(survey.locate(*struct.unpack_from('<2f',raw,8+(n*row+i)*8)) for i in (16,48,80))
        edge = votes.most_common(1)[0][0]
        assert owners[edge]
        carts.append(sorted(owners[edge]))
    return carts


def regional():
    visual = read(R+'visual_scenery.json')['packs']
    packs = {r:read(R+r+'/geometry.json') for r in ('ryukyu','korea','frontier','southern')}
    joins = read(R+'frontier/road_joins.json')
    frontier = packs['frontier']
    frontier['road_joins'] = joins['roads']
    frontier['bridges'] = read(R+'frontier/bridges.json')['bridges'] + joins['bridges']
    for name,m in packs.items():
        if 'road_paths' in visual.get(name,{}):
            m['road_paths'] = visual[name]['road_paths']
    # Match map_data._apply_frontier_tracks before assigning offsets.
    selection = packs['southern']['frontier_tracks']
    for row in selection['replacements']:
        frontier['road_paths'][row['pid']][row['index']] = row['strip']
        frontier['march_routes'][row['key']] = row['path']
    for k in ('road_paths','road_joins'):
        for pid, indices in selection[k].items():
            for i in sorted(indices,reverse=True):
                frontier[k][pid].pop(i)
    for key in selection['retired']:
        frontier['march_routes'].pop(key,None)

    def station(p):
        return round(p[0],3),round(p[1],3)

    records = defaultdict(list)
    seams = defaultdict(set)
    for m in packs.values():
        for field in ('road_paths','road_joins'):
            for pid, paths in m.get(field,{}).items():
                for path in paths:
                    for p in (path[0],path[-1]):
                        seams[station(p)].add(pid)
    # A few re-surveyed links pass through a third province. Propagate
    # settlement requirements across both seams, never past a town.
    changed = True
    while changed:
        changed = False
        for m in packs.values():
            for field in ('road_paths','road_joins'):
                for paths in m.get(field,{}).values():
                    for path in paths:
                        a,b = (seams[station(p)] for p in (path[0],path[-1]))
                        if len(a)>1 and len(b)>1 and a!=b:
                            a.update(b)
                            b.update(a)
                            changed = True
    for name,m in packs.items():
        # A ferry approach belongs only to its own bank. Every regular
        # through-road has both town keys in the corresponding march.
        ferry = {frozenset(pair) for pair in m['ferries']}
        routes = defaultdict(set)
        for pair, points in m['march_routes'].items():
            ends = frozenset(pair.split('|'))
            if ends not in ferry:
                for p in points:
                    routes[station(p)].add(ends)
        routes_by_pair.update(m['march_routes'])
        survey = Survey()
        for field in ('road_paths','road_joins'):
            for pid, paths in m.get(field,{}).items():
                for path in paths:
                    votes = Counter(pair for pt in path for pair in routes[station(pt)] if pid in pair)
                    ranked = votes.most_common(2)
                    ends = ranked[0][0] if ranked and ranked[0][1] > 1 and (len(ranked)==1 or ranked[0][1]>ranked[1][1]) else frozenset([pid])
                    for p in (path[0],path[-1]):
                        match = seams[station(p)]
                        if len(match)>1:
                            ends = frozenset(match)
                    key = slot(pid, ends)
                    strips.setdefault(pid,[]).append(key)
                    records[pid].extend((a,d,key) for a,d in segments(path))
                    if 'road_mesh' in m:
                        survey.add(path, ends)
        if 'road_mesh' in m:
            plan = m['road_mesh']
            clipped(name,survey,plan['ids'],read(plan['path'][6:]),{k:plan[k] for k in ('surface','shoulders')})
            for layer, rows in meshes[name].items():
                meshes[name][layer] = [slot(pid,ends) for pid,ends in rows]
    routes_by_pair.update(visual['frontier'].get('island_marches',{}))
    for m in packs.values():
        for b in m.get('bridges',[]):
            lines = records[b['province']]
            # Exclude spans whose entire road was retired by a later survey.
            dist, key = nearest(complex(*b['point']),lines) if lines else (math.inf,-1)
            bridges[b['id']] = key if dist < .35 else -1


def ming_cells():
    # Keep one interval for each five-band road ribbon and all its adjoining
    # bridge furniture, so missing towns can be filtered at cell load.
    m = read(R+'ming/geometry.json')
    cells = defaultdict(list)
    routes_by_pair.update(m['march_routes'])
    for pair,line in m['march_routes'].items():
        for pid,(x,y) in zip(pair.split('|'),(line[0],line[-1])):
            cells[round(x),round(y)].append((complex(x,y),pid))

    def town(v,i):
        p = complex(v[i][0]+v[i+4][0], v[i][1]+v[i+4][1])*.5
        d, pid = min((abs(p-q),pid) for x in range(round(p.real)-1,round(p.real)+2)
                     for y in range(round(p.imag)-1,round(p.imag)+2) for q,pid in cells[x,y])
        assert d<.01,(p,pid,d)
        return pid

    raw = read(R+'ming/roads.bin')
    n = struct.unpack_from('<I',raw,16)[0]
    offset = 20+n*24
    for x,y,v,k,_,size in struct.iter_unpack('<6i',raw[20:offset]):
        block = zlib.decompress(raw[offset:offset+size])
        offset += size
        verts = list(struct.iter_unpack('<ff',block[:v*8]))
        indices = struct.unpack_from('<%di'%k,block,v*24)
        i, bands = 0, []
        while i<k:
            first = indices[i]
            width = indices[i+2]-first
            assert 2<=width<=6
            stride = (width-1)*6
            start,end = i,first+width
            i += stride
            while i<k and indices[i]==end and indices[i+2]-end==width:
                end += width
                i += stride
            if width==5:
                bands.append([start,town(verts,first),town(verts,end)])
        if bands:
            ming[f'{x},{y}'] = bands


def market_cells():
    # Match the centre of each pair of ribbon triangles against the original
    # march polylines. Each market tile keeps whole, independent land legs.
    grid = defaultdict(list)
    for pair,line in routes_by_pair.items():
        for p,d in segments(line):
            q = p + .5*d
            grid[round(q.real), round(q.imag)].append((q,pair))
    raw = read(R+'frontier/overland.bin')
    n = struct.unpack_from('<I',raw,12)[0]
    offset = 52+20*n
    for x,y,v,k,size in struct.iter_unpack('<5i',raw[52:offset]):
        block = zlib.decompress(raw[offset:offset+size])
        offset += size
        pts = [complex(*p) for p in struct.iter_unpack('<ff',block[:v*8])]
        bands = []
        last = ''
        for i in range(0,k,6):
            start = struct.unpack_from('<I',block,32*v+4*i)[0]
            p = sum(pts[start:start+4])*.25
            dist,pair = min((abs(p-q),pair) for a in range(round(p.real)-1,round(p.real)+2)
                            for b in range(round(p.imag)-1,round(p.imag)+2) for q,pair in grid[a,b])
            assert dist < .06, (dist,p,pair)
            if pair != last:
                bands.append([i,*pair.split('|')])
                last = pair
        markets[f'{x},{y}'] = bands


if __name__ == '__main__':
    carts = japan()
    regional()
    ming_cells()
    market_cells()
    chart = dict(sources=sources,slots=list(slots),strips=strips,bridges=bridges,
                 meshes=meshes,ming=ming,carts=carts,markets=markets)
    raw = json.dumps(chart,separators=(',',':')).encode()
    output = b'RSET' + struct.pack('<I',len(raw)) + zlib.compress(raw,9)
    (ROOT/'map/road_settlements.bin').write_bytes(output)
    print(len(slots),'bindings,',sum(map(len,strips.values())),'strips,',
          sum(map(len,ming.values())),'Ming ribbons,',len(carts),'cart routes,',
          sum(k>=0 for k in bridges.values()),'mapped bridges,',len(output),'bytes')
