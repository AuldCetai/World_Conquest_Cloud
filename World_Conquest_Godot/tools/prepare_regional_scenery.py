"""Bake World/North America scenery without editing campaign geography.

Source references are bundled, not downloaded. Ordinary dry farmland replaces
Japan's rice terraces. All placements/meshes are baked once; camera and daily
simulation never run this tool. Run with tools/requirements-import.txt + pyshp.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import random

import numpy as np
import mapbox_earcut
from PIL import Image, ImageDraw, ImageFilter
import shapefile
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box, shape as geo_shape

ROOT = Path(__file__).resolve().parents[1]
MAPS = ("world_1400", "north_america")
SEED = 2511400


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def parts(shape, kind="Polygon"):
    if shape.is_empty:
        return []
    if shape.geom_type == kind:
        return [shape]
    return [p for child in getattr(shape, "geoms", []) for p in parts(child, kind)]


def coordinates(shape):
    return [[round(x, 5), round(y, 5)] for x, y in shape.coords]


def project(ref, lon, lat):
    return (((lon + 180) / .12 - ref["x_offset"]) / ref["x_scale"],
            ((90 - lat) * 9 - ref["y_offset"]) / ref["y_scale"])


def raster(shape, size, extent):
    image = Image.new("L", size)
    draw = ImageDraw.Draw(image)
    sx, sy = size[0] / extent[0], size[1] / extent[1]
    for poly in parts(shape):
        draw.polygon([(x * sx, y * sy) for x, y in poly.exterior.coords], fill=255)
        for hole in poly.interiors:
            draw.polygon([(x * sx, y * sy) for x, y in hole.coords], fill=0)
    return image


def triangle_points(shape):
    out = []
    for poly in parts(shapely.make_valid(shape)):
        rings = [list(poly.exterior.coords)[:-1]] + [list(hole.coords)[:-1] for hole in poly.interiors]
        vertices = np.asarray([v for ring in rings for v in ring],dtype=np.float64)
        ends = np.cumsum([len(ring) for ring in rings],dtype=np.uint32)
        triangles = mapbox_earcut.triangulate_float64(vertices,ends)
        out.extend([[float(x),float(y)] for x,y in vertices[triangles]])
    return out


def nature_sources(ref, frame, province_shapes, reference):
    rivers, lakes = [], []
    pieces_land = list(province_shapes.values())
    index = shapely.STRtree(pieces_land)
    for filename, category in [("ne_10m_rivers_lake_centerlines.zip", "river"), ("ne_10m_lakes.zip", "lake")]:
        source = shapefile.Reader(str(reference / filename))
        for sr in source.iterShapeRecords():
            row = sr.record.as_dict()
            allowed = {"River"} if category == "river" else {"Lake", "Alkaline Lake"}
            if row.get("featurecla") not in allowed:
                continue
            name = row.get("name") or ""
            if any(word in name.lower() for word in ("reservoir", "canal")):
                continue
            raw = sr.shape
            if category == "lake":
                # Shapefile parts include islands/holes. Treating every ring as
                # a filled lake incorrectly floods inhabited lake islands.
                measured = shapely.make_valid(geo_shape(raw.__geo_interface__))
                measured = affinity.affine_transform(measured, [1/(.12*ref["x_scale"]),0,0,-9/ref["y_scale"],
                    (1500-ref["x_offset"])/ref["x_scale"],(810-ref["y_offset"])/ref["y_scale"]])
                if not frame.intersects(measured): continue
                nearby = index.query(measured)
                if not len(nearby): continue
                local_land = shapely.union_all([pieces_land[i] for i in nearby])
                lakes.extend(poly.simplify(.035,preserve_topology=True) for poly in parts(measured.intersection(frame).intersection(local_land)) if poly.area>.08)
                continue
            rings = list(raw.parts) + [len(raw.points)]
            for a, b in zip(rings, rings[1:]):
                xy = [project(ref, *v[:2]) for v in raw.points[a:b]]
                if len(xy) < (2 if category == "river" else 3):
                    continue
                shape = LineString(xy) if category == "river" else shapely.make_valid(Polygon(xy))
                if not frame.intersects(shape):
                    continue
                nearby = index.query(shape)
                if not len(nearby):
                    continue
                # Never overlay every river against the entire world's
                # half-million coastal vertices. Keep clipping exact and local.
                land = shapely.union_all([pieces_land[i] for i in nearby])
                if category == "river":
                    # Preserve the measured shape; clipping changes no land/sea data.
                    clipped = shape.simplify(.07).intersection(frame).intersection(land)
                    for line in parts(clipped, "LineString"):
                        if line.length < .6:
                            continue
                        rivers.append({"id": "river_%d" % len(rivers), "name": name,
                                       "points": coordinates(line), "width_map_units": .18 if row.get("scalerank", 9) > 5 else .32})
                else:
                    clipped = shape.intersection(frame).intersection(land)
                    for poly in parts(clipped):
                        if poly.area > .08:
                            lakes.append(poly.simplify(.035, preserve_topology=True))
    return rivers, shapely.union_all(lakes)


def ground(mid, world, ref, land, lakes, reference, output):
    size = (3072, round(3072 * world["height"] / world["width"]))
    original = ROOT / world["background_texture"].removeprefix("res://")
    image = Image.open(original).convert("RGB")
    # Half-degree altitude is deliberately a coarse shaded-relief proxy.
    heights = np.zeros((361, 721), dtype=np.float32)
    with (reference / "elevation_0_5_degree.csv").open(encoding="utf-8-sig") as handle:
        rows = csv.reader(handle)
        next(rows); next(rows)
        for lat, lon, alt in rows:
            longitude = (float(lon) + 180) % 360 - 180
            heights[round((float(lat) + 90) * 2), round((longitude + 180) * 2)] = float(alt)
    heights[:, 720] = heights[:, 0]
    x = (np.arange(size[0]) + .5) * world["width"] / size[0]
    y = (np.arange(size[1]) + .5) * world["height"] / size[1]
    lon = (x * ref["x_scale"] + ref["x_offset"]) * .12 - 180
    lat = 90 - (y * ref["y_scale"] + ref["y_offset"]) / 9
    gx, gy = np.clip((lon + 180) * 2, 0, 719.999), np.clip((lat + 90) * 2, 0, 359.999)
    ix, iy = gx.astype(int), gy.astype(int)
    fx, fy = gx - ix, gy - iy
    z = ((heights[iy[:, None], ix] * (1 - fx) + heights[iy[:, None], ix + 1] * fx) * (1 - fy[:, None]) +
         (heights[iy[:, None] + 1, ix] * (1 - fx) + heights[iy[:, None] + 1, ix + 1] * fx) * fy[:, None])
    dy, dx = np.gradient(z)
    shade = np.clip(1 + (-dx * .00055 - dy * .0007), .80, 1.16)
    land_mask = np.asarray(raster(land, size, (world["width"], world["height"])),dtype=np.int16)
    lake_mask = np.asarray(raster(lakes, size, (world["width"], world["height"])),dtype=np.int16)
    mask = np.clip(land_mask-lake_mask,0,255)/255
    factor = Image.fromarray((1+(shade-1)*mask).astype(np.float32)).resize(image.size,Image.Resampling.BILINEAR)
    pixels = np.asarray(image).astype(np.float32) * np.asarray(factor)[..., None]
    Image.fromarray(np.uint8(np.clip(pixels, 0, 255))).save(output / "ground.jpg", quality=96,subsampling=0)
    return size


def bake(mid, reference):
    folder = ROOT / "data/scenarios" / mid
    world = read(folder / "map.json")
    shapes_json = read(folder / "polygons.json")["polygons"]
    ref = read(reference / "regional_georeference.json")[mid]
    frame = box(0, 0, world["width"], world["height"])
    province_shapes = {pid: shapely.make_valid(shapely.union_all([Polygon(r) for r in shapes_json[pid] if len(r) >= 3]))
                       for pid, p in world["provinces"].items() if not p.get("water")}
    land = shapely.union_all(list(province_shapes.values()))
    print(mid, "land loaded", flush=True)
    folder_out = folder / "scenery"
    folder_out.mkdir(exist_ok=True)
    cache = folder_out / "hydrology.json"
    inputs = {n: digest(reference / n) for n in ["regional_georeference.json", "ne_10m_rivers_lake_centerlines.zip", "ne_10m_lakes.zip"]}
    inputs["polygons.json"] = digest(folder / "polygons.json")
    inputs["hydrology_algorithm"] = 2
    cached = read(cache) if cache.exists() else {}
    if cached.get("inputs") == inputs:
        rivers, lakes = cached["rivers"], shapely.make_valid(shapely.from_wkt(cached["lakes_wkt"]))
    else:
        rivers, lakes = nature_sources(ref, frame, province_shapes, reference)
        write(cache, {"inputs": inputs, "rivers": rivers, "lakes_wkt": shapely.to_wkt(lakes, rounding_precision=12)})
    print(mid, "water surveyed", len(rivers), flush=True)
    art = ROOT / "assets/terrain" / mid
    art.mkdir(parents=True, exist_ok=True)
    size = ground(mid, world, ref, land, lakes, reference, art)
    towns, roads, fields, forests, harbors = {}, [], [], [], []
    water_lines = [LineString(r["points"]).buffer(r["width_map_units"] * .5 + .18) for r in rivers]
    water_parts = water_lines + parts(lakes)
    water_index = shapely.STRtree(water_parts)
    # Split long continental shores into indexed runs, avoiding a full global
    # boundary overlay for each of thousands of local town/harbor sites.
    shore_runs = []
    for coast in parts(land.boundary, "LineString"):
        xy = list(coast.coords)
        shore_runs.extend(LineString(xy[i:i+65]) for i in range(0,len(xy)-1,64))
    shore_index = shapely.STRtree(shore_runs)
    # Province-specific safe disks constrain complete sprites, not just centres.
    for province_index, (pid, shape) in enumerate(province_shapes.items()):
        if province_index % 500 == 0:
            print(mid, "province scenery", province_index, flush=True)
        p = world["provinces"][pid]
        if not p.get("habitable") or p.get("impassable"):
            continue
        rng = random.Random(SEED + int(pid.rsplit("-", 1)[-1]))
        nearby_water = water_index.query(shape)
        local = shape.difference(shapely.union_all([water_parts[i] for i in nearby_water])) if len(nearby_water) else shape
        local = shapely.union_all(parts(local))
        if local.is_empty:
            continue
        pole = shapely.maximum_inscribed_circle(local, tolerance=.15)
        if pole.is_empty or pole.length < .25:
            continue
        centre = Point(p["x"], p["y"])
        clearance = local.boundary.distance(centre) if local.covers(centre) else 0
        if clearance < .6:
            centre = Point(pole.coords[0]); clearance = pole.length
        radius = min(clearance * .82, 3.8)
        if radius < .2:
            continue
        towns[pid] = {"point": [round(centre.x, 5), round(centre.y, 5)], "radius": round(radius, 5),
                      "angle": rng.uniform(-math.pi, math.pi), "region": p.get("region", ""),
                      "roof": "#b88255" if "Africa" in p.get("region", "") else "#8e5140"}
        terrain, vegetation = p.get("terrain", ""), p.get("vegetation", "")
        if terrain not in ("Desert", "Mountains", "Mountain", "Arctic", "Tundra", "Glacier"):
            field_land = local.buffer(-.0005)
            # Dry crop parcels: no reservoirs, levees, canals or stepped rice.
            for _ in range(10 if vegetation == "Farmlands" else 5):
                dx, dy = rng.uniform(-radius * 4, radius * 4), rng.uniform(-radius * 4, radius * 4)
                width, height = rng.uniform(.7, 2.4), rng.uniform(.6, 1.7)
                patch = affinity.rotate(box(centre.x + dx, centre.y + dy, centre.x + dx + width, centre.y + dy + height),
                                        rng.uniform(-40, 40), origin="center")
                if patch.distance(centre) < radius * 1.1:
                    continue
                for part in parts(patch.intersection(field_land)):
                    # Author the same float32 vertices Godot will consume.
                    # Rounding a coastal sliver after validation can fold its
                    # edge back on itself, even when the double polygon is valid.
                    quantized = shapely.make_valid(Polygon(np.asarray(part.exterior.coords,dtype=np.float32)))
                    for safe in parts(quantized):
                        if safe.area >= .15 and not safe.interiors:
                            fields.append({"province": pid, "points": [[float(x),float(y)] for x,y in list(safe.exterior.coords)[:-1]],
                                           "color": rng.choice(["#a0a15e", "#b2a46d", "#929c5a", "#b1aa7a"])})
        nearby_shore = shore_index.query(shape)
        coast = shape.boundary.intersection(shapely.union_all([shore_runs[i] for i in nearby_shore])) if len(nearby_shore) else LineString()
        coast_lines = parts(coast, "LineString")
        if coast_lines:
            line = max(coast_lines, key=lambda g: g.length)
            if line.length > 1:
                q = line.interpolate(.5, normalized=True)
                # Strictly a shore marker; only shown when a Harbor exists.
                harbors.append({"province": pid, "point": [q.x, q.y]})
        if vegetation in ("Forest", "Dense Forest", "Taiga", "Jungle", "Woodland", "Rainforest"):
            forests.append(local)
    # Decorative roads only follow existing adjacent, passable land. No links
    # or paths are added to simulation, including straits or island connectors.
    road_clearance = []
    for pid, town in towns.items():
        for other in world["provinces"][pid].get("neighbors", []):
            if other <= pid or other not in towns:
                continue
            a, b = town["point"], towns[other]["point"]
            line = LineString([a, b])
            walkable = shapely.union_all([province_shapes[pid],province_shapes[other]]).buffer(.00001)
            if line.length > 65 or not walkable.covers(line.buffer(.05)):
                continue
            delta = np.asarray(b)-np.asarray(a)
            side = np.array([-delta[1],delta[0]])/max(.001,line.length)
            bend = min(.8,line.length*.035)*math.sin(int(pid.rsplit("-",1)[-1])+int(other.rsplit("-",1)[-1]))
            points = [list(np.asarray(a)*(1-t)+np.asarray(b)*t+side*bend*4*t*(1-t)) for t in np.linspace(0,1,9)]
            curved = LineString(points)
            if walkable.covers(curved.buffer(.05)): line=curved
            roads.append({"a": pid, "b": other, "points": coordinates(line)})
            road_clearance.append(line.buffer(.15))
    clearances = road_clearance + [Point(t["point"]).buffer(t["radius"] * 1.2) for t in towns.values()] + [Polygon(f["points"]) for f in fields]
    clearance_index = shapely.STRtree(clearances)
    clipped_forests = []
    for forest in forests:
        near = clearance_index.query(forest)
        if len(near): forest = forest.difference(shapely.union_all([clearances[i] for i in near]))
        clipped_forests.extend(parts(forest.buffer(-.7)))
    forest = shapely.GeometryCollection(clipped_forests)
    print(mid, "sites", len(towns), "roads", len(roads), flush=True)
    # Bound total records below Japan's existing pack (309,798 instances).
    cap = 100000 if mid == "world_1400" else 60000
    rng = np.random.default_rng(SEED)
    batch = np.column_stack((rng.uniform(0, world["width"], cap * 12), rng.uniform(0, world["height"], cap * 12)))
    matching = shapely.STRtree(clipped_forests).query(shapely.points(batch), predicate="within")
    accepted = batch[np.unique(matching[0])][:cap]
    chunks = {}
    for x, y in accepted:
        key = (int(x // 64), int(y // 64))
        records = chunks.setdefault(key, [])
        records.append([float(x), float(y), .65, float(rng.uniform(-math.pi, math.pi)), float(rng.integers(16)), 1., 1., 1.])
    records, entries = [], []
    for (x, y), values in sorted(chunks.items()):
        entries.append({"rect": [x * 64, y * 64, 64, 64], "offset": len(records), "count": len(values)})
        records.extend(values)
    np.asarray(records, dtype="<f4").tofile(folder_out / "trees.bin")
    write(folder_out / "trees.json", {"schema": 1, "map_id": mid, "instances": "res://data/scenarios/%s/scenery/trees.bin" % mid,
          "atlas": "res://assets/terrain/japan_tree_crowns.png", "count": len(records), "chunk_size": 64, "chunks": entries, "crown_scale": .85})
    forest_mask = raster(forest, size, (world["width"], world["height"]))
    fields_mask = raster(shapely.union_all([Polygon(f["points"]) for f in fields]), size, (world["width"], world["height"]))
    Image.merge("RGBA", (forest_mask, fields_mask, Image.new("L", size), Image.new("L", size, 255))).save(art / "landscape.png")
    write(folder_out / "landscape.json", {"schema": 1, "world_rect": [0, 0, world["width"], world["height"]],
          "base_texture": "res://assets/terrain/%s/ground.jpg" % mid, "mask_texture": "res://assets/terrain/%s/landscape.png" % mid,
          "forest_texture": "res://assets/terrain/forest_topdown_tile.png", "field_texture": "res://assets/terrain/farmland_tile.png",
          "tile_size": 18, "forest_opacity": .28, "field_opacity": .34})
    write(folder_out / "rivers.json", {"schema": 1, "rivers": rivers})
    write(folder_out / "objects.json", {"schema": 1, "map_id": mid, "towns": towns, "roads": roads, "fields": fields,
          "lakes": triangle_points(lakes), "harbors": harbors})
    immutable = ["map.json", "polygons.json", "geometry.bin", "borders.bin"]
    write(folder_out / "manifest.json", {"schema": 1, "map_id": mid, "campaign_mutated": False, "farmland": "dry fields",
          "province_hashes": {n: digest(folder / n) for n in immutable if (folder / n).exists()},
          "source_hashes": {n: digest(reference / n) for n in ["regional_georeference.json", "ne_10m_rivers_lake_centerlines.zip", "ne_10m_lakes.zip", "elevation_0_5_degree.csv"]},
          "source": "Natural Earth 1:10m water (public domain); bundled half-degree elevation (coarse proxy)",
          "counts": {"towns": len(towns), "roads": len(roads), "farmlands": len(fields), "trees": len(records),
                     "rivers": len(rivers), "lake_triangles": len(triangle_points(lakes)) // 3, "harbor_sites": len(harbors)},
          "tree_record_bytes": len(records) * 32, "tree_upload_bound_bytes": len(records) * 64,
          "texture_dimensions": size, "background_resolution": list(Image.open(art/"ground.jpg").size),
          "relief": "Half-degree source elevation, shaded at original background resolution; no synthetic peak icons", "seed": SEED})
    print(mid, "finished", len(records), "trees", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("maps", nargs="*", help="world_1400 and/or north_america; defaults to both")
    parser.add_argument("--references", type=Path, default=ROOT / "data/scenery_references")
    parser.add_argument("--ground-only", action="store_true", help="Refresh relief at original background resolution; keep baked placements")
    args = parser.parse_args()
    if any(mid not in MAPS for mid in args.maps): parser.error("Unsupported campaign")
    args.maps = args.maps or list(MAPS)
    # Small, editable ordinary dry-field material, deliberately not rice.
    tile = Image.new("RGB", (256, 256), "#b3a26b")
    pen = ImageDraw.Draw(tile)
    for y in range(0, 256, 8):
        pen.line([(0, y), (256, y)], fill="#8d8c50", width=2)
        pen.line([(0, y + 3), (256, y + 3)], fill="#c2b275", width=1)
    tile.save(ROOT / "assets/terrain/farmland_tile.png")
    for mid in args.maps:
        if args.ground_only:
            folder=ROOT/"data/scenarios"/mid
            world=read(folder/"map.json")
            raw=read(folder/"polygons.json")["polygons"]
            land=shapely.union_all([shapely.make_valid(Polygon(r)) for pid,p in world["provinces"].items() if not p.get("water") for r in raw[pid]])
            lakes=shapely.make_valid(shapely.from_wkt(read(folder/"scenery/hydrology.json")["lakes_wkt"]))
            ground(mid,world,read(args.references/"regional_georeference.json")[mid],land,lakes,args.references,ROOT/"assets/terrain"/mid)
            print(mid,"full-resolution relief refreshed",flush=True)
        else:
            bake(mid, args.references)


if __name__ == "__main__":
    main()
