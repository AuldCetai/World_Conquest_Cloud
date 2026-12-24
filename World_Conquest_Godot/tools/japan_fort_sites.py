"""Survey one fixed, maximum-tier fort disk per mainland land province.

Run after the shoreline, roads, settlement, district, port, mine and irrigation
bakes. Use the same requirements-import.txt as the mine survey. --check
revalidates every disk and compares the deterministic survey with the game data.
"""
import argparse
import json
import math

import numpy as np
from PIL import Image
import shapely as geo
from shapely.affinity import scale

from japan_lake_water import lake_geometry
from prepare_japan_clearances import DATA, stages
from prepare_japan_harbors import port_bounds
from prepare_japan_irrigation import read, rural_structures
from prepare_japan_mines import EXTENT, HALF_WIDTH, subtract
from prepare_japan_shore_gaps import coast
from prepare_japan_shoreline import sample_dem

OUT = DATA / "fort_sites.json"
RADIUS = 3.1
SHORE = .2
# The two smallest islands have no space outside the full settlement disk.
# When fortified, only the central town sprite uses a quarter-size clearance.
# All district lots, lanes and harbor modules retain their full reservation.
COMPACT = {"JPN-000500", "JPN-000656"}


def reservations(towns, roads):
    # The town disk also encloses any landmark at its largest development.
    for pid, row in towns.items():
        radius = row[4] + .16
        if pid in COMPACT:
            radius = .25 * row[4] + .04
        yield geo.Point(row[2:4]).buffer(radius, quad_segs=32)
    for row in read("building_districts").values():
        yield geo.Point(row[2:4]).buffer(row[4] + .1, quad_segs=32)
    for pid, end in read("district_approaches").items():
        yield geo.LineString([towns[pid][2:4], end]).buffer(.20 if pid in COMPACT else .39)
    for row in roads:
        gap = .10 if {row["from"], row["to"]} & COMPACT else .34
        yield geo.LineString(row["points"]).buffer(.5 * row["width_map_units"] + gap)
    for row in read("bridges")["bridges"]:
        for deck in row["deck_paths"]:
            yield geo.LineString(deck).buffer(.5 * row["width_map_units"] + .32)
    for row in read("rivers")["rivers"]:
        yield geo.LineString(row["points"]).buffer(.5 * row["width_map_units"] + .32)
    for lake in geo.get_parts(lake_geometry(DATA)):
        yield lake.buffer(.77)
    for h in read("harbors")["harbors"]:
        compact = h["province"] in COMPACT
        for box in port_bounds(h):
            yield box.buffer(.09 if compact else .51)
        yield geo.LineString(h["shoreline"]).buffer(.28 * h["scale"])
        yield geo.LineString(h["connector"]).buffer(.19 if compact else .33)
    for site in read("irrigation")["sites"].values():
        yield geo.union_all(list(stages(site))).buffer(.18)
    for site in read("mine_sites")["sites"].values():
        yield geo.Point(site["center"]).buffer(site["radius"] + .16, quad_segs=24)
        if site["road"]:
            yield geo.LineString(site["road"]).buffer(HALF_WIDTH + .14)
    yield scale(geo.Point(1724., 1555.91).buffer(10.3), 1., 1 / 1.24)  # Fuji


def choose(dry, target, roads, dem, has_town):
    # Sample nearby land first. The pole of inaccessibility also finds narrow
    # islands or distant pockets too small to appear in the regular grid.
    pole = geo.maximum_inscribed_circle(dry, tolerance=.004 if dry.area < 80 else .04)
    radius = min(RADIUS, math.floor((pole.length - .014) * 100) / 100)
    if radius <= 0:
        raise ValueError(f"No safe disk near {target}")
    core = dry.buffer(-radius, quad_segs=6)
    window = geo.box(*(target - 40.), *(target + 40.))
    choices = [np.array([pole.coords[0]])]
    step = .95 if radius == RADIUS else max(.09, radius * .24)
    for shape in geo.get_parts(core.intersection(window)):
        if shape.is_empty:
            continue
        x0, y0, x1, y1 = shape.bounds
        x, y = np.mgrid[x0:x1:step, y0:y1:step]
        inside = geo.contains_xy(shape, x, y)
        choices.append(np.column_stack([x[inside], y[inside]]))
    xy = np.vstack(choices).round(5)
    pts = geo.points(xy)
    xy = xy[geo.contains(dry, pts) & ~geo.dwithin(dry.boundary, pts, radius + .005)]
    # Favor a modest rise overlooking a nearby lane and avoid steep crags.
    z = sample_dem(dem, xy, EXTENT)
    probes = xy[:, None, :] + radius * np.array([[1, 0], [-1, 0], [0, 1], [0, -1]])
    slopes = sample_dem(dem, probes.reshape(-1, 2), EXTENT).reshape(-1, 4)
    d_town = np.linalg.norm(xy - target, axis=1)
    (_, road), d_road = roads.query_nearest(geo.points(xy), return_distance=True, all_matches=False)
    score = .007 * np.clip(z, 0., 500.) + .015 * np.clip(z - slopes.mean(axis=1), -75., 100.)
    score -= .015 * np.maximum(np.ptp(slopes, axis=1) - 90., 0.)
    score -= .42 * d_town + .7 * np.minimum(d_town, d_road)
    best = score.argmax()
    p = geo.Point(xy[best])
    goal = geo.Point(target)
    if not has_town or d_road[best] < d_town[best]:
        goal = geo.Point(geo.shortest_line(p, roads.geometries[road[best]]).coords[-1])
    angle = math.atan2(p.x - goal.x, goal.y - p.y)
    return {"point": xy[best].tolist(), "radius": radius, "angle": round(angle, 6)}


def approaches(sites, rows, towns, roads, land):
    # Keep every surveyed pad and its gate direction fixed. Only add a lane
    # when the existing gate faces the nearest public road across dry ground.
    # Road strips are deliberately absent here so the last point can meet
    # their center line. Bridges and all other objects retain full protection.
    obstacles = geo.STRtree([*reservations(towns, []), *rural_structures()])
    banks = land.boundary
    geo.prepare(banks)
    centers = geo.points([s["point"] for s in sites.values()])
    forts = geo.STRtree(centers)
    radii = np.array([s["radius"] for s in sites.values()])
    lanes = []
    gap = .14  # Includes the .11 half-width of the shadow.
    for i, (pid, site) in enumerate(sites.items()):
        if not rows[pid].get("habitable"):
            continue
        point = np.array(site["point"])
        bearing = np.array([-math.sin(site["angle"]), math.cos(site["angle"])])
        endpoint = geo.shortest_line(centers[i], roads.geometries[roads.nearest(centers[i])])
        delta = np.array(endpoint.coords[-1]) - point
        reach = .8 * site["radius"]
        length = endpoint.length - reach
        if length > 6. or np.dot(delta, bearing) < endpoint.length - .0001:
            continue
        start = point + reach * bearing
        end = point + delta
        t = np.linspace(0., 1., 9 if length > 1.4 else 2)[:, None]
        straight = start + t * (end - start)
        normal = np.array([-bearing[1], bearing[0]])
        bend = np.sin(np.pi * t) ** 2 * normal * length * .078
        for side in ((1, -1) if length > 1.4 else (0,)):
            xy = (straight + side * bend).round(6)
            path = geo.LineString(xy)
            if not land.contains(path) or geo.dwithin(banks, path, SHORE + gap):
                continue
            if len(obstacles.query(path, predicate="dwithin", distance=gap)):
                continue
            near = forts.query(path, predicate="dwithin", distance=RADIUS + gap)
            near = near[near != i]
            if np.any(geo.distance(centers[near], path) <= radii[near] + gap):
                continue
            if any(geo.dwithin(path, other, 2 * gap) for other in lanes):
                continue
            site["path"] = xy.tolist()
            lanes.append(path)
            break
    print("Gate lanes", len(lanes))


def bake():
    rows = read("map")["provinces"]
    rings = read("polygons")["polygons"]
    towns = read("settlement_sites")
    edges = read("roads")["edges"]
    obstacles = geo.STRtree(list(reservations(towns, edges)))
    roads = geo.STRtree([geo.LineString(e["points"]) for e in edges])
    land = coast()
    islands = geo.STRtree(geo.get_parts(land))
    with Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")) as grid:
        dem = np.asarray(grid, dtype=float) - 12000
    sites = {}
    for pid, row in sorted(rows.items()):
        if row.get("water"):
            continue
        province = geo.union_all([geo.Polygon(r) for r in rings[pid] if len(r) >= 3])
        ids = islands.query(province, predicate="intersects")
        ground = geo.union_all(geo.intersection(islands.geometries[ids], province)).buffer(0)
        dry = subtract(ground.buffer(-SHORE), obstacles)
        # The two impassable ridges have no settlement, use the province marker.
        target = towns[pid][2:4] if pid in towns else [row["x"], row["y"]]
        if dry.is_empty:
            raise ValueError(f"No dry ground in {pid}")
        # A province can span multiple islands. Prefer the inhabited one
        # where it has room for a readable fort, even at a smaller scale.
        if pid in towns and ground.geom_type == "MultiPolygon":
            for part in geo.get_parts(ground):
                if part.contains(geo.Point(target)):
                    local = dry.intersection(part)
                    if not local.buffer(-1.25).is_empty:
                        dry = local
                    break
        site = choose(dry, np.array(target), roads, dem, pid in towns)
        if pid in COMPACT:
            site["town"] = True
        point, radius = geo.Point(site["point"]), site["radius"]
        if (not ground.contains(point) or ground.boundary.distance(point) < radius + SHORE
                or len(obstacles.query(point, predicate="dwithin", distance=radius))):
            raise ValueError(f"{pid} failed fort clearance")
        sites[pid] = site
    if not towns.keys() <= sites.keys():
        raise ValueError(f"Missing towns: {towns.keys() - sites.keys()}")
    radii = np.array([s["radius"] for s in sites.values()])
    centers = geo.points([s["point"] for s in sites.values()])
    i, j = geo.STRtree(centers).query(centers, predicate="dwithin", distance=2 * RADIUS)
    if np.any((i < j) & (geo.distance(centers[i], centers[j]) <= radii[i] + radii[j])):
        raise ValueError("Overlapping forts")
    approaches(sites, rows, towns, roads, land)
    print("Sites", len(sites), "towns", len(towns), "full size", sum(radii == RADIUS),
          ">=2.45", sum(radii >= 2.45), "smallest", min(radii), "conflicts 0")
    return sites


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = (json.dumps(bake(), separators=(",", ":"), allow_nan=False) + "\n").encode()
    if args.check:
        if payload != OUT.read_bytes():
            raise SystemExit("Obsolete fort survey. Regenerate fort_sites.json.")
    else:
        OUT.write_bytes(payload)
