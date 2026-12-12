"""Bake the Japan close-up sample. Writes transforms only, no campaign data.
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
from prepare_japan_trees import ROOT, SCENARIO, load

CHUNK = 100
SEED = 14001215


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
    existing = np.fromfile(SCENARIO / 'trees.bin', dtype='<f4').reshape(-1, 8)
    woodland_index = shapely.STRtree(shapely.points(existing[:, :2]))
    mask = np.array(Image.open(ROOT / 'assets/terrain/japan_1400_landscape_mask.png'))
    z = np.asarray(Image.open(SCENARIO / 'source_geography/japan_dem_z8.png'), dtype=float) - 12000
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
    with (SCENARIO / 'countryside.bin').open('wb') as out:
        out.write(struct.pack('<II', 1, len(chunks)))
        for (kind,cx,cy), records in sorted(chunks.items()):
            out.write(struct.pack('<IIII', kind,cx,cy,len(records)))
            out.write(np.asarray(records, dtype='<f4').tobytes())
    print(sum(map(len, plots.values())), 'plots,', int(keep.sum()), 'trees,', len(chunks), 'batches')


if __name__ == '__main__':
    bake()
