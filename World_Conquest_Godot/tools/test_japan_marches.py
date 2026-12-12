"""Validate shipped Japan marches against the map, dry roads and river decks.

Independent of the march baker and path search. Run with tools/requirements-import.txt.
"""
from collections import defaultdict
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import struct

import shapely
from shapely.geometry import LineString, Point, Polygon


SCENARIO = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"
XY = struct.Struct("<ff")
U32 = struct.Struct("<I")
# At 3000 map units the Float32 spacing is 0.000244. Allow one step on
# either shore after quantization, below a hundredth of a pixel at 16x.
SHORE_TOLERANCE = .0005


def read(name):
    return json.loads((SCENARIO / name).read_bytes())


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def packed(point):
    return XY.unpack(XY.pack(*point))


def parse_cache(digest):
    stream = BytesIO((SCENARIO / "march_routes.bin").read_bytes())
    check(stream.read(4) == b"JMR1", "Unexpected march format")
    check(stream.read(64).decode() == digest, "March cache uses stale roads")
    count, = U32.unpack(stream.read(4))
    routes = {}
    for _ in range(count):
        size, = U32.unpack(stream.read(4))
        a, b = stream.read(size).decode().split("|")
        check(a < b and (a, b) not in routes, f"Duplicate or reversed pair {a}/{b}")
        vertices, = U32.unpack(stream.read(4))
        points = list(XY.iter_unpack(stream.read(vertices * XY.size)))
        check(len(points) == vertices and vertices >= 2, f"Short path {a}/{b}")
        check(all(math.isfinite(x) and math.isfinite(y) for x, y in points), f"Invalid point {a}/{b}")
        routes[a, b] = points
    check(not stream.read(1), "Extra data at end of march file")
    return routes


def geometry(provinces):
    raw = read("polygons.json")["polygons"]
    polygons = [Polygon(ring) for pid, rings in raw.items() if not provinces[pid].get("water")
                for ring in rings if len(ring) >= 3]
    # Close subpixel gaps between independently rounded borders before
    # classifying islands. Authored lake holes are also closed for sea travel.
    land = shapely.union_all(polygons).buffer(.002).buffer(-.002)
    solid = shapely.union_all([Polygon(p.exterior) for p in shapely.get_parts(land)])
    lakes = shapely.union_all([shapely.geometry.shape(feature["geometry"])
                               for name in ("natural_earth_lakes", "historical_lakes")
                               for feature in read(f"source_geography/{name}.geojson")["features"]])
    return land.difference(lakes), solid


def road_index(roads, nodes, dry):
    # Index both orientations of each entire edge. Matching just individual
    # points would allow shortcuts through a bend or a disconnected junction.
    lookup = {}
    for edge in roads["edges"]:
        points = [packed(p) for p in edge["points"]]
        check(points[0] == nodes[edge["from"]] and points[-1] == nodes[edge["to"]],
              f"Disconnected edge {edge['id']}")
        check(dry.covers(LineString(points)), f"Road enters lake or sea {edge['id']}")
        for path in (points, points[::-1]):
            key = path[0], path[1]
            check(key not in lookup, f"Ambiguous directed edge {edge['id']}")
            lookup[key] = path
    return lookup


def walk(points, lookup, pair):
    pos = 0
    check(len(points) > 1, f"Empty land approach {pair}")
    while pos < len(points) - 1:
        path = lookup.get((points[pos], points[pos + 1]))
        check(path and path == points[pos:pos + len(path)], f"Off road {pair}, vertex {pos}")
        pos += len(path) - 1


def validate_routes(routes, pairs, sites, roads, dry, solid):
    check(set(routes) == pairs, f"Wrong neighbour pairs {set(routes) ^ pairs}")
    nodes = {n["id"]: packed(n["point"]) for n in roads["nodes"]}
    check({n["id"] for n in roads["nodes"] if n["kind"] == "town"} == sites.keys(),
          "Every playable province needs exactly one town")
    islands = shapely.STRtree(shapely.get_parts(dry))
    masses = {}
    for pid, site in sites.items():
        # Roads store five decimal places, settlement anchors six.
        check(nodes[pid] == packed([round(v, 5) for v in site[2:4]]), f"Town moved {pid}")
        mass = islands.query(Point(nodes[pid]), predicate="within")
        check(len(mass) == 1, f"Town not on one island {pid}")
        masses[pid] = mass[0]
    lookup = road_index(roads, nodes, dry.buffer(SHORE_TOLERANCE))
    crossings = 0
    intrusion = 0.
    for pair, points in routes.items():
        a, b = pair
        check(points[0] == nodes[a] and points[-1] == nodes[b], f"Wrong march endpoints {pair}")
        if masses[a] == masses[b]:
            walk(points, lookup, pair)
            continue
        crossings += 1
        left, right = nodes["landing:" + a], nodes["landing:" + b]
        check(points.count(left) == 1 and points.count(right) == 1, f"Missing or repeated landing {pair}")
        i, j = points.index(left), points.index(right)
        check(j > i + 2, f"Missing sea leg {pair}")
        walk(points[:i+1], lookup, pair)
        walk(points[j:], lookup, pair)
        sailing = LineString(points[i+1:j])
        check(sailing.is_simple and sailing.length > 0., f"Invalid strait {pair}")
        overlap = sailing.intersection(solid).length
        intrusion = max(intrusion, overlap)
        check(overlap <= SHORE_TOLERANCE, f"Sea leg crosses land {pair}")
        for ramp, shore in ((left, points[i+1]), (right, points[j-1])):
            check(dry.contains(Point(ramp)) and math.dist(ramp, shore) < .55, f"Invalid ramp {pair}")
            check(Point(shore).distance(solid.boundary) < SHORE_TOLERANCE, f"Detached shore {pair}")
    return {"pairs": len(routes), "straits": crossings, "land_pairs": len(routes) - crossings,
            "vertices": sum(len(points) for points in routes.values()), "max_sea_intrusion": intrusion}


def check_water(roads, sites, dry, digest):
    rivers = read("rivers.json")["rivers"]
    centerlines = [LineString(r["points"]) for r in rivers]
    channels = [line.buffer(r["width_map_units"] * .5, quad_segs=12)
                for line, r in zip(centerlines, rivers)]
    banks = shapely.STRtree(channels)
    river_index = shapely.STRtree(centerlines)
    bridges = read("bridges.json")
    check(bridges["provenance"]["source_sha256"]["roads.json"] == digest, "Stale bridge deck geometry")
    decks = defaultdict(list)
    for bridge in bridges["bridges"]:
        for rid in bridge["road_ids"]:
            decks[rid].extend(LineString(path).buffer(.00001) for path in bridge["deck_paths"])
    crossings = 0
    longest = 0.
    for edge in roads["edges"]:
        road = LineString(edge["points"])
        near = banks.query(road, predicate="intersects")
        if not len(near):
            continue
        wet = road.intersection(shapely.union_all(banks.geometries[near]))
        for span in shapely.get_parts(wet):
            if span.length < .00001:
                continue
            rid = edge["id"]
            hits = river_index.query(span, predicate="intersects")
            check(len(hits), f"Road follows a wet bank without crossing the river {rid}")
            check(any(d.covers(span) for d in decks[rid]), f"Unbridged wet road {rid}")
            # A transverse crossing takes one river width. A tangent running
            # downstream for more than two widths is a misplaced road.
            width = sum(rivers[i]["width_map_units"] for i in hits)
            check(span.length <= 2 * width, f"Road runs along channel {rid}")
            crossings += 1
            longest = max(longest, span.length)
    towns = [Point(v[2:4]) for v in sites.values()]
    river_clearance = min(p.distance(channels[banks.nearest(p)]) for p in towns)
    coast_clearance = min(p.distance(dry.boundary) for p in towns)
    check(river_clearance >= 2.5 and coast_clearance > 1., "Town too close to open water")
    return {"towns": len(towns), "river_crossings": crossings, "max_wet_span": longest,
            "town_river_clearance": river_clearance, "town_lake_or_sea_clearance": coast_clearance}


def main():
    provinces = read("map.json")["provinces"]
    playable = {pid for pid, province in provinces.items() if province.get("habitable") and not province.get("water")}
    sites = read("settlement_sites.json")
    check(playable == sites.keys(), "Missing or extra town sites")
    pairs = {tuple(sorted((pid, other))) for pid in playable
             for other in provinces[pid]["neighbors"] if other in playable and other != pid}
    roads = read("roads.json")
    digest = hashlib.sha256((SCENARIO / "roads.json").read_bytes()).hexdigest()
    dry, solid = geometry(provinces)
    report = validate_routes(parse_cache(digest), pairs, sites, roads, dry, solid)
    report.update(check_water(roads, sites, dry, digest))
    for other in ("world_1400", "north_america"):
        check(not (SCENARIO.parent / other / "march_routes.bin").exists(), f"Japan-only cache leaked to {other}")
    print(json.dumps({"ok": True, **report}))


if __name__ == "__main__":
    main()
