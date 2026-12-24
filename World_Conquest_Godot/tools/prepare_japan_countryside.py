"""Bake Japan scenic transforms and terrain elevation. No campaign state.
Run with tools/requirements-import.txt after building roads, rivers and towns.
"""
from collections import defaultdict
from math import cos, sin
import random
import struct

import numpy as np
from PIL import Image
import shapely
from shapely.geometry import LineString, Point, Polygon
from japan_lake_water import lake_geometry
from prepare_japan_trees import ROOT, SCENARIO, load, sample, woodland_chunks

CHUNK = 100
SEED = 14001215


def rural_lots(chunks, land, z, mask, woodland, plots, blockers, roads, edges, trees):
    """Place static details on safe land. Use a separate random stream so that
    changing the density of flowers cannot relocate a rice field or a forest."""
    rng = np.random.default_rng(SEED + 5)
    rand = random.Random(SEED + 3)
    u = rand.uniform
    empty = shapely.STRtree(blockers + [p for bucket in plots.values() for p in bucket])
    shore = shapely.STRtree([p.boundary for p in shapely.get_parts(land) if p.geom_type == "Polygon"])
    grove = shapely.STRtree(shapely.points(trees))

    def put(tile, x, y, w, h, angle, pigment, opacity):
        c, s = cos(angle), sin(angle)
        chunks[2, int(x//CHUNK), int(y//CHUNK)].append(
            (w*c,-h*s,0,x, w*s,h*c,0,y, *pigment,1, tile,opacity,0,0))

    # A lane points back to the near shoulder. The largest buildings sit
    # exclusively at wider nodes, leaving single tracks for small sheds.
    used = {}
    roadside = []
    for edge, line in zip(edges, roads):
        station = u(3, 10)
        while station < line.length - 1.6:
            a = line.interpolate(station - .65)
            b = line.interpolate(station + .65)
            angle = np.arctan2(b.y-a.y, b.x-a.x)
            side = rand.choice([-1, 1])
            r = rand.random()
            tile = 12 if r < .09 else 13 if r < .23 else 10 if r < .54 else 9 if r < .80 else 8
            if tile == 13 and edge['shared_routes'] < 2:
                tile = 11
            width = u(1.6,2.1) if tile >= 12 else u(1.1,1.66) if tile >= 10 else u(.82,1.22)
            dist = width*.57 + edge['width_map_units']*.5 + u(.31, .75)
            sx, sy = (a.x+b.x)*.5, (a.y+b.y)*.5
            px, py = sx - side*sin(angle)*dist, sy + side*cos(angle)*dist
            station += u(6,15)
            radius = width*.51
            key = int(px//4), int(py//4)
            if any((px-x)**2+(py-y)**2 < 11.5 for i in (-1,0,1) for j in (-1,0,1)
                   for x,y in used.get((key[0]+i,key[1]+j), ())):
                continue
            point = Point(px, py)
            if not land.covers(point) or shore.query(point,predicate='dwithin',distance=radius+.44).size:
                continue
            if empty.query(point,predicate='dwithin',distance=radius).size:
                continue
            if any(index.query(point,predicate='dwithin',distance=radius+.08).size for index in (woodland,grove)):
                continue
            used.setdefault(key, []).append((px,py))
            facing = angle + (np.pi if side > 0 else 0)
            if tile >= 10:
                put(15,(sx+px)*.5,(sy+py)*.5,.34,dist,facing,(1.,1.,1.),.89)
            put(tile,px,py,width,width,facing + u(-.12,.12),(u(.94,1.09),u(.91,1.06),u(.90,1.03)),.98)
            roadside.append(point)

    # Dry ridges break up into small shelves. Shade clearings with low bushes,
    # susuki grass and occasional flowering shrubs, clustered in the valleys.
    steep = np.hypot(*np.gradient(np.maximum(z,0.)))
    y,x = np.nonzero(mask[:,:,3] > 170)
    ids = rng.choice(len(y), size=len(y)//17, replace=False)
    x = (x[ids] + rng.random(len(ids))) * 3000/mask.shape[1]
    y = (y[ids] + rng.random(len(ids))) * 2400/len(mask)
    ix = np.minimum((x*z.shape[1]/3000).astype(int), z.shape[1]-1)
    iy = np.minimum((y*len(z)/2400).astype(int), len(z)-1)
    height = z[iy,ix]
    cliff = np.clip((height-115)/1350 + steep[iy,ix]/360,0,1)
    rocks = rng.random(len(x)) < cliff*.83 + .05
    angle = rng.uniform(-np.pi, np.pi, len(x))
    count = rng.integers(1,5,len(x))
    center = np.repeat(np.arange(len(x)),count)
    dx = rng.normal(0,1.37,len(center))
    dy = rng.normal(0,.63,len(center))
    heading = angle[center]
    x = x[center]+np.cos(heading)*dx - np.sin(heading)*dy
    y = y[center]+np.sin(heading)*dx + np.cos(heading)*dy
    size = rng.uniform(.56,1.30,len(x)) * np.where(rocks[center], 1.04+cliff[center]*1.08,1.)
    points = shapely.points(x,y)
    keep = shapely.covers(land,points)
    for index in (empty,shore,shapely.STRtree(roadside)):
        keep[index.query(points,predicate='dwithin',distance=size*.44)[0]] = False
    for i in np.flatnonzero(keep):
        if rocks[center[i]]:
            tile = rand.randrange(4,8)
            # Keep the direction of light consistent on the stone faces.
            turn = u(-.65,.65)
            tint = u(.87,1.12)
            tone = (tint,tint,tint)
        else:
            tile = rand.choice([0,0,1,1,2,2,3,14])
            turn = u(-1.25,1.25)
            tone = (u(.85,1.22),u(.88,1.12),u(.84,1.06))
        put(tile,x[i],y[i],size[i],size[i],turn,tone,u(.68,.94))

    print(len(roadside), 'roadside lots,', int(keep.sum()), 'low plants and rock groups')


def wagon_routes(edges, roads):
    """Equal-distance samples along eligible inland roads for the vertex shader.
    Each decorative cart fades out before the road junction. No game orders."""
    rand = random.Random(SEED+11)
    rows = []
    for edge, line in zip(edges, roads):
        if line.length < 14 or edge['from'].startswith('port:') or edge['to'].startswith('port:'):
            continue
        if edge['shared_routes'] < 2 and rand.random() < .61:
            continue
        # Short journeys share one atlas row. Long roads keep sub-unit spacing.
        count = int(np.ceil(line.length / 52.))
        for i in range(count):
            stations = np.linspace((i+.03)/count,(i+.97)/count,96)
            pts = shapely.line_interpolate_point(line, stations, normalized=True)
            coords = shapely.get_coordinates(pts)
            if rand.random() < .5:
                coords = coords[::-1]
            rows.append(coords)
    with (SCENARIO / 'wagon_routes.bin').open('wb') as out:
        out.write(struct.pack('<II', 96, len(rows)))
        out.write(np.asarray(rows, dtype='<f4').tobytes())
    print(len(rows), 'road sections with passing carts')


def relief_heights(z):
    # Store elevation only. The Japan ground shader calculates the local slope
    # and casts light from the northwest. Two samples per axis per height post.
    high = np.clip(z,0,3825)
    if len(high) % 2:
        high = np.vstack((high,high[-1:]))
    grid = high.reshape(len(high)//2,2,high.shape[1]//2,2).mean(axis=(1,3))
    with (SCENARIO / 'relief.bin').open('wb') as out:
        out.write(struct.pack('<II', grid.shape[1],grid.shape[0]))
        out.write(np.rint(grid/15).astype('u1').tobytes())


def bake():
    rand = random.Random(SEED)
    u = rand.uniform
    world = load(SCENARIO / 'map.json')['provinces']
    rings = load(SCENARIO / 'polygons.json')['polygons']
    land = shapely.union_all([shapely.make_valid(Polygon(r)) for pid, group in rings.items()
                              if not world.get(pid, {}).get('water', False)
                              for r in group if len(r) >= 3])
    shapely.prepare(land)
    towns = load(SCENARIO / 'settlement_sites.json')
    districts = load(SCENARIO / 'building_districts.json')
    edges = load(SCENARIO / 'roads.json')['edges']
    approaches = load(SCENARIO / 'district_approaches.json')
    roads = [LineString(e['points']) for e in edges]
    blockers = [road.buffer(e['width_map_units'] / 2 + .20, quad_segs=3) for road, e in zip(roads, edges)]
    blockers += [LineString(r['points']).buffer(r['width_map_units'] / 2 + .42, quad_segs=3)
                 for r in load(SCENARIO / 'rivers.json')['rivers']]
    blockers += [Point(*s[2:4]).buffer(2.1, quad_segs=8) for s in towns.values()]
    blockers += [Point(*s[2:4]).buffer(s[4] + .1, quad_segs=12) for s in districts.values()]
    blockers += [LineString([towns[pid][2:4], point]).buffer(.38, quad_segs=3)
                 for pid, point in approaches.items() if pid in towns]
    blockers += [part.buffer(.45, quad_segs=4) for part in shapely.get_parts(lake_geometry(SCENARIO))]
    obstacles = shapely.STRtree(blockers)
    mask = np.array(Image.open(ROOT / 'Assets/terrain/japan_1400_landscape_mask.png'))
    z = np.asarray(Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")), dtype=float) - 12000
    # Keep the original woodland reservations even above the tree line. A
    # thinned alpine stand must never open a new lot or move a roadside inn.
    reserved = np.concatenate([r[:, :2] for _, r in woodland_chunks(z.astype(np.float32))])
    woodland_index = shapely.STRtree(shapely.points(reserved))
    chunks = defaultdict(list)
    plots = defaultdict(list)
    copses = []

    # Patchwork follows the actual bearing of the nearest road. Offset each
    # row independently and omit lots where the terrace would clip an obstacle.
    for road in roads:
        length = road.length
        station = u(1.7, 7.3)
        while station < length - .8:
            a = road.interpolate(station - 1.5)
            b = road.interpolate(min(station + 1.5, length))
            x, y = (a.x+b.x)*.5, (a.y+b.y)*.5
            station += u(5.5, 11.6)
            bearing = np.arctan2(b.y-a.y, b.x-a.x)
            side = rand.choice([-1, 1])
            altitude = z[int(y*z.shape[0]/2400), int(x*z.shape[1]/3000)]
            woodland = mask[int(y*len(mask)/2400), int(x*mask.shape[1]/3000), 0] / 255.
            if rand.random() < .94:
                copses.append((x, y, bearing, -side*u(.87, 2.4), rand.randint(5, 16)))
            if altitude > 1650 or rand.random() < .10 + woodland*.94 + max(altitude, 0.)*.00034:
                continue
            angle = bearing + u(-.22, .22)
            c, s = cos(angle), sin(angle)
            dy = u(.5, 1.8)
            w = u(1.7, 3.6)
            dx = u(-1.1, 1.1)
            for _ in range(rand.randint(3, 7)):
                h = u(.71, 1.51)
                dx += u(-.35, .35)
                for col in range(rand.randint(2, 4)):
                    tx = dx + (col - 1)*(w + .045)
                    ty = side*(dy + h*.5)
                    px, py = x+tx*c-ty*s, y+tx*s+ty*c
                    if rand.random() < .065:
                        continue
                    cell = int(px//8), int(py//8)
                    shape = Polygon([(px+t*w*c-v*h*s, py+t*w*s+v*h*c)
                                     for t,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))])
                    if not land.covers(shape) or obstacles.query(shape, predicate='intersects').size:
                        continue
                    if woodland_index.query(shape, predicate='dwithin', distance=.18).size:
                        continue
                    if any(shape.intersects(other)
                           for i in range(-1, 2) for j in range(-1, 2)
                           for other in plots.get((cell[0]+i, cell[1]+j), ())):
                        continue
                    plots[cell].append(shape)
                    warm = u(0, 1)
                    chunks[0, int(px//CHUNK), int(py//CHUNK)].append(
                        (w*c,-h*s,0,px, w*s,h*c,0,py, 1,1,1,1, warm,rand.random(),w,h))
                    if rand.random() < .17:
                        copses.append((px,py,angle,side*(h*.5+.32),rand.randint(2,6)))
                dy += h + u(.018,.1)

    # Short, discontinuous stands of willow and maple beside watercourses.
    # Stay inland of the highest bank and clear both ends of each bridge.
    for river in load(SCENARIO / 'rivers.json')['rivers']:
        line = LineString(river['points'])
        distance = river['width_map_units'] * .5
        t = u(.3, 3.2)
        while t < line.length:
            a = line.interpolate(max(0., t-.7))
            b = line.interpolate(t+.7)
            angle = np.arctan2(b.y-a.y, b.x-a.x)
            side = rand.choice([-1, 1])
            copses.append(((a.x+b.x)*.5, (a.y+b.y)*.5, angle, side*(distance+u(.84,1.52)), rand.randint(7,22)))
            t += u(2.1, 6.8)

    # Narrow groves near the paddies, roadside thickets and taller maples.
    # This layer reuses the already resident, overhead canopy atlas.
    hedge_guard = shapely.STRtree(blockers + [p for bucket in plots.values() for p in bucket])
    candidates = []
    for x, y, angle, distance, count in copses:
        c, s = cos(angle), sin(angle)
        autumn = rand.random() < .17
        for _ in range(count):
            tx = u(-2.0, 2.0)
            ty = distance + rand.gauss(0, .57)
            radius = u(.16,.455)
            candidates.append((x+tx*c-ty*s, y+tx*s+ty*c, radius, autumn))
    xy = np.array(candidates)
    points = shapely.points(xy[:,:2])
    shore = shapely.STRtree([p.boundary for p in shapely.get_parts(land) if p.geom_type == "Polygon"])
    keep = shapely.covers(land,points)
    keep[shore.query(points,predicate='dwithin',distance=xy[:,2])[0]] = False
    keep[hedge_guard.query(points,predicate='dwithin',distance=xy[:,2])[0]] = False
    for use, (x, y, r, warm) in zip(keep, candidates):
        if not use:
            continue
        angle = u(-3.14, 3.14)
        c, s = cos(angle), sin(angle)
        tint = (u(1.62,2.0),u(.80,1.1),.69) if warm else (u(1.,1.4),u(.92,1.29),u(.9,1.13))
        chunks[1,int(x//CHUNK),int(y//CHUNK)].append(
            (2*r*c,-2*r*s,0,x, 2*r*s,2*r*c,0,y, *tint,1, rand.randrange(16),c,s,0))
    rural_lots(chunks,land,z,mask,woodland_index,plots,blockers,roads,edges,xy[keep,:2])
    relief_heights(z)
    wagon_routes(edges,roads)
    # Keep painted alpine rock faces clear of oversized boulders and thickets.
    # Apply only after all seeded draws. Preserve surveyed roadside structures
    # and their approach paths, which the irrigation planner treats as fixed.
    for key in list(chunks):
        kind = key[0]
        if kind == 0:
            continue
        rows = np.asarray(chunks[key], dtype='<f4')
        height = sample(z, rows[:,3].astype(float), rows[:,7].astype(float))
        keep = height <= 1840
        if kind == 2:
            keep |= (rows[:,12] >= 8) & (rows[:,12] != 14)
        if keep.any():
            chunks[key] = rows[keep]
        else:
            del chunks[key]
    with (SCENARIO / 'countryside.bin').open('wb') as out:
        out.write(struct.pack('<II', 2, len(chunks)))
        for (kind,cx,cy), records in sorted(chunks.items()):
            out.write(struct.pack('<IIII', kind,cx,cy,len(records)))
            out.write(np.asarray(records, dtype='<f4').tobytes())
    print(sum(map(len, plots.values())), 'plots,',
          sum(len(r) for key,r in chunks.items() if key[0]==1), 'trees,', len(chunks), 'batches')


if __name__ == '__main__':
    bake()
