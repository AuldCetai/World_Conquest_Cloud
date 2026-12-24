"""Offline visual river network for the existing Japanese map; no gameplay edits.

Natural Earth 5.0.0 provides the Tone, Mogami and Ishikari reference main stems.
Other channels are cartographic drainage approximations routed across the same
measured elevation raster used for the ground artwork.

Build-time dependencies: numpy, Pillow, Shapely >= 2. First extraction also uses
PyShp. A developer checkout retains only Japan source excerpts, not global ZIPs.
After initial extraction, rerun using the default source_geography directory:
    python tools/prepare_japan_rivers.py --vendor PATH_TO_GIS_PACKAGES
Initial source extraction:
    ... --natural-earth-zip ne_10m_rivers_lake_centerlines.zip \
        --elevation-csv elevation_0_5_degree.csv
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import heapq
import json
import math
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BOUNDS = (128.5, 29.7, 146.3, 45.8)
WIDTH, HEIGHT = 3000, 2400


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def project(lon, lat):
    return ((lon - BOUNDS[0]) * WIDTH / (BOUNDS[2] - BOUNDS[0]),
            (BOUNDS[3] - lat) * HEIGHT / (BOUNDS[3] - BOUNDS[1]))


def line_parts(shape):
    if shape.is_empty:
        return []
    if shape.geom_type == "LineString":
        return [shape]
    return [line for part in getattr(shape, "geoms", []) for line in line_parts(part)]


def polygons(shape):
    if shape.geom_type == "Polygon":
        return [shape]
    return [poly for part in getattr(shape, "geoms", []) for poly in polygons(part)]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def land_geometry(world, geometry):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    pieces = []
    for pid, rings in geometry["polygons"].items():
        province = world["provinces"][pid]
        if province.get("water") or province.get("terrain") in {"Ocean", "Sea Zone"}:
            continue
        pieces.extend(Polygon(ring) for ring in rings if len(ring) >= 3)
    original = unary_union(pieces)
    # The source contains sub-millimetric numerical seams between provinces.
    # Close only 0.002 map-unit seams; this is not a coastline redesign.
    clean = original.buffer(.002).buffer(-.002)
    return original, clean


def extract_sources(args, land):
    """Keep exact lon/lat Japanese source records and a small altitude excerpt."""
    from shapely.geometry import LineString
    sources = args.scenario / "source_geography"
    sources.mkdir(parents=True, exist_ok=True)
    manifest_path = sources / "provenance.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if args.natural_earth_zip:
        import shapefile
        reader = shapefile.Reader(str(args.natural_earth_zip))
        features = []
        for index, record in enumerate(reader.iterShapeRecords()):
            properties = record.record.as_dict()
            if properties.get("featurecla") != "River":
                continue
            west, south, east, north = record.shape.bbox
            if east < BOUNDS[0] or west > BOUNDS[2] or north < BOUNDS[1] or south > BOUNDS[3]:
                continue
            points = [project(*point[:2]) for point in record.shape.points]
            starts = list(record.shape.parts) + [len(points)]
            keep = any(LineString(points[a:b]).intersection(land).length > 5 for a, b in zip(starts, starts[1:]) if b - a > 1)
            if not keep:
                continue
            features.append({"type": "Feature", "id": int(index), "geometry": record.shape.__geo_interface__,
                "properties": {key: properties.get(key) for key in ["featurecla", "name", "name_en", "scalerank", "rivernum", "ne_id"]}})
        write_json(sources / "natural_earth_rivers.geojson", {"type": "FeatureCollection", "features": features})
        with zipfile.ZipFile(args.natural_earth_zip) as archive:
            version_file = next(name for name in archive.namelist() if name.endswith("VERSION.txt"))
            version = archive.read(version_file).decode().strip()
        manifest["rivers"] = {"dataset": "Natural Earth rivers and lake centerlines", "version": version,
            "archive_sha256": sha(args.natural_earth_zip), "japan_excerpt_sha256": sha(sources / "natural_earth_rivers.geojson"),
            "source_url": "https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/",
            "license": "Natural Earth public domain", "record_count": len(features)}
    if args.elevation_csv:
        retained = []
        with args.elevation_csv.open(newline="", encoding="utf-8-sig") as file:
            for row in csv.reader(file):
                try:
                    lat, lon, altitude = map(float, row)
                except ValueError:
                    continue
                if 28.5 <= lat <= 47.0 and 127.5 <= lon <= 147.5:
                    retained.append((lat, lon, int(altitude)))
        with (sources / "elevation_japan.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["latitude", "longitude", "altitude"])
            writer.writerows(retained)
        manifest["elevation"] = {"dataset": "Project-bundled half-degree altitude grid; modern coarse proxy",
            "source_sha256": sha(args.elevation_csv), "japan_excerpt_sha256": sha(sources / "elevation_japan.csv"),
            "sample_count": len(retained), "spacing_degrees": .5}
    manifest["projection"] = {"source": "Existing build_japan_scenario.py / build_natural_art_v230.py Japan transform",
        "bounds_west_south_east_north": list(BOUNDS), "world_size": [WIDTH, HEIGHT],
        "formula": "x=(longitude-128.5)*3000/17.8; y=(45.8-latitude)*2400/16.1"}
    write_json(manifest_path, manifest)
    return sources, manifest


def reference_rivers(sources, land):
    from shapely import transform
    from shapely.geometry import LineString, Point, shape
    from shapely.ops import nearest_points
    collection = json.loads((sources / "natural_earth_rivers.geojson").read_text(encoding="utf-8"))
    result = []
    for feature in collection["features"]:
        projected = transform(shape(feature["geometry"]), project, interleaved=False)
        parts = sorted(line_parts(projected.intersection(land)), key=lambda line: line.length, reverse=True)
        # Tiny post-mouth coastal re-entries are not a second river.
        parts = [line for line in parts if line.length >= max(5., parts[0].length * .015)] if parts else []
        for part_index, line in enumerate(parts):
            points = list(line.coords)
            if Point(points[0]).distance(land.boundary) < Point(points[-1]).distance(land.boundary):
                points.reverse()
            mouth = Point(points[-1])
            shore = nearest_points(mouth, land.boundary)[1]
            if mouth.distance(shore) <= 3.0 and land.buffer(.002).covers(LineString([mouth, shore])):
                points[-1] = (shore.x, shore.y)
            name = feature["properties"].get("name_en") or feature["properties"].get("name")
            result.append({"id": "ne-%d-%d" % (feature["id"], part_index), "name": name,
                "points": [[round(x, 5), round(y, 5)] for x, y in points], "width_map_units": .95 if feature["properties"]["scalerank"] <= 6 else .8,
                "parent_id": None, "source": "natural_earth_10m", "source_record": feature["id"], "mouth": "coast"})
    return result


def raster_land(land, size, step):
    from PIL import Image, ImageDraw
    image = Image.new("L", size)
    draw = ImageDraw.Draw(image)
    for poly in polygons(land):
        draw.polygon([(x / step - .5, y / step - .5) for x, y in poly.exterior.coords], fill=255)
        for hole in poly.interiors:
            draw.polygon([(x / step - .5, y / step - .5) for x, y in hole.coords], fill=0)
    return image


def terrain_surface(sources, mask):
    import numpy as np
    from PIL import Image
    rows, columns = mask.shape
    with Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")) as original:
        grid = original.convert("F").resize((columns, rows), Image.Resampling.BOX)
    return np.where(mask, np.maximum(0., np.asarray(grid) - 12000.), 0.)


def inferred_network(land, sources, references, step=3, maximum_basins=48):
    import numpy as np
    from shapely.geometry import LineString, Point
    from shapely.ops import nearest_points
    rows, columns = math.ceil(HEIGHT / step), math.ceil(WIDTH / step)
    mask = np.asarray(raster_land(land, (columns, rows), step)) > 0
    height = terrain_surface(sources, mask)
    original_height = height.copy()
    reference_shapes = [(river["id"], LineString(river["points"])) for river in references]
    # Burn the actual reference valleys into the coarse drainage proxy. Output
    # tributaries stop exactly at the reference centerline, never parallel to it.
    for _, line in reference_shapes:
        for distance in np.arange(0., line.length + step * .5, step * .4):
            point = line.interpolate(min(distance, line.length))
            col, row = int(point.x / step), int(point.y / step)
            if 0 <= row < rows and 0 <= col < columns and mask[row, col]:
                height[row, col] = min(height[row, col], .01 * (line.length - distance) + .01)
    directions = [(-1,0),(0,-1),(0,1),(1,0),(-1,-1),(-1,1),(1,-1),(1,1)]
    flat_mask, flat_height = mask.ravel(), height.ravel()
    parents = np.full(rows * columns, -2, dtype=np.int32)
    roots = np.full(rows * columns, -1, dtype=np.int32)
    filled = np.full(rows * columns, np.inf)
    heap, order = [], []
    for row, col in zip(*np.nonzero(mask)):
        coastal = any(not (0 <= row+dy < rows and 0 <= col+dx < columns) or not mask[row+dy, col+dx] for dy, dx in directions[:4])
        if coastal:
            node = int(row * columns + col)
            parents[node], roots[node], filled[node] = -1, node, 0.
            heapq.heappush(heap, (0., node))
    while heap:
        elevation, node = heapq.heappop(heap)
        order.append(node)
        row, col = divmod(node, columns)
        for dy, dx in directions:
            yy, xx = row + dy, col + dx
            if not (0 <= yy < rows and 0 <= xx < columns):
                continue
            neighbor = yy * columns + xx
            if not flat_mask[neighbor] or parents[neighbor] != -2:
                continue
            # Diagonal connections cannot cut through a sea strait or inlet.
            if dy and dx and not (mask[row, xx] and mask[yy, col]):
                continue
            parents[neighbor] = node
            roots[neighbor] = roots[node]
            value = max(float(flat_height[neighbor]), elevation + .0001 * math.hypot(dx, dy))
            filled[neighbor] = value
            heapq.heappush(heap, (value, neighbor))
    accumulation = np.ones(rows * columns, dtype=np.int64)
    for node in reversed(order):
        if parents[node] >= 0:
            accumulation[parents[node]] += accumulation[node]
    mouths = [node for node in order if parents[node] == -1 and accumulation[node] * step**2 >= 2500]
    mouths.sort(key=lambda node: (-int(accumulation[node]), node))
    selected = set(mouths[:maximum_basins])
    threshold = 600 / step**2
    candidates = {node for node in order if roots[node] in selected and accumulation[node] >= threshold}
    children = Counter(int(parents[node]) for node in candidates if parents[node] in candidates)
    headwaters = [node for node in sorted(candidates) if not children[node] and original_height.ravel()[node] >= 100]
    kept = set()
    for node in headwaters:
        while node >= 0 and node not in kept:
            kept.add(node)
            node = int(parents[node])
    child_count = Counter(int(parents[node]) for node in kept if parents[node] in kept)
    starts = sorted(node for node in kept if child_count[node] != 1)

    def coordinate(node):
        row, col = divmod(int(node), columns)
        return ((col + .5) * step, (row + .5) * step)

    generated = []
    start_ids = {}
    for start in starts:
        if parents[start] < 0:
            continue
        nodes = [start]
        node = int(parents[start])
        while node >= 0:
            nodes.append(node)
            if child_count[node] != 1 or parents[node] < 0:
                break
            node = int(parents[node])
        points = [coordinate(node) for node in nodes]
        parent_id = None
        # Snap a tributary's first meeting with an authored river to its exact
        # polyline. Shared endpoints are retained by later smoothing.
        terminated = False
        if any(Point(points[0]).distance(line) < 3. for _, line in reference_shapes):
            continue
        for index in range(1, len(points)):
            hits = [(Point(points[index]).distance(line), key, line) for key, line in reference_shapes if Point(points[index]).distance(line) < 3.]
            if not hits:
                continue
            _, parent_id, line = min(hits, key=lambda value: (value[0], value[1]))
            join = nearest_points(Point(points[index]), line)[1]
            points = points[:index] + [(join.x, join.y)]
            terminated = True
            break
        if not terminated and parents[nodes[-1]] < 0:
            outlet = nearest_points(Point(points[-1]), land.boundary)[1]
            points.append((outlet.x, outlet.y))
        line = LineString(points)
        # Reject any cell-center shortcut that crosses a narrow coastal inlet.
        pieces = line_parts(line.intersection(land))
        if not pieces:
            continue
        line = max(pieces, key=lambda part: part.length)
        if line.length < 4.:
            continue
        smooth = line.simplify(.65, preserve_topology=True)
        if land.buffer(.003).covers(smooth):
            line = smooth
        key = "drain-%04d" % (len(generated) + 1)
        start_ids[start] = key
        area = int(accumulation[nodes[-1]]) * step**2
        generated.append({"id": key, "name": None, "points": [[round(x, 5), round(y, 5)] for x, y in line.coords],
            "width_map_units": round(min(.9, .26 + .105 * math.log2(max(1., area / 600))), 3),
            "parent_id": parent_id, "source": "generated_drainage", "mouth": "tributary" if terminated else "coast" if parents[nodes[-1]] < 0 else "confluence",
            "_end_node": None if terminated else nodes[-1], "catchment_proxy_map_area": area})
    for river in generated:
        if river["parent_id"] is None and river["_end_node"] in start_ids:
            river["parent_id"] = start_ids[river["_end_node"]]
        river.pop("_end_node")
    return generated, {"grid_step_map_units": step, "drainage_cells": len(order), "selected_coastal_basins": len(selected),
        "headwater_sources": len(headwaters), "generated_reaches": len(generated), "minimum_channel_catchment_proxy_map_area": 600}


def naturalize_generated(rivers, land):
    """Bounded cartographic curves remove D8 grid corners, with pinned joins.

    This affects only inferred channels. Exact reference lines are untouched.
    A <=2-map-unit deviation is within the coarse 4-unit drainage cells; it is
    explicitly not a newly surveyed meander or fine elevation reconstruction.
    """
    import numpy as np
    from shapely.geometry import LineString
    originals = {}
    for river in rivers:
        if river["source"] != "generated_drainage":
            continue
        original = LineString(river["points"])
        originals[river["id"]] = river["points"]
        distances = np.linspace(0., original.length, max(4, math.ceil(original.length / 1.8) + 1))
        base = np.asarray([original.interpolate(float(distance)).coords[0] for distance in distances])
        curve = base.copy()
        for _ in range(6):
            curve[1:-1] = (curve[:-2] + 2 * curve[1:-1] + curve[2:]) / 4.
        direction = np.gradient(curve, axis=0)
        norm = np.maximum(1e-8, np.linalg.norm(direction, axis=1))
        normal = np.stack([-direction[:, 1] / norm, direction[:, 0] / norm], axis=1)
        # Vary bank position over unequal distances. Adjacent bends can point
        # in the same direction, and forks and mouths retain their exact points.
        rng = np.random.default_rng(int(hashlib.sha256(river["id"].encode()).hexdigest()[:16], 16))
        stations, offsets = [0.], [0.]
        station = rng.uniform(3., 9.)
        while station < original.length - 2.:
            stations.append(station)
            offsets.append(rng.uniform(-1., 1.))
            station += rng.uniform(4., 16.)
        stations.append(original.length)
        offsets.append(0.)
        if len(stations) == 2:
            stations.insert(1, original.length * .46)
            offsets.insert(1, rng.uniform(-.45, .45))
        stations, offsets = np.asarray(stations), np.asarray(offsets)
        interval = np.searchsorted(stations, distances, side="right").clip(1, len(stations) - 1)
        blend = (distances - stations[interval-1]) / (stations[interval] - stations[interval-1])
        blend = blend * blend * (3. - 2. * blend)
        drift = offsets[interval-1] + blend * (offsets[interval] - offsets[interval-1])
        amplitude = min(1.15, original.length * .025)
        for fraction in (1., .5, 0.):
            candidate = curve + normal * (amplitude * fraction * drift)[:, None]
            candidate[0], candidate[-1] = base[0], base[-1]
            line = LineString(candidate).simplify(.12, preserve_topology=True)
            if line.hausdorff_distance(original) <= 2. and land.buffer(.003).covers(line):
                river["points"] = [[round(x, 5), round(y, 5)] for x, y in line.coords]
                break

    # Smoothing must not invent an unconnected crossing with another branch.
    # Revert only a conflicting inferred reach; shared junctions stay pinned.
    rolled_back = set()
    for _ in range(3):
        shapes = {river["id"]: LineString(river["points"]) for river in rivers}
        conflicts = crossing_conflicts(rivers, shapes)
        if not conflicts:
            break
        for left, right in conflicts:
            for key in (left, right):
                if key in originals:
                    next(river for river in rivers if river["id"] == key)["points"] = originals[key]
                    rolled_back.add(key)
    return {"cartographic_curve_deviation_limit": 2., "smoothing_conflict_rollbacks": len(rolled_back)}


def crossing_conflicts(rivers, shapes):
    from shapely.geometry import Point
    result = []
    for index, left in enumerate(rivers):
        line = shapes[left["id"]]
        for right in rivers[index + 1:]:
            other = shapes[right["id"]]
            if not line.intersects(other):
                continue
            intersection = line.intersection(other)
            # Child ends may meet the interior of a real reference main stem.
            allowed = []
            if left["parent_id"] == right["id"]:
                allowed.append(Point(left["points"][-1]))
            if right["parent_id"] == left["id"]:
                allowed.append(Point(right["points"][-1]))
            for a in (left["points"][0], left["points"][-1]):
                for b in (right["points"][0], right["points"][-1]):
                    if math.dist(a, b) < .02:
                        allowed.append(Point(a))
            for junction in allowed:
                intersection = intersection.difference(junction.buffer(.025))
            if not intersection.is_empty:
                result.append((left["id"], right["id"]))
    return result


def validate(rivers, land, original_land, lakes, lake_outlets):
    from shapely.geometry import LineString, Point
    from japan_river_hydrology import sea_shore
    shapes = {river["id"]: LineString(river["points"]) for river in rivers}
    outside = sum(line.difference(land.buffer(.003)).length for line in shapes.values())
    coast = sea_shore(land)
    if set(lake_outlets) != {lake["id"] for lake in lakes}:
        raise ValueError("Every mapped historical lake must have a natural outlet")
    bank = {lake["id"]: lake["geometry"].boundary for lake in lakes}
    water = {lake["id"]: lake["geometry"].buffer(-.0001) for lake in lakes}
    submerged = sum(line.intersection(wet).length for line in shapes.values() for wet in water.values())
    joins = []
    dangling = []
    mouths = []
    lake_gaps = []
    for river in rivers:
        parent = river["parent_id"]
        end = Point(river["points"][-1])
        if river.get("start_lake"):
            lake = river["start_lake"]
            if lake_outlets[lake] != river["id"]:
                raise ValueError(f"{lake} has multiple surface outlets")
            anchor = next(row["outlet"] for row in lakes if row["id"] == lake)
            lake_gaps.append(Point(river["points"][0]).distance(Point(anchor)))
        if parent:
            if parent not in shapes:
                dangling.append(river["id"])
            else:
                joins.append(end.distance(shapes[parent]))
        elif river.get("end_lake"):
            lake_gaps.append(end.distance(bank[river["end_lake"]]))
        else:
            mouths.append(end.distance(coast))
    cycles = []
    lookup = {river["id"]: river for river in rivers}
    for key in lookup:
        visited, current = set(), key
        while current:
            if current in visited:
                cycles.append(key)
                break
            visited.add(current)
            row = lookup.get(current, {})
            current = row.get("parent_id") or lake_outlets.get(row.get("end_lake"))
    if any(key not in lookup or lookup[key].get("start_lake") != lake for lake, key in lake_outlets.items()):
        raise ValueError("Natural lake outlet missing from the downstream network")
    crossings = crossing_conflicts(rivers, shapes)
    result = {"off_land_centerline_length": outside, "max_confluence_gap": max(joins, default=0.),
        "dangling_parent_ids": dangling, "cycles": cycles, "confluences": len(joins),
        "maximum_mouth_distance_from_coast": max(mouths, default=0.), "unconnected_crossings": crossings,
        "reaches_draining_to_sea": len(rivers) - len(cycles) - len(dangling), "ocean_mouths": len(mouths),
        "max_lake_shore_gap": max(lake_gaps, default=0.), "river_length_inside_open_lakes": submerged,
        "microscopic_seam_repair_area": original_land.symmetric_difference(land).area}
    if outside > .01 or max(joins + mouths + lake_gaps, default=0.) > .02 or submerged > .001 or dangling or cycles or crossings:
        raise ValueError("River validation failed: " + json.dumps(result))
    return result


def preview(path, rivers, land):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (WIDTH, HEIGHT), "#dbe7e9")
    draw = ImageDraw.Draw(image)
    for poly in polygons(land):
        draw.polygon(list(poly.exterior.coords), fill="#d5dac4")
    for river in sorted(rivers, key=lambda value: value["width_map_units"]):
        draw.line([tuple(point) for point in river["points"]], fill="#477e91", width=max(1, round(river["width_map_units"] * 2)))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path)
    parser.add_argument("--scenario", type=Path, default=ROOT / "data/scenarios/japan_1400")
    parser.add_argument("--natural-earth-zip", type=Path)
    parser.add_argument("--elevation-csv", type=Path)
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.vendor:
        sys.path.insert(0, str(args.vendor))
    from shapely.geometry import Point
    world = json.loads((args.scenario / "map.json").read_text(encoding="utf-8"))
    geometry = json.loads((args.scenario / "polygons.json").read_text(encoding="utf-8"))
    if (world["width"], world["height"]) != (WIDTH, HEIGHT):
        raise ValueError("This baker is specific to the existing Japan extent.")
    original_land, land = land_geometry(world, geometry)
    sources, manifest = extract_sources(args, land)
    references = reference_rivers(sources, land)
    generated, drainage = inferred_network(land, sources, references)
    rivers = references + generated
    # The playable coastline clips a few raster valleys. A cut-off branch
    # with no downstream reach must not terminate in the middle of dry land.
    # Keep whole connected catchments draining to an actual coastal outlet.
    from shapely.geometry import Point
    from japan_lake_water import lake_records, lake_sources
    from japan_river_hydrology import connect_lakes, sea_shore
    from river_flow_stations import assign_flow_stations
    coast = sea_shore(land)
    outlets = {r["id"] for r in rivers if not r["parent_id"] and Point(r["points"][-1]).distance(coast) <= .02}
    complete = outlets.copy()
    while True:
        upstream = {r["id"] for r in rivers if r["parent_id"] in complete} - complete
        if not upstream:
            break
        complete.update(upstream)
    drainage["clipped_inland_fragments_omitted"] = sum(r["id"] not in complete for r in rivers)
    rivers = [r for r in rivers if r["id"] in complete]
    drainage.update(naturalize_generated(rivers, land))
    lakes = lake_records(args.scenario)
    rivers, lake_outlets = connect_lakes(rivers, land, sources, lakes, project)
    assign_flow_stations(rivers, lake_outlets)
    validation = validate(rivers, land, original_land, lakes, lake_outlets)
    controls = []
    for tag, country in world["countries"].items():
        coordinates = country.get("capital_coordinates")
        cap = country.get("capital", country.get("capital_province"))
        if coordinates and cap in world["provinces"]:
            lat, lon = coordinates
            projected = project(lon, lat)
            actual = world["provinces"][cap]
            controls.append({"tag": tag, "error_map_units": math.dist(projected, (actual["x"], actual["y"]))})
    output = {"schema": 1, "width": WIDTH, "height": HEIGHT, "world_rect": [0, 0, WIDTH, HEIGHT], "rivers": rivers,
        "lake_outlets": lake_outlets,
        "provenance": {"reference_dataset": manifest["rivers"], "elevation_raster_sha256": sha((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")),
            "projection": manifest["projection"], "geometry_sha256": sha(args.scenario / "polygons.json"),
            "widths": "Cartographic display widths in map units, not measured river widths.",
            "lake_geometry_sha256": {path.name: sha(path) for path in lake_sources(args.scenario)},
            "outlet_survey": {"source": "National Land Numerical Information River Dataset (NII, based on MLIT data)",
                "url": "https://geoshape.ex.nii.ac.jp/river/", "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "changes": "Selected, connected and simplified surveyed channels, fitted to game shorelines.",
                "excerpt_sha256": sha(sources / "lake_river_corridors.geojson")},
            "generated_method": "Priority-flood drainage on the DEM. Historical lake outlets use modern surveyed corridors and the pre-diversion receiving basins. The legacy Natural Earth Tone follows its modern course upstream of the separately named lower Hitachi estuary. Historical banks are approximate. Lake travel distance is measured directly from inlet to outlet.",
            "controls": controls, "drainage": drainage, "validation": validation}}
    write_json(args.scenario / "rivers.json", output)
    summary = {"rivers": len(rivers), "source_counts": dict(Counter(river["source"] for river in rivers)),
        "reference_names": [river["name"] for river in references], "points": sum(len(river["points"]) for river in rivers),
        "rivers_sha256": sha(args.scenario / "rivers.json"), **drainage, **validation,
        "maximum_projection_control_error": max((value["error_map_units"] for value in controls), default=0.)}
    if args.preview:
        preview(args.preview, rivers, land)
    if args.report:
        write_json(args.report, summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
