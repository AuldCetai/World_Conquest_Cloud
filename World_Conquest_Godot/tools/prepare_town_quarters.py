"""Reusable organic town quarters in a unit disk. All footprint tests run offline.

Lots grow out from the historic centre along a few shared lanes. The renderer
rotates and scales these layouts into the province's dry, river-safe district.
"""
import json
import math
from pathlib import Path
import random

from shapely import affinity
from shapely.geometry import LineString, box

ROOT = Path(__file__).resolve().parents[1]


def curve(a, b, c, d, steps=32):
    return [tuple(round((1-t)**3*a[i] + 3*(1-t)**2*t*b[i]
                        + 3*(1-t)*t*t*c[i] + t**3*d[i], 5) for i in range(2))
            for t in (j/steps for j in range(steps+1))]


def template(seed):
    rng = random.Random(13821 + seed)
    bend = rng.uniform(-.26, .26)
    main = curve((-.975, 0), (-.54, 0), (.03, bend-.40), (.84, rng.uniform(-.13, .14)))
    branch = curve(main[12], (-.19, main[12][1]+.015), (-.11, .33), (.31, .70), 24)
    lanes = [main, branch]
    lines = [LineString(line) for line in lanes]
    carriageway = lines[0].buffer(.013).union(lines[1].buffer(.012))
    # Neighbourhoods overlap, with different axes and sizes. Long buildings
    # generally face the local lane, with looser orientation in the back lots.
    groups = [(-.57, .17, .24, .17), (-.34, -.22, .37, .22),
              (.02, .38, .36, .20), (.30, -.28, .32, .19), (.55, .19, .22, .24)]
    groups = [(x+rng.uniform(-.06,.06), y+rng.uniform(-.07,.07), a,b) for x,y,a,b in groups]
    bins = {}
    lots = []
    for attempt in range(45000):
        x0,y0,sx,sy = rng.choice(groups)
        x,y = rng.gauss(x0,sx),rng.gauss(y0,sy)
        # Later candidates gradually fill the narrow gaps between older lots.
        if attempt < 650:
            w = rng.uniform(.147, .211)
        elif attempt < 4500:
            w = rng.uniform(.116, .166)
        else:
            w = rng.uniform(.084, .126)
        if math.hypot(x,y) + w*.708 > .958:
            continue
        _, lane, station, theta = min((math.hypot(x-a[0],y-a[1]), li, j,
                                        math.atan2(b[1]-a[1],b[0]-a[0]))
                                       for li,path in enumerate(lanes)
                                       for j,(a,b) in enumerate(zip(path,path[1:])))
        angle = theta + rng.uniform(-.29,.29) + rng.randrange(4)*math.pi*.5
        lot = affinity.rotate(box(x-w*.505,y-w*.505,x+w*.505,y+w*.505), angle, (x,y), use_radians=True)
        if carriageway.intersects(lot):
            continue
        bx,by = math.floor(x/.32),math.floor(y/.32)
        neighbours = [other for i in range(bx-1,bx+2) for j in range(by-1,by+2)
                      for other in bins.get((i,j), ())]
        if any(other.intersects(lot) for other in neighbours):
            continue
        bins.setdefault((bx,by), []).append(lot)
        priority = math.hypot((x+.93)*.94,y) + .25*abs(y) + rng.uniform(-.11,.11)
        lots.append((priority, [round(x,5),round(y,5),round(w,5),round(angle,5),lane,station+1]))
        if len(lots) == 72:
            break
    if len(lots) < 70:
        raise ValueError(f"Quarter {seed} only has {len(lots)} plots")
    # Houses grow in the remaining spaces beside occupied workshops. Reserve
    # their footprints now so progress never moves a neighbour or blocks a lane.
    ordered = [lot for _,lot in sorted(lots)]
    cottages = [[] for _ in ordered]
    for pass_index in range(3):
        for index, (x,y,w,angle,_,_) in enumerate(ordered):
            for _ in range(24):
                heading = angle + rng.randrange(4)*math.pi*.5
                width = rng.uniform(.060,.097)
                side = rng.uniform(-.68,.68)*w
                distance = w*.5 + width*rng.uniform(.36,.78)
                px = x + math.cos(heading)*distance - math.sin(heading)*side
                py = y + math.sin(heading)*distance + math.cos(heading)*side
                if math.hypot(px,py)+width*.71 > .95: continue
                turn = heading + rng.uniform(-.29,.29)
                parcel = affinity.rotate(box(px-width*.49,py-width*.29,px+width*.49,py+width*.29),
                                         turn, (px,py), use_radians=True)
                bx,by = math.floor(px/.32),math.floor(py/.32)
                if carriageway.intersects(parcel) or any(
                    parcel.intersects(other) for i in range(bx-1,bx+2) for j in range(by-1,by+2)
                    for other in bins.get((i,j), ())):
                    continue
                bins.setdefault((bx,by), []).append(parcel)
                cottages[index].append([round(px,5),round(py,5),round(width,5),round(turn,5),rng.randrange(2)])
                break
    return {"lanes":lanes, "lots":ordered, "cottages":cottages}


if __name__ == "__main__":
    layouts = [template(seed) for seed in range(12)]
    destination = ROOT / "data/content/town_quarters.json"
    destination.write_text(json.dumps({"layouts": layouts}, separators=(",",":")))
