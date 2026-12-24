"""Bake one hillside mine and a curved approach to the local road network.

Run after roads, shoreline, districts, harbours, irrigation, trees and countryside.
Uses tools/requirements-import.txt. --check repeats the terrain and scenery survey.
"""
import argparse
import json
import math
from collections import Counter

import numpy as np
import shapely
from PIL import Image
from shapely.affinity import scale
from shapely.geometry import LineString, Point, Polygon

from japan_lake_water import lake_geometry
from prepare_japan_harbors import port_bounds
from prepare_japan_clearances import DATA, GAP, CORNERS, batches, stages
from prepare_japan_irrigation import Survey, read
from prepare_japan_shoreline import sample_dem

OUT = DATA / "mine_sites.json"
EXTENT = (3000, 2400)
RADIUS = 3.65
HALF_WIDTH = .17
# Two non-mining island provinces can contain district mines in old saves.
# Their only spare hillside plots are cut off from the existing road network.
LEGACY_ONLY = {"JPN-000176", "JPN-000317"}
UNSUITABLE = {"JPN-000500", "JPN-000656"}


def coast():
    """Reconstruct the projected waterline between paired shore mesh vertices."""
    manifest = read("shoreline")
    rows = np.fromfile(DATA / "shoreline_mesh.bin", dtype="<f4", offset=16,
                       count=manifest["vertices"] * 8).reshape(-1, 2, 8).astype(float)
    a, b = rows[:, 0], rows[:, 1]
    points = a[:, :2] + (b[:, :2] - a[:, :2]) * (a[:, 2] / (a[:, 2] - b[:, 2]))[:, None]
    edges = []
    start = 0
    for row in manifest["rings"]:
        end = start + row["points"]
        if row["kind"] == "sea":
            edges.append(Polygon(points[start:end]))
        start = end + 1
    if start != len(points):
        raise ValueError("Invalid shoreline mesh")
    return shapely.STRtree(edges)


def subtract(ground, obstacles):
    used = obstacles.query(ground, predicate="intersects")
    if len(used):
        return ground.difference(shapely.union_all(obstacles.geometries[used]))
    return ground


def track_barriers():
    # Allow short approaches through the home town to join its actual street.
    # The town's future industrial district still needs its whole reservation.
    towns = read("settlement_sites")
    for row in read("building_districts").values():
        yield Point(row[2:4]).buffer(row[4]+.08, quad_segs=18)
    for pid, end in read("district_approaches").items():
        yield LineString([towns[pid][2:4], end]).buffer(.20)
    yield lake_geometry(DATA).buffer(.7)
    for h in read("harbors")["harbors"]:
        for box in port_bounds(h):
            yield box.buffer(.20)
        yield LineString(h["connector"]).buffer(.22)
    for bridge in read("bridges")["bridges"]:
        for path in bridge["deck_paths"]:
            yield LineString(path).buffer(.5*bridge["width_map_units"]+.15)
    for _, _, points, axes, tiles in batches():
        if tiles is not None:
            fixed = (tiles >= 8) & (tiles != 14)
            yield from shapely.polygons(points[fixed, None, :] + CORNERS @ axes[fixed])


def reserve():
    # Reuse the irrigation survey's full-build town, roadway, bridge, port,
    # lake, inn and roadside reservations, even in a fresh campaign.
    survey = Survey()
    works = [shapely.union_all(list(stages(site))).buffer(.18)
             for site in read("irrigation")["sites"].values()]
    works.append(scale(Point(1724., 1555.91).buffer(10.3), 1., 1/1.24))
    obstacles = shapely.STRtree([*survey.avoid.geometries, *survey.water, *works])
    barriers = shapely.STRtree([*survey.water, *works, *track_barriers()])
    network = shapely.STRtree([LineString(e["points"]) for e in read("roads")["edges"]])
    islands = coast()
    for pid, region in sorted(survey.land.items()):
        # Clip to both the political outline and the smooth rendered coast.
        ids = islands.query(region, predicate="intersects")
        ground = shapely.union_all([region.intersection(islands.geometries[i]) for i in ids])
        ground = ground.buffer(-.35, quad_segs=6)
        dry = subtract(ground, obstacles)
        if dry.is_empty:
            continue
        free = subtract(ground, barriers).buffer(-(HALF_WIDTH + GAP + .025))
        lines = []
        for i in sorted(network.query(free, predicate="intersects")):
            clipped = network.geometries[i].intersection(free)
            lines.extend(line for line in shapely.get_parts(clipped)
                         if line.geom_type == "LineString" and line.length > .02)
        # Discard inaccessible islets and the far side of uncrossable rivers.
        if pid not in LEGACY_ONLY:
            connected = [p for p in shapely.get_parts(free)
                         if network.query(p, predicate="intersects").size]
            dry = shapely.union_all([p for p in shapely.get_parts(dry)
                                     if any(p.intersects(c) for c in connected)])
        shapely.prepare(free)
        yield pid, dry, free, np.array(lines)


def trace(site, free, lines, town):
    # The loading yard points towards local +Y. Project onto nearby segments,
    # also trying points a little farther along the road to skirt obstacles.
    r, a = site["radius"], site["angle"]
    down = np.array([-math.sin(a), math.cos(a)])
    center = np.array(site["center"])
    start = center + .72*r*down - .15*r*down[::-1]*[1,-1]
    near = shapely.line_locate_point(lines, Point(start))
    at = near[:,None] + np.array([0.,-1.6,1.6,-4.,4.,-7.5,7.5,-12.,12.])
    q = shapely.line_interpolate_point(lines[:,None], at.clip(0.,shapely.length(lines)[:,None]))
    ends = np.unique(shapely.get_coordinates(q), axis=0)
    delta = ends-start
    dist = np.linalg.norm(delta, axis=1)
    direction = delta / dist[:,None]
    front = direction @ down
    away = np.linalg.norm(ends-town[2:4],axis=1)
    rank = dist + 2.5*r*(1.-front) + (away<town[4]+.1)*9.
    order = np.argsort(rank, kind="stable")[:24]
    order = order[front[order]>-.58]
    if not len(order):
        return None
    dist, direction, ends = dist[order], direction[order], ends[order]
    # Cubic tracks leave the yard tangentially and lose grade in a shallow bend.
    side = direction[:,::-1]*[1,-1]
    reach = np.maximum(.36*r, np.minimum(dist*.45, 2.3*r))
    tangent = down + direction*.50
    c1 = start + reach[:,None]*tangent / np.linalg.norm(tangent, axis=1)[:,None]
    variants = np.array([.17,-.17,.0])
    c2 = ends[:,None,:] - dist[:,None,None]*(direction[:,None,:]*.32 + side[:,None,:]*variants[None,:,None])
    t = np.linspace(0.,1.,28)[:,None]
    p = (start*(1-t)**3 + c1[:,None,None,:]*(3*t*(1-t)**2)
         + c2[:,:,None,:]*(3*t**2*(1-t)) + ends[:,None,None,:]*t**3)
    p = p.reshape(-1,len(t),2).round(4)
    d = p[:,1:] - p[:,:-1]
    ds = np.linalg.norm(d,axis=2)
    d /= np.maximum(ds[:,:,None],.0001)
    bend = (d[:,1:]*d[:,:-1]).sum(axis=2).min(axis=1)
    xy = p-center
    radial = np.linalg.norm(xy,axis=2)
    good = (bend>math.cos(.36)) & (radial[:,1:].min(axis=1)>r*.73)
    good &= (((xy[:,1:]*d).sum(axis=2)>0.) | (radial[:,1:] > r+.10)).all(axis=1)
    candidates = np.flatnonzero(good)
    possible = shapely.linestrings(p[candidates])
    safe = shapely.covers(free, possible) & shapely.is_simple(possible)
    if not safe.any():
        return None
    candidates = candidates[safe]
    town_dist = shapely.distance(possible[safe], Point(town[2:4]))
    cost = ds[candidates].sum(axis=1) + (1.-bend[candidates])*50. + (town_dist<town[4])*12.
    cost += (candidates%3==2)*.7
    winner = p[candidates[cost.argmin()]]
    # Finish on the first carriageway when two streets converge at a fork.
    path = LineString(winner)
    hits = shapely.get_coordinates(shapely.intersection(lines, path))
    if len(hits):
        along = shapely.line_locate_point(path, shapely.points(hits))
        limit = along.min()
        if limit < path.length-.001:
            stations = np.r_[0.,np.linalg.norm(np.diff(winner,axis=0),axis=1).cumsum()]
            winner = np.vstack([winner[stations<limit-.0003], hits[along.argmin()].round(4)])
    return winner.tolist()


def choose(dry, town, dem, route):
    # Prefer broad working sites. The pole keeps narrow islands usable even
    # when the grid misses a small strip between a road and the coast.
    pole = shapely.maximum_inscribed_circle(dry, tolerance=.025)
    radius = min(RADIUS, math.floor((pole.length-.015)*100)/100)
    while radius > .4:
        site = on_slope(dry, town, dem, pole.coords[0], radius, route)
        if site:
            return site
        # A tiny island's largest inscribed circle can sit right on a ridge
        # or on low ground omitted by the DEM. Try a more compact site.
        radius = round(radius * .93, 2)
    raise ValueError(f"No uphill site near {town}")


def on_slope(dry, town, dem, pole, radius, route):
    core = dry.buffer(-radius, quad_segs=8)
    choices = [np.array([pole])]
    step = 1.15 if radius == RADIUS else max(.05, radius*.20)
    for shape in shapely.get_parts(core):
        if shape.is_empty:
            continue
        x0, y0, x1, y1 = shape.bounds
        x, y = np.mgrid[x0:x1:step, y0:y1:step]
        inside = shapely.contains_xy(shape, x, y)
        choices.append(np.column_stack([x[inside], y[inside]]))
    xy = np.vstack(choices).round(4)
    # The inward offset can round a tight concavity. Certify the radius
    # against the original boundary before considering any elevation score.
    near = shapely.dwithin(dry.boundary, shapely.points(xy), radius+.003)
    xy = xy[~near]
    z = sample_dem(dem, xy, EXTENT)
    reach = radius * .68
    dx = np.array([reach, 0.])
    dy = dx[::-1]
    gx = sample_dem(dem, xy+dx, EXTENT) - sample_dem(dem, xy-dx, EXTENT)
    gy = sample_dem(dem, xy+dy, EXTENT) - sample_dem(dem, xy-dy, EXTENT)
    angle = np.arctan2(gx, -gy)
    up = np.column_stack([np.sin(angle), -np.cos(angle)])
    back = sample_dem(dem, xy+reach*up, EXTENT)
    front = sample_dem(dem, xy-reach*up, EXTENT)
    fit = (z < 1850) & (back > z) & (z > front) & (front >= 0)
    if not fit.any():
        # Near a bend or a spur, try the diagonals along the same flank.
        xy = np.repeat(xy, 16, axis=0)
        z = np.repeat(z, 16)
        angle = np.tile(np.arange(-8,8) * (np.pi/8), len(angle))
        up = np.column_stack([np.sin(angle), -np.cos(angle)])
        back = sample_dem(dem, xy+reach*up, EXTENT)
        front = sample_dem(dem, xy-reach*up, EXTENT)
        fit = (z < 1850) & (back > z) & (z > front) & (front >= 0)
        if not fit.any():
            return None
    slope = (back-front) / (2*reach)
    # Seek stone shoulders with a higher rear face and a lower loading yard.
    # Favour the local hill over a remote peak or the bottom of a ravine.
    score = np.minimum(slope, 105.) - .55*np.maximum(slope-125., 0.)
    score += .16*np.minimum(np.minimum(back-z, z-front), 130.)
    score += .035*np.minimum(z, 730.) - .22*np.maximum(back-1750., 0.)
    score -= .39*np.linalg.norm(xy-town, axis=1)
    score[~fit] = -np.inf
    # Try spatially distinct shoulders. A long detour to the nearest street
    # should lose to a similar site closer to the same settlement.
    ordered = []
    bins = set()
    for i in np.argsort(-score,kind="stable"):
        if not fit[i]:
            break
        cell = (*np.floor(xy[i]/max(.5,radius*.7)), round(angle[i]))
        if cell in bins:
            continue
        bins.add(cell)
        ordered.append(i)
        if len(ordered) == 35:
            break
    best, shortest = None, math.inf
    for i in ordered:
        site = {"center": xy[i].tolist(), "radius": radius,
                "angle": round(float(angle[i]), 6), "elevation": round(z[i])}
        if route(site):
            if not site["road"]:
                return site
            cost = LineString(site["road"]).length + (score[ordered[0]]-score[i])*.10
            if cost < shortest:
                best, shortest = site, cost
                if shortest < 12.:
                    return site
    if best:
        return best
    # A shoulder opening away from the main route may still connect if its
    # entrance turns along another real uphill/downhill line on the same spur.
    angles = np.arange(-8,8)*(np.pi/8)
    d = np.column_stack([np.sin(angles),-np.cos(angles)])*reach
    peaks = sample_dem(dem,(xy[ordered,None,:]+d).reshape(-1,2),EXTENT).reshape(-1,len(angles))
    feet = np.roll(peaks,8,axis=1)
    local_z = z[ordered,None]
    i, j = np.nonzero((peaks>local_z) & (local_z>feet) & (feet>=0.))
    bins.clear()
    for k in np.argsort((feet-peaks)[i,j],kind="stable"):
        a, b = ordered[i[k]], j[k]
        cell = (*np.floor(xy[a]/max(.4,radius*.6)), round(b*.45))
        if cell in bins:
            continue
        bins.add(cell)
        site = {"center":xy[a].tolist(), "radius":radius,
                "angle":round(float(angles[b]),6), "elevation":round(z[a])}
        if route(site):
            return site
        if len(bins) == 40:
            break
    return None


def clearance(sites):
    pids = list(sites)
    centers = shapely.points([site["center"] for site in sites.values()])
    radii = np.array([site["radius"] for site in sites.values()])
    index = shapely.STRtree(centers)
    roads = [LineString(site["road"]) if site["road"] else LineString() for site in sites.values()]
    lanes = shapely.STRtree(roads)
    result = {pid: [{}] for pid in pids}
    counts = Counter()
    for kind, offset, points, axes, tiles in batches():
        quads = shapely.polygons(points[:, None, :] + CORNERS @ axes)
        local, matches = index.query(quads, predicate="dwithin", distance=RADIUS+GAP)
        inside = shapely.distance(quads[local], centers[matches]) <= radii[matches] + GAP
        # A crown can touch both the apron and the approach. One visibility
        # delta per instance means one removal also restores it exactly once.
        on_road, lane_ids = lanes.query(quads, predicate="dwithin", distance=HALF_WIDTH+GAP)
        hit = set(zip(local[inside], matches[inside]))
        hit.update(zip(on_road, lane_ids))
        for i, j in sorted(hit):
            pid = pids[j]
            row = result[pid][0]
            if tiles is not None and tiles[i] >= 8 and tiles[i] != 14:
                raise ValueError(f"{pid} crosses permanent lot {kind} {i}")
            if kind == "trees":
                row.setdefault("trees", []).append(offset + int(i))
            else:
                row.setdefault("country", {}).setdefault(kind, []).append(int(i))
            counts[kind.split(":")[0]] += 1
    print("Masked scenery", dict(counts))
    return result


def bake():
    towns = read("settlement_sites")
    with Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")) as grid:
        dem = np.asarray(grid, dtype=float) - 12000
    sites = {}
    for pid, dry, free, lines in reserve():
        def route(row):
            row["road"] = [] if pid in LEGACY_ONLY else trace(row, free, lines, towns[pid])
            return row["road"] is not None

        site = choose(dry, towns[pid][2:4], dem, route)
        center = Point(site["center"])
        if not dry.contains(center) or center.distance(dry.boundary) < site["radius"]:
            raise ValueError(f"{pid} failed site clearance")
        sites[pid] = site
    if set(towns) - set(sites) != UNSUITABLE:
        raise ValueError(f"Unexpected exclusions: {set(towns) - set(sites)}")
    print("Sites", len(sites), "full size", sum(v["radius"] == RADIUS for v in sites.values()),
          "roads", sum(bool(v["road"]) for v in sites.values()))
    return {"schema": 1, "sites": sites, "clearance": clearance(sites)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = (json.dumps(bake(), separators=(",", ":"), allow_nan=False) + "\n").encode()
    if args.check:
        if payload != OUT.read_bytes():
            raise SystemExit("Obsolete mine survey. Regenerate mine_sites.json.")
    else:
        OUT.write_bytes(payload)
