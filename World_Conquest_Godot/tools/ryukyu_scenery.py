"""Bake visual landmarks and groves from the current Ryukyu coast, towns and roads."""
from pathlib import Path
import json
import math
import numpy as np
import shapely as geo
from shapely.ops import nearest_points
from ryukyu_towns import plan as town_plan

ROOT = Path(__file__).resolve().parents[1]
REGION = ROOT / "data/regions/ryukyu"
SEATS = ("Nakijin", "Urasoe", "Ozato", "Katsuren")
GATE = np.array([0., .275])  # south gate in a 320 x 320 gusuku cell


def paths_and_clearance(g, provinces):
    roads = [geo.LineString([p[:2] for p in path])
             for paths in g["road_paths"].values() for path in paths]
    roads += [geo.LineString(h["connector"]) for h in g["harbors"] if len(h["connector"]) > 1]
    roads = geo.union_all(roads)
    occupied = [roads.buffer(.69)]
    for p in provinces.values():
        radius = 6. if p["buildings"].get("Harbor", 0) >= 3 else 4.95
        occupied.append(geo.Point(p["x"], p["y"]).buffer(radius))
    for dock in g["harbors"]:
        occupied.append(geo.Point(dock["point"]).buffer(3.55*dock["scale"]))
    for m in g["mines"].values():
        occupied.extend([geo.Point(m["center"]).buffer(m["radius"]*1.25),
                         geo.LineString(m["road"]).buffer(.66)])
    return roads, geo.union_all(occupied)


def seat(pid, p, shape, roads, occupied):
    town = geo.Point(p["x"], p["y"])
    land = next(part for part in geo.get_parts(shape) if part.contains(town))
    free = land.buffer(-.26).difference(occupied)
    geo.prepare(free)
    connections = roads.intersection(land.buffer(.1)).union(town)
    choices = []
    # The long axis follows the ridge. Face the gate towards the nearest road.
    for y in np.arange(land.bounds[1], land.bounds[3], .44):
        for x in np.arange(land.bounds[0], land.bounds[2], .44):
            center = geo.Point(x, y)
            if not free.contains(center) or town.distance(center) > 15:
                continue
            near = nearest_points(center, connections)[1]
            angle = math.atan2(center.x-near.x, near.y-center.y)
            for turn in (0., .47, -.47, .92, -.92):
                theta = angle + turn
                rot = np.array([[math.cos(theta), math.sin(theta)], [-math.sin(theta), math.cos(theta)]])
                outline = np.array([[-.47,-.15],[-.32,-.32],[.27,-.353],[.46,-.20],
                                    [.47,.1],[.31,.29],[.04,.34],[-.29,.29],[-.47,.10]]) @ rot
                for size in (8.9, 8.1, 7.3, 6.5, 5.7, 5., 4.3, 3.7):
                    bounds = geo.Polygon(outline * size + [x, y])
                    if not free.contains(bounds):
                        continue
                    gate = GATE @ rot * size + [x, y]
                    dest = np.array(near.coords[0])
                    t = np.linspace(0., 1., 25)[:, None]
                    delta = dest-gate
                    length = min(np.linalg.norm(delta)*.36,1.3)
                    side = np.array([-delta[1],delta[0]])
                    path = (gate + t*t*(3-2*t)*delta + 3*t*(1-t)*((1-t)*length*rot[1]-t*delta/3)
                            + np.sin(t*math.pi)**2*side*.062)
                    trail = geo.LineString(path)
                    if not land.covers(trail.buffer(.12)) or not trail.is_simple or geo.LineString(path[:-1]).intersects(roads):
                        continue
                    score = size - .14*trail.length - .13*town.distance(center) - abs(turn)*.4
                    record = dict(province=pid, name=p["name"], point=[round(x,4),round(y,4)],
                                  angle=round(theta,6), size=size, path=path.round(4).tolist())
                    choices.append((score, record, bounds.union(trail.buffer(.35))))
                    break
    if not choices:
        raise ValueError(f"No safe castle site for {pid}")
    _, result, plot = max(choices, key=lambda a:a[0])
    print(result["name"], result["point"], result["size"], result["angle"])
    return result, plot


def turtles(land, docks):
    """Reserve water for the complete swim cycle, including the flippers."""
    harbor = geo.MultiPoint([h["point"] for h in docks])
    targets = [(-202,2919),(-185,2927),(-196,2910),
               (-760,3199),(-746,3192),(-546,3141)]
    routes = []
    for i, start in enumerate(targets):
        radius = (3.4,2.7,3.8,3.6,2.95,3.3)[i]
        options = []
        for dx in np.arange(-8,8.1,.5):
            for dy in np.arange(-8,8.1,.5):
                q = geo.Point(start[0]+dx,start[1]+dy)
                coast = land.distance(q)
                if coast < radius+1.24 or harbor.distance(q) < radius+4.:
                    continue
                if any(math.dist(q.coords[0],r[:2]) < 12. for r in routes):
                    continue
                options.append((math.hypot(dx,dy)+2.5*abs(coast-radius-1.6), [q.x,q.y,radius]))
        if not options:
            raise ValueError(f"No safe lagoon near {start}")
        routes.append(min(options)[1])
    return routes


def groves(p, land, shore, reserve, trees, rng):
    # Collect small staggered stands, with some isolated trees on the tiny islands.
    # Proximity to the actual coast excludes the interior borders of Okinawa.
    free = land.buffer(-.22).difference(reserve.buffer(.3))
    if free.is_empty:
        return []
    broad = p["name"] in ("Amami-Oshima", "Iriomote", "Ishigaki", "Kunigami")
    marsh = p["name"] in ("Amami-Oshima", "Iriomote", "Ishigaki")
    parts = sorted(geo.get_parts(free), key=lambda r:r.area, reverse=True)
    records, centers = [], []
    for part in parts:
        if part.area < .24:
            continue
        x1,y1,x2,y2 = part.bounds
        cluster_count = min(95, max(1, round(part.area*.033 + part.length*.05)))
        samples = rng.uniform([x1,y1], [x2,y2], (cluster_count * 60, 2))
        samples = samples[geo.contains_xy(part, samples[:,0], samples[:,1])]
        done = 0
        geo.prepare(part)
        for pos in samples:
            if done >= cluster_count:
                break
            if any(math.dist(pos, other)<2.9 for other in centers):
                continue
            anchor = geo.Point(pos)
            edge = shore.distance(anchor)
            if edge > 2.8 and rng.random() < (.55 if broad else .77):
                continue
            if marsh and edge < 1.45 and rng.random() < (.78 if p["name"] == "Iriomote" else .45):
                row, count = 1, rng.integers(8,16)
            elif edge < 2.4 and rng.random() < .80:
                row, count = 0, rng.integers(3,8)
            else:
                row, count = 2, rng.integers(2,7)
            before = len(records)
            for q in [pos, *rng.normal(pos, 1.18, (count * 4,2))]:
                if len(records) - before >= count:
                    break
                pt = geo.Point(q)
                if not part.contains(pt) or (row==1 and shore.distance(pt)>1.65):
                    continue
                diameter = rng.uniform(1.15,1.8) if row==0 else rng.uniform(1.,1.62)
                if row != 1 and shore.distance(pt)<diameter*.27:
                    continue
                if any(math.dist(q, other[:2])<(diameter+other[2])*(.223 if row==1 else .306)
                       for other in records):
                    continue
                if trees.query(pt, predicate="dwithin", distance=.28*diameter+.28).size:
                    continue
                variant = rng.integers(4) if row!=2 else rng.choice(4, p=[.55,.20,.16,.09])
                records.append([round(q[0],4), round(q[1],4), round(diameter,3),
                                round(rng.uniform(-.68,.68),3), int(row*4+variant)])
            if len(records)>before:
                done += 1
                centers.append(pos)
    print(p["name"], len(records))
    return records


def bake():
    g = json.loads((REGION/"geometry.json").read_text(encoding="utf-8"))
    campaign = json.loads((ROOT/"data/scenarios/japan_1400/campaign.json").read_text(encoding="utf-8"))
    provinces = {k:v for k,v in campaign["provinces"].items() if k in g["polygons"] and not v["water"]}
    lands = {k:geo.union_all([geo.Polygon(r).buffer(0) for r in g["polygons"][k]]) for k in provinces}
    chain = geo.union_all(list(lands.values()))
    shore = chain.boundary
    roads, occupied = paths_and_clearance(g, provinces)
    sites, plots = [], []
    for name in SEATS:
        key = next(k for k in provinces if provinces[k]["name"]==name)
        site, plot = seat(key, provinces[key], lands[key], roads, occupied)
        sites.append(site)
        plots.append(plot)
    crowns = np.fromfile(REGION/"canopy.bin", dtype="<f4").reshape(-1,8)
    wood = geo.STRtree(geo.points(crowns[:,:2]))
    towns, yards = town_plan(g, provinces, lands, sites)
    stone = geo.union_all(plots)
    exclusion = stone.union(yards).buffer(.40)
    # Towns remain in classic mode too. Only restore trees from the castle
    # footprints when the player hides the additional island landmarks.
    canopy = json.loads((ROOT/"data/scenarios/japan_1400/trees.json").read_text(encoding="utf-8"))
    margin = crowns[:,2] * canopy["crown_scale"] + .025
    positions = geo.points(crowns[:,:2])
    town_clearings = geo.distance(positions,yards) < margin
    omitted = np.flatnonzero((geo.distance(positions,stone)<margin) & ~town_clearings).tolist()
    town_clearings = np.flatnonzero(town_clearings).tolist()
    occupied = occupied.union(exclusion)
    plantings = {k:groves(p,lands[k],shore,occupied,wood,np.random.default_rng(1400+int(k[4:])))
                 for k,p in provinces.items()}
    for key, batch in plantings.items():
        for x,y,*_ in batch:
            assert lands[key].contains(geo.Point(x,y)) and not occupied.contains(geo.Point(x,y))
    total = sum(len(batch) for batch in plantings.values())
    print(len(sites), "castles,", total, "crowns,",len(omitted)+len(town_clearings),"existing trees cleared for settlements and paths")
    output = dict(sites=sites, plants=plantings, omit=omitted, town_clearings=town_clearings,
                  towns=towns, turtles=turtles(chain, g["harbors"]))
    (REGION/"scenery.json").write_text(json.dumps(output,separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    bake()
