"""Bake bounded building plots from the same land polygons used by the game."""
import json
from pathlib import Path

import numpy as np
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
    lake_path = folder / "source_geography/natural_earth_lakes.geojson"
    if lake_path.exists():
        from shapely.geometry import shape
        banks.extend(shape(f["geometry"]) for f in json.loads(lake_path.read_text())["features"])
    rivers = shapely.STRtree(banks)
    roads_path = folder / "roads.json"
    road_shapes = []
    if roads_path.exists():
        road_shapes = [LineString(edge["points"]).buffer(edge["width_map_units"] * .5 + .09)
                       for edge in json.loads(roads_path.read_text())["edges"]]
    roads = shapely.STRtree(road_shapes)
    districts = {}
    approaches = {}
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
        dry_approach = local
        nearby_roads = roads.query(local, predicate="intersects")
        if len(nearby_roads):
            local = local.difference(shapely.union_all([road_shapes[i] for i in nearby_roads]))
        parts = [g for g in shapely.get_parts(local) if g.geom_type in ("Polygon", "MultiPolygon") and g.area > 0]
        if not parts:
            continue
        interior = min(parts, key=lambda g: (round(g.distance(town), 1), -g.area))
        # A crossroads may divide the nearest space into narrow wedges.
        # Compare all nearby dry sectors in Japan before choosing the quarter.
        if towns:
            interior = shapely.union_all(parts)
        pole = shapely.maximum_inscribed_circle(interior, tolerance=.12)
        cx, cy = pole.coords[0]
        if towns:
            # Place the growing quarter beside the historic core. Maximizing
            # clearance alone puts a second, detached town up the valley.
            # Sample only dry centres with a dry approach from the town.
            step = min(1.7, max(.3, pole.length * .17))
            half = min(18., max(4., pole.length * 1.7))
            axis = np.arange(-half, half + step * .5, step)
            yy, xx = np.meshgrid(axis + y, axis + x)
            candidates = shapely.points(xx.ravel(), yy.ravel())
            candidates = candidates[shapely.covers(interior, candidates)]
            if len(candidates):
                radii = np.minimum(13., shapely.distance(candidates, interior.boundary))
                offsets = shapely.distance(candidates, town)
                for i in np.argsort(radii - .91 * np.abs(offsets - radii * .95))[::-1]:
                    target = candidates[i]
                    if dry_approach.covers(LineString([(x, y), (target.x, target.y)])):
                        cx, cy = target.x, target.y
                        break
        cx, cy = round(cx, 5), round(cy, 5)
        center = Point(cx, cy)
        radius = min(13. if towns else 24., center.distance(interior.boundary)) - .002
        if radius <= 0 or not interior.covers(center):
            continue
        districts[pid] = [round(x, 5), round(y, 5), cx, cy, round(radius, 5)]
        distance = town.distance(center)
        if towns and distance > radius * .975:
            entry = shapely.line_interpolate_point(LineString([town, center]), distance-radius*.975)
            line = LineString([town, entry])
            if dry_approach.covers(line.buffer(radius*.014, cap_style="flat")):
                approaches[pid] = [round(entry.x,5), round(entry.y,5)]
    if towns:
        (folder / "district_approaches.json").write_text(json.dumps(approaches, separators=(",",":")))
    (folder / "building_districts.json").write_text(json.dumps(districts, separators=(",", ":")))
    print(folder.name, len(districts), "land districts")


if __name__ == "__main__":
    for scenario in ("japan_1400", "north_america", "world_1400"):
        bake(ROOT / "data/scenarios" / scenario)
