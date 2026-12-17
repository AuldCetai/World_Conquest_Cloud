"""Bake the Joseon region from a local Natural Earth extract and the district table.

Use --source ne_10m_admin_0_countries.geojson to refresh the public-domain
outline. Geographic coordinates in the table are WGS84 longitude, latitude.
See data/regions/korea/SOURCES.md for the region's scope and source URLs.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import shapely as geo
from shapely.ops import nearest_points
from scipy.ndimage import gaussian_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from ryukyu_terrain import relief

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data/regions/korea"
SOURCE_SHA256 = "239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255"
SX, SY = 3000 / 17.8, 2400 / 16.1


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8", newline="\n")


def project(lon, lat):
    return round((lon - 128.5) * SX, 4), round((45.8 - lat) * SY, 4)


def extract(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected edition of Natural Earth admin 0")
    countries = {f["properties"]["ADM0_A3"]: geo.geometry.shape(f["geometry"])
                 for f in json.loads(raw)["features"]
                 if f["properties"]["ADM0_A3"] in {"KOR", "PRK", "CHN", "RUS"}}
    korea = geo.union(countries["KOR"], countries["PRK"])
    northern = geo.union(countries["CHN"], countries["RUS"])
    frontier = geo.line_merge(geo.intersection(korea.boundary, northern.boundary))
    assert frontier.geom_type == "LineString"
    pieces = sorted(korea.geoms, key=lambda p: -p.area)
    # Shore rings remain unclosed, in campaign world units. The last line
    # separates the Yalu, Paektu and Tumen frontier from sea-facing edges.
    rings = [[project(x, y) for x, y in p.exterior.coords[:-1]] for p in pieces if p.area * SX * SY >= 3]
    border = [project(x, y) for x, y in frontier.coords]
    if border[0][0] > border[-1][0]:
        border.reverse()
    assert geo.MultiPolygon([geo.Polygon(ring) for ring in rings]).is_valid
    dump(DEST / "coast_input.json", {"rings": rings, "frontier": border})


# Six of the larger populated islands have separate playable districts.
# Other uninhabited / secondary islands belong to a nearby seat.
ISLANDS = {"Jeju": 1, "Daejeong": 1, "Jeongui": 1, "Geoje": 2, "Jindo": 3, "Namhae": 4, "Ganghwa": 5, "Ulleungdo": 9}


def settlement_seed(name, point, land, rivers):
    """Keep the original site where possible, on firm ground near the coast."""
    if land.contains(point) and land.boundary.distance(point) > 8.15 and rivers.distance(point) > 8.15:
        return np.array(point.coords[0])
    free = land.buffer(-8.15).difference(rivers)
    if free.is_empty:
        radius = geo.maximum_inscribed_circle(land, tolerance=.05).length
        free = land.buffer(-.85 * radius)
    if not free.contains(point):
        point = nearest_points(point, free)[1]
    result = np.round(point.coords[0], 4)
    if land.boundary.distance(geo.Point(result)) < 4.5:
        raise ValueError(f"{name} has no buildable seat")
    return result


def inputs():
    source = json.loads((DEST / "coast_input.json").read_text())
    land = [geo.Polygon(ring) for ring in source["rings"]]
    with (DEST / "provinces.csv").open(newline="", encoding="utf-8-sig") as file:
        towns = list(csv.DictReader(file))
    centers = {}
    rivers = hydrology().buffer(8.15)
    for town in towns:
        name = town["name"]
        x, y = project(float(town["longitude"]), float(town["latitude"]))
        p = land[ISLANDS.get(name, 0)]
        seat = settlement_seed(name, geo.Point(x, y), p, rivers)
        # Later market towns may share the same tiny valley. Keep the 100
        # first-wave seats fixed. Spread other buildings a few units when
        # necessary for joint road access, preserving a dry apron on all sides.
        if len(centers) >= 100:
            occupied = np.array([*centers.values(), [-72.7,565.3], [-331.7,1854.4]])
            nearby = occupied[np.linalg.norm(occupied-seat,axis=1)<48.]
            if len(nearby) and np.linalg.norm(nearby-seat,axis=1).min()<21.:
                search = np.mgrid[-14:15:.6,-14:15:.6].reshape(2,-1).T
                options = np.vstack((seat, seat+search))
                possible = geo.contains_xy(p.buffer(-7.3), *options.T)
                possible &= ~geo.contains_xy(rivers, *options.T)
                options = options[possible]
                if not len(options): raise ValueError(f"No safe seat in {name}")
                gap = np.linalg.norm(options[:,None,:]-nearby,axis=2).min(axis=1)
                cost = np.linalg.norm(options-[x,y],axis=1) + 2.8*np.maximum(0,21-gap)
                seat = np.round(options[np.argmin(cost)],4)
        centers[name] = seat
    return towns, centers, land



def hydrology():
    runs = json.loads((DEST / "rivers.json").read_text())["rivers"]
    return geo.MultiLineString([r["points"] for r in runs if r["name"] not in ("Yalu","Tumen")])


def hinterlands(mainland, seats):
    """Split catchments by travel effort over the terrain, not straight-line range.

    A collar beyond the shore lets the same smooth paths intersect either
    side of an inlet. The contour of the actual coast is never rasterised.
    """
    step = 1.6
    xmin, ymin, xmax, ymax = mainland.bounds
    xs = np.arange(xmin-19, xmax+19, step)
    ys = np.arange(ymin-19, ymax+19, step)
    xx, yy = np.meshgrid(xs, ys)
    fields = relief(dict(np.load(DEST / "heights.npz")), xs, ys)
    fields = gaussian_filter(np.maximum(fields, 0), .86)
    dy, dx = np.gradient(fields)
    slope = np.hypot(dx, dy)
    crest = np.maximum(0, fields - gaussian_filter(fields, 4))
    rng = np.random.default_rng(1400)
    rough = gaussian_filter(rng.normal(size=xx.shape), 4.)
    rough = rough / rough.std()
    # Follow the valleys and historic corridors. Ridge crests, large river
    # crossings and steep walls are harder to cross than open ground.
    cost = (1 + np.minimum(.66, fields/1700) + np.minimum(.9, slope/128)
            + np.minimum(2.6, crest/65)) * np.exp(.22*rough)
    cost[geo.contains_xy(hydrology().buffer(1.75), xx, yy)] += 2.8
    cost[~geo.contains_xy(mainland, xx, yy)] = 6.
    h, w = cost.shape
    grid = np.arange(h*w, dtype=np.int32).reshape(h,w)
    a, b, weight = [], [], []
    for dx, dy in [(1,0),(0,1),(1,1),(-1,1),(2,1),(-2,1),(1,2),(-1,2)]:
        src = grid[:h-dy, -min(dx,0):w-max(dx,0)].ravel()
        dst = src+dx+dy*w
        a.append(src)
        b.append(dst)
        weight.append(((cost.flat[src]+cost.flat[dst])*.5*math.hypot(dx,dy)).astype(np.float32))
    graph = csr_matrix((np.concatenate(weight),(np.concatenate(a),np.concatenate(b))),
                       shape=(cost.size,cost.size))
    ids = np.rint((seats[:,0]-xs[0])/step).astype(int) + w*np.rint((seats[:,1]-ys[0])/step).astype(int)
    _, _, seed = dijkstra(graph, directed=False, indices=ids, min_only=True, return_predecessors=True)
    by_zone = seed.reshape(h,w)
    # Construct every interface once. Keeping the triple-point positions
    # fixed allows both resulting rings to reuse byte-identical vertices.
    lines = []
    for axis in (0, 1):
        row,col = np.nonzero(np.diff(by_zone,axis=axis))
        x = xx[row,col]+step*.5
        y = yy[row,col]+step*.5
        lines.extend(geo.linestrings(np.stack([np.column_stack((x,y)),
                        np.column_stack((x-step*(1-axis),y-step*axis))],axis=1)))
    routes = geo.get_parts(geo.line_merge(geo.set_precision(geo.MultiLineString(lines),.0001)))
    strokes = []
    for route in routes:
        if not route.intersects(mainland): continue
        coords = np.array(route.coords)
        if len(coords)>2:
            for _ in range(5):
                coords[1:-1] = .25*(coords[:-2]+coords[2:]) + .5*coords[1:-1]
        strokes.append(geo.LineString(coords).simplify(.24))
    border = geo.union_all([mainland.boundary,*strokes])
    pieces = [p for p in geo.get_parts(geo.polygonize(geo.get_parts(border)))
              if mainland.contains(p.representative_point())]
    cells, orphan = [None]*len(seats), []
    for p in pieces:
        owners = np.where(geo.contains_xy(p,seats[:,0],seats[:,1]))[0]
        if len(owners)>1: raise ValueError(f"Unseparated towns {owners}")
        if len(owners)==1: cells[owners[0]]=p
        else: orphan.append(p)
    assert all(cells)
    # Narrow peninsulas and oxbows can produce slivers. Merge them into
    # the neighbor with the longest touching edge, never across open water.
    while orphan:
        remain=[]
        for p in sorted(orphan,key=lambda q:-q.area):
            lengths = [q.intersection(p).length if q.intersects(p) else 0 for q in cells]
            j = int(np.argmax(lengths))
            if lengths[j] < 1.e-7:
                remain.append(p)
            else:
                cells[j]=cells[j].union(p)
        if len(remain)==len(orphan): raise ValueError("Isolated fragment")
        orphan=remain
    for p in cells:
        assert p.geom_type=="Polygon" and not p.interiors
    return cells


def build(check=False):
    towns, centers, land = inputs()
    mainland = [name for name in centers if name not in ISLANDS]
    cells = hinterlands(land[0], np.array([centers[k] for k in mainland]))
    parts = {k:[g] for k,g in zip(mainland,cells)}
    for i in sorted(set(ISLANDS.values())):
        labels = [k for k in ISLANDS if ISLANDS[k] == i]
        if len(labels)==1:
            parts[labels[0]]=[land[i]]
        else:
            zones = hinterlands(land[i], np.array([centers[k] for k in labels]))
            parts.update({k:[g] for k,g in zip(labels,zones)})
    for i, island in enumerate(land[1:],1):
        if i not in ISLANDS.values():
            closest = min(parts,key=lambda k: parts[k][0].distance(island))
            parts[closest].append(island)
    rows, flat = [], []
    wet = hydrology().buffer(8.15)
    for info in towns:
        k = info["name"]
        c = geo.Point(centers[k])
        poly = parts[k][0]
        if poly.boundary.distance(c)<5.2 and k not in ISLANDS:
            # Final narrow ridges can cut into an otherwise usable town pad.
            # Only adjust placement, never move the existing province line.
            dry = poly.buffer(-5.65).difference(wet)
            adjusted = nearest_points(c,dry)[1]
            assert adjusted.distance(c)<7., k
            centers[k]=np.round(adjusted.coords[0],4)
            c=geo.Point(centers[k])
        assert poly.contains(c) and poly.boundary.distance(c)>5., k
        neighbors = [other for other in centers if other!=k and
                     poly.boundary.intersection(parts[other][0].boundary).length>.0001]
        rings=[]
        for p in parts[k]:
            ring = np.round(geo.orient_polygons(p,exterior_cw=True).exterior.coords[:-1],4).tolist()
            rings.append(ring)
            flat.append(geo.Polygon(ring))
        rows.append(dict(name=k,area=info["area"],kingdom="Joseon",terrain=info["terrain"],
                         center=centers[k].tolist(),rings=rings,capital=k=="Kaesong",neighbors=neighbors))
    if not geo.coverage_is_valid(flat) or not all(p.is_valid for p in flat):
        raise ValueError("Non-matching edges")
    # Every road can enter the adjoining district without a ferry. Test the
    # actual rounded geometry, leaving space for the width of the road.
    groups = {r["name"]:geo.Polygon(r["rings"][0]) for r in rows}
    for r in rows:
        k = r["name"]
        for n in r["neighbors"]:
            if n < k:
                continue
            clean = groups[k].union(groups[n]).buffer(-.6)
            if not any(poly.contains(geo.Point(centers[k])) and poly.contains(geo.Point(centers[n]))
                       for poly in geo.get_parts(clean)):
                raise ValueError(f"No dry approach from {k} to {n}")
    reachable = {"Kaesong"}
    for _ in mainland:
        for r in rows:
            if r["name"] in reachable:
                reachable.update(r["neighbors"])
    assert reachable == set(mainland)
    assert sum(r["capital"] for r in rows) == 1
    assert min(hydrology().distance(geo.Point(point)) for point in centers.values()) >= 8.
    # Rounding shoreline intersections to four decimals is the only permitted loss.
    assert geo.union_all(flat).symmetric_difference(geo.MultiPolygon(land)).area < .1
    for filename, payload in [("coasts.json", rows),
                              ("geography_seats.json", {k:v.tolist() for k,v in centers.items()})]:
        if check:
            if json.loads((DEST / filename).read_text()) != payload:
                raise ValueError(f"{filename} is stale")
        else:
            dump(DEST / filename, payload)
    print("Korea:", len(rows), "towns,",len(flat),"rings,",sum(len(r['neighbors']) for r in rows)//2,"land borders")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--source", type=Path)
    options.add_argument("--check", action="store_true")
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    if args.source:
        extract(args.source)
    build(args.check)
