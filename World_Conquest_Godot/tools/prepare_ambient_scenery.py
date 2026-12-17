"""Bake decorative water/traffic placements; never modify campaign geography.

Uses existing province coastlines, measured lakes and retained scenery roads.
Run offline with the regional-scenery Python requirements. No network access.
"""
import hashlib
import json
import math
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely
from shapely.geometry import LineString, Point, Polygon

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parts(geometry):
    if geometry.geom_type == "Polygon":
        return [geometry]
    return [p for child in getattr(geometry, "geoms", []) for p in parts(child)]


def bake(mid):
    folder = ROOT / "data/scenarios" / mid
    world = read(folder / "map.json")
    polygons = read(folder / "polygons.json")["polygons"]
    objects = read(folder / "scenery/objects.json")
    width, height = world["width"], world["height"]
    lakes = shapely.from_wkt(read(folder / "scenery/hydrology.json")["lakes_wkt"])
    # Keep inland lakes out of ocean fauna routes and the wave pass.
    mask = Image.new("L", (3072, round(height * 3072 / width)))
    pen = ImageDraw.Draw(mask)
    sx, sy = mask.width / width, mask.height / height
    for pid, row in world["provinces"].items():
        if row.get("water"):
            continue
        for ring in polygons[pid]:
            if len(ring) >= 3:
                pen.polygon([(x*sx, y*sy) for x, y in ring], fill=255)
    for poly in parts(lakes):
        pen.polygon([(x*sx, y*sy) for x, y in poly.exterior.coords], fill=255)
    target = ROOT / "assets/terrain" / mid / "sea_coverage.png"
    mask.save(target)
    coastline = shapely.STRtree([Polygon(ring).simplify(.03, preserve_topology=True)
        for pid, row in world["provinces"].items() if not row.get("water")
        for ring in polygons[pid] if len(ring) >= 3] + parts(lakes))
    safe_land = np.asarray(mask.filter(ImageFilter.MinFilter(5))) > 0
    def clearance(x, y):
        if x < 0 or y < 0 or x >= width or y >= height:
            return 0
        point = Point(x,y)
        return point.distance(coastline.geometries[coastline.nearest(point)])
    pods, flights = [], []
    for y in range(60, height-45, 80):
        for x in range(45, width-45, 80):
            distance = clearance(x, y)
            if distance > 75 or distance < 18:
                continue
            bearing = ((x * 17 + y * 31) % 628) / 100
            a, b = 11., 6.
            route = LineString([(x + a*math.sin(t)*math.cos(bearing) - b*math.cos(t)*math.sin(bearing),
                                 y + a*math.sin(t)*math.sin(bearing) + b*math.cos(t)*math.cos(bearing))
                                for t in np.linspace(0, 2*math.pi, 65)])
            if any(clearance(px, py) < 7 for px, py in route.coords):
                continue
            pods.append([[x, y], bearing, a, b, (x+y) % 29, .92, False])
            flights.append([[x, y], bearing, 4.7, (x+y) % 38, 5, 42., bearing])
    # Geographic spacing, rather than one pod per province. Bound draw resources.
    pods = pods[::max(1, math.ceil(len(pods)/64))][:64]
    flights = flights[::max(1, math.ceil(len(flights)/64))][:64]
    roads = []
    road_provinces = []
    stride = max(1, math.ceil(len(objects["roads"])/256))
    for row in objects["roads"][::stride]:
        route = LineString(row["points"])
        samples = [route.interpolate(t, normalized=True) for t in np.linspace(0, 1, 96)]
        if route.length < 2 or route.length > 85 or any(
            not safe_land[min(mask.height-1,max(0,int(p.y*sy))),min(mask.width-1,max(0,int(p.x*sx)))] for p in samples):
            continue
        roads.append([[round(p.x, 5), round(p.y, 5)]
                      for p in samples])
        road_provinces.append([row["a"], row["b"]])
    # Fishing hulls require an actual coastal land province AND a mapped sea
    # province at the offshore anchor. No invisible-island harbors are invented.
    sea_ids = [pid for pid, row in world["provinces"].items() if row.get("water")]
    sea_shapes, sea_owners = [], []
    for pid in sea_ids:
        for ring in polygons[pid]:
            if len(ring) >= 3:
                sea_shapes.append(Polygon(ring))
                sea_owners.append(pid)
    sea_index = shapely.STRtree(sea_shapes)
    fishing = {}
    for row in objects["harbors"]:
        pid = row["province"]
        if not any(n in sea_ids for n in world["provinces"][pid]["neighbors"]):
            continue
        x, y = row["point"]
        for angle in np.linspace(0, 2*math.pi, 16, endpoint=False):
            px, py = x+5*math.cos(angle), y+5*math.sin(angle)
            if not 1.5 < clearance(px, py) < 7:
                continue
            sea_hits = sea_index.query(Point(px, py), predicate="intersects")
            if len(sea_hits):
                fishing[pid] = [[round(px,5), round(py,5), round(angle,5), sea_owners[sea_hits[0]]]]
                break
    path = folder / "scenery/wagon_routes.bin"
    path.write_bytes(struct.pack("<II", 96, len(roads)) + np.asarray(roads, dtype="<f4").tobytes())
    config = {"schema": 1, "map_id": mid, "world_size": [width, height],
        "source_sha256": {name: digest(folder / name) for name in
            ("map.json", "polygons.json", "scenery/objects.json", "scenery/hydrology.json")},
        "coverage": "res://assets/terrain/" + mid + "/sea_coverage.png",
        "coverage_sha256": digest(target),
        "cart_routes": "res://data/scenarios/" + mid + "/scenery/wagon_routes.bin",
        "cart_routes_sha256": digest(path), "whale_pods": pods, "bird_flights": flights,
        "cart_count": len(roads), "cart_provinces": road_provinces,
        "fishing": fishing,
        "notes": "Decorative fauna and road traffic, not simulation actors."}
    (folder / "scenery/ambient.json").write_text(json.dumps(config, separators=(",", ":")), encoding="utf-8")
    print(mid, "pods", len(pods), "flights", len(flights), "carts", len(roads), "mask", mask.size, flush=True)


if __name__ == "__main__":
    for name in ("world_1400", "north_america"):
        bake(name)
