"""Bake bounded building plots from the same land polygons used by the game."""
import json
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, Polygon, box

ROOT = Path(__file__).resolve().parents[1]


def bake(folder):
    world = json.loads((folder / "map.json").read_text(encoding="utf-8"))
    polygons = json.loads((folder / "polygons.json").read_text(encoding="utf-8"))["polygons"]
    sites_path = folder / "settlement_sites.json"
    towns = json.loads(sites_path.read_text()) if sites_path.exists() else {}
    river_file = folder / "rivers.json"
    banks = [LineString(r["points"]).buffer(r["width_map_units"] * .5 + .35)
             for r in json.loads(river_file.read_text())["rivers"]] if river_file.exists() else []
    rivers = shapely.STRtree(banks)
    districts = {}
    for pid, p in world["provinces"].items():
        if not p.get("habitable") or p.get("water") or p.get("impassable"):
            continue
        x, y = towns[pid][2:4] if pid in towns else (p["x"], p["y"])
        town = Point(x, y)
        shapes = [Polygon(ring) for ring in polygons.get(pid, []) if len(ring) >= 3]
        if not shapes:
            continue
        # Use the town's connected mainland or island even in an archipelago.
        shape = min(shapes, key=lambda s: (s.distance(town), -s.area))
        if not shape.is_valid:
            shape = shapely.make_valid(shape)
        if not shape.covers(town):
            nearest = shapely.shortest_line(town, shape)
            x, y = nearest.coords[-1]
        local = shape.intersection(box(x-24, y-24, x+24, y+24))
        nearby = rivers.query(local, predicate="intersects")
        if len(nearby):
            local = local.difference(shapely.union_all([banks[i] for i in nearby]))
        parts = [g for g in shapely.get_parts(local) if g.geom_type in ("Polygon", "MultiPolygon") and g.area > 0]
        if not parts:
            continue
        interior = min(parts, key=lambda g: (round(g.distance(town), 1), -g.area))
        pole = shapely.maximum_inscribed_circle(interior, tolerance=.12)
        cx, cy = (round(v, 5) for v in pole.coords[0])
        center = Point(cx, cy)
        radius = min(24., center.distance(interior.boundary)) - .002
        if radius <= 0 or not interior.covers(center):
            continue
        districts[pid] = [round(x, 5), round(y, 5), cx, cy, round(radius, 5)]
    (folder / "building_districts.json").write_text(json.dumps(districts, separators=(",", ":")))
    print(folder.name, len(districts), "land districts")


if __name__ == "__main__":
    for scenario in ("japan_1400", "north_america", "world_1400"):
        bake(ROOT / "data/scenarios" / scenario)
