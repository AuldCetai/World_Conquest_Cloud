"""Offline Japan terrain masks; world-locked high-resolution material tiles.

Uses authored polygons/terrain/vegetation, baked settlement sites and rivers.
No runtime entities or geographical inputs are downloaded. Install the common
requirements-import.txt. A provisional preview may explicitly omit rivers;
production generation requires their JSON and records all input hashes.
"""
import argparse
from collections import deque
import hashlib
import json
import math
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from generate_japan_ground import terrain_fields, value_noise

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "data/scenarios/japan_1400"
SEED = 140020261212
COAST_GUARD = 3.5
RIVER_MARGIN = 3.5
TILE_SIZE = 48.0


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pieces(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    return [p for child in geometry.geoms for p in pieces(child)]


def raster(geometry, size, world_size, antialias=1):
    target = (size[0]*antialias, size[1]*antialias)
    sx, sy = target[0]/world_size[0], target[1]/world_size[1]
    image = Image.new("L", target)
    pen = ImageDraw.Draw(image)
    for polygon in pieces(geometry):
        pen.polygon([(x*sx, y*sy) for x, y in polygon.exterior.coords], fill=255)
        for hole in polygon.interiors:
            pen.polygon([(x*sx, y*sy) for x, y in hole.coords], fill=0)
    # BOX has finite half-pixel support; Lanczos could introduce nonzero alpha
    # several pixels beyond the legal/coast guard, particularly at high zoom.
    return image.resize(size, Image.Resampling.BOX) if antialias > 1 else image


def noise(size, world_size, seed, scale):
    rng = np.random.default_rng(seed)
    nx, ny = math.ceil(world_size[0]/scale)+2, math.ceil(world_size[1]/scale)+2
    values = rng.random((ny, nx), dtype=np.float32)
    return np.asarray(Image.fromarray(values).resize(size, Image.Resampling.BICUBIC), dtype=np.float32)


def fbm(size, world_size, seed):
    result = np.zeros((size[1], size[0]), dtype=np.float32)
    for offset, scale, weight in ((0, 76., .66), (1, 31., .25), (2, 11., .09)):
        result += noise(size, world_size, seed+offset*101, scale)*weight
    return np.clip(result, 0., 1.)


def smoothstep(array, low, high):
    t = np.clip((array-low)/max(.00001, high-low), 0., 1.)
    return t*t*(3.-2.*t)


def soften_settlements(red, green, sites, world, world_size):
    # Protect the actual small built core, rather than shaving every possible
    # future transparent billboard footprint out of the physical landscape.
    # Roofs render above this terrain; light soil/crop detail may remain beside
    # them. Smooth irregular density transitions never punch circular A holes.
    height, width = red.shape
    sx, sy = width/world_size[0], height/world_size[1]
    forest_factor = np.ones(red.shape, dtype=np.float32)
    field_factor = np.ones(red.shape, dtype=np.float32)
    capitals = {c.get("capital") for c in world["countries"].values()}
    for pid, site in sorted(sites.items()):
        core = 3.2 if pid in capitals else 2.5
        outer = core+10.5
        x0, x1 = max(0, int((site[2]-outer*1.5)*sx)), min(width, math.ceil((site[2]+outer*1.5)*sx))
        y0, y1 = max(0, int((site[3]-outer*1.5)*sy)), min(height, math.ceil((site[3]+outer*1.5)*sy))
        if x1 <= x0 or y1 <= y0:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1]
        dx, dy = (xx+.5)/sx-site[2], (yy+.5)/sy-site[3]
        distance = np.hypot(dx, dy)
        # A nonperiodic coherent field replaces radial lobes/regular arcs.
        local_x, local_y = (xx+.5)/sx, (yy+.5)/sy
        organic = distance*(.84+.32*value_noise(local_x, local_y, 9.5, 20261213+int(pid.rsplit("-", 1)[-1])))
        f = .08+.92*smoothstep(organic, core*.75, outer)
        g = .30+.70*smoothstep(organic, core*.4, core+6.)
        forest_factor[y0:y1, x0:x1] = np.minimum(forest_factor[y0:y1, x0:x1], f)
        field_factor[y0:y1, x0:x1] = np.minimum(field_factor[y0:y1, x0:x1], g)
    return np.uint8(red.astype(np.float32)*forest_factor), np.uint8(green.astype(np.float32)*field_factor)


def remove_specks(array, minimum):
    active = array > 28
    seen = np.zeros(active.shape, dtype=np.bool_)
    height, width = active.shape
    removed = 0
    for y, x in zip(*np.where(active)):
        if seen[y, x]:
            continue
        queue = deque([(int(y), int(x))])
        seen[y, x] = True
        component = []
        while queue:
            row, col = queue.popleft()
            component.append((row, col))
            for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                yy, xx = row+dy, col+dx
                if 0 <= yy < height and 0 <= xx < width and active[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    queue.append((yy, xx))
        if len(component) < minimum:
            for yy, xx in component:
                array[yy, xx] = 0
            removed += 1
    return removed


def field_parcels(world, shapes, legal, size, world_size, field_noise, farmland_prior, broad):
    green = Image.new("L", size)
    blue = Image.new("L", size)
    gp, bp = ImageDraw.Draw(green), ImageDraw.Draw(blue)
    sx, sy = size[0]/world_size[0], size[1]/world_size[1]
    count = 0
    # One smoothly deformed grid spans Japan. Province IDs only contribute a
    # blurred agrarian probability, never parcel clipping edges or orientations.
    step_x, step_y = 18., 12.
    cols, rows = math.ceil(world_size[0]/step_x)+1, math.ceil(world_size[1]/step_y)+1
    yy, xx = np.mgrid[0:rows+1, 0:cols+1]
    nx, ny = xx*step_x, yy*step_y
    nodes_x = nx+(value_noise(nx, ny, 153., 2026121)-.5)*36.+(value_noise(nx, ny, 59., 2026122)-.5)*9.
    nodes_y = ny+(value_noise(nx, ny, 167., 2026123)-.5)*32.+(value_noise(nx, ny, 64., 2026124)-.5)*8.
    rng = random.Random(SEED+919)
    for row in range(rows):
        for col in range(cols):
            coords = [(nodes_x[y, x], nodes_y[y, x]) for y, x in ((row,col),(row,col+1),(row+1,col+1),(row+1,col))]
            cx, cy = sum(p[0] for p in coords)/4, sum(p[1] for p in coords)/4
            if not (0 <= cx < world_size[0] and 0 <= cy < world_size[1]):
                continue
            px, py = min(size[0]-1, int(cx*sx)), min(size[1]-1, int(cy*sy))
            intent = field_noise[py, px]*.58+farmland_prior[py, px]*.42-min(1., broad[py, px]/1100.)*.13
            if farmland_prior[py, px] < .08 or intent < .49:
                continue
            parcel = Polygon(coords)
            if not parcel.is_valid:
                continue
            parcel = parcel.buffer(-.55, join_style="mitre").intersection(legal)
            if parcel.area < 24.:
                continue
            angle = math.atan2(coords[1][1]-coords[0][1], coords[1][0]-coords[0][0])
            turns = ((angle-math.pi*.5)/math.tau) % 1.
            cover = rng.randint(183, 250)
            for piece in pieces(parcel):
                coordinates = [(x*sx, y*sy) for x, y in piece.exterior.coords]
                gp.polygon(coordinates, fill=cover)
                bp.polygon(coordinates, fill=round(turns*255))
                for hole in piece.interiors:
                    h = [(x*sx, y*sy) for x, y in hole.coords]
                    gp.polygon(h, fill=0)
                    bp.polygon(h, fill=0)
            count += 1
    # A small fractional-pixel fade leaves visible levee/soil gaps at close zoom.
    return green.filter(ImageFilter.GaussianBlur(.35)), blue, count


def material_sample(path, wx, wy, turns=0.):
    image = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)/255.
    theta = turns*math.tau
    x = (wx*np.cos(theta)+wy*np.sin(theta))/TILE_SIZE
    y = (-wx*np.sin(theta)+wy*np.cos(theta))/TILE_SIZE
    ix = np.mod(x*image.shape[1], image.shape[1]).astype(np.int32)
    iy = np.mod(y*image.shape[0], image.shape[0]).astype(np.int32)
    return image[iy, ix]


def make_preview(path, mask, world, shapes, world_size):
    width, height = mask.size
    base = Image.new("RGB", mask.size, "#7cb3bd")
    pen = ImageDraw.Draw(base)
    sx, sy = width/world_size[0], height/world_size[1]
    for pid, shape in shapes.items():
        color = world["countries"].get(world["provinces"][pid].get("owner"), {}).get("color", "#b0b59b")
        for p in pieces(shape):
            pen.polygon([(x*sx, y*sy) for x, y in p.exterior.coords], fill=color)
    channels = np.asarray(mask, dtype=np.float32)/255.
    yy, xx = np.mgrid[0:height, 0:width]
    wx, wy = (xx+.5)/sx, (yy+.5)/sy
    forest = material_sample(ROOT/"assets/terrain/forest_topdown_tile.png", wx, wy)
    fields = material_sample(ROOT/"assets/terrain/fields_topdown_tile.png", wx, wy, channels[:, :, 2])
    color = np.asarray(base, dtype=np.float32)/255.
    fa = (channels[:, :, 0]*channels[:, :, 3]*.63)[:, :, None]
    ga = (channels[:, :, 1]*channels[:, :, 3]*.58)[:, :, None]
    color = color*(1-fa)+forest*fa
    color = color*(1-ga)+fields*ga
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.uint8(np.clip(color, 0, 1)*255)).save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=SCENARIO)
    parser.add_argument("--width", type=int, default=2048)
    parser.add_argument("--output", type=Path, default=ROOT/"assets/terrain/japan_1400_landscape_mask.png")
    parser.add_argument("--manifest", type=Path, default=SCENARIO/"landscape.json")
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--allow-no-rivers", action="store_true", help="Explicit provisional scratch preview only")
    args = parser.parse_args()
    world_path, geometry_path = args.scenario/"map.json", args.scenario/"polygons.json"
    sites_path, rivers_path = args.scenario/"settlement_sites.json", args.scenario/"rivers.json"
    if not rivers_path.exists() and not args.allow_no_rivers:
        raise ValueError("Production bake requires the final rivers.json; use --allow-no-rivers only for a scratch preview")
    world, source, sites = load(world_path), load(geometry_path), load(sites_path)
    world_size = (world["width"], world["height"])
    size = (args.width, round(args.width*world_size[1]/world_size[0]))
    shapes = {pid: shapely.union_all([Polygon(r) for r in rings]) for pid, rings in source["polygons"].items()
              if not world["provinces"][pid].get("water", False)}
    water = shapely.union_all([Polygon(r) for pid, rings in source["polygons"].items() if world["provinces"][pid].get("water", False) for r in rings])
    raw_land = shapely.union_all(list(shapes.values()))
    # Remove inherited microscopic polygon-seam holes before erosion, without
    # inventing dry land: the separately buffered true water is always excluded.
    clean_land = shapely.union_all([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area >= .01]) for p in pieces(raw_land)])
    lake_path = args.scenario / "source_geography/natural_earth_lakes.geojson"
    if lake_path.exists():
        from shapely.geometry import shape
        lakes = [shape(f["geometry"]) for f in load(lake_path)["features"]]
        water = shapely.union_all([water, *lakes])
    legal = clean_land.buffer(-COAST_GUARD).difference(water.buffer(COAST_GUARD))
    river_buffers = []
    rivers = load(rivers_path) if rivers_path.exists() else {"rivers": []}
    for river in rivers["rivers"]:
        if len(river.get("points", [])) > 1:
            river_buffers.append(LineString(river["points"]).buffer(float(river["width_map_units"])*.5+RIVER_MARGIN))
    if river_buffers:
        legal = legal.difference(shapely.union_all(river_buffers))
    alpha_image = raster(legal, size, world_size, antialias=2)
    alpha = np.asarray(alpha_image, dtype=np.float32)/255.
    broad, detailed, ridges = terrain_fields(size, world_size)
    forest_shapes = [s for pid, s in shapes.items() if world["provinces"][pid].get("vegetation") == "Forest"]
    farmland_shapes = [s for pid, s in shapes.items() if world["provinces"][pid].get("vegetation") == "Farmlands"]
    # Wide geographic priors retain the source's biome tendencies without any
    # hard province-boundary cut. Fine contours come from directed relief noise.
    blur = 18.*size[0]/world_size[0]
    forest_prior = np.asarray(raster(shapely.union_all(forest_shapes), size, world_size).filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32)/255.
    farmland_prior = np.asarray(raster(shapely.union_all(farmland_shapes), size, world_size).filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32)/255.
    forest_noise = fbm(size, world_size, SEED)
    score = ridges*.52+forest_noise*.31+forest_prior*.17-farmland_prior*.12+np.clip(broad/1500.,0,1)*.07
    allowed = alpha > .75
    threshold = float(np.quantile(score[allowed], .66))
    forest = smoothstep(score, threshold-.035, threshold+.035)*(1.-smoothstep(broad,2100.,2800.))
    local_counts = {"method": "continuous geographic biome priors + actual DEM slope/elevation", "target_eligible_coverage": .34, "threshold": threshold}
    forest_u8 = np.uint8(np.clip(forest*255., 0, 255))
    forest_u8[alpha < .5] = 0
    specks = remove_specks(forest_u8, minimum=max(12, round(45.*size[0]*size[1]/(world_size[0]*world_size[1]))))
    red = np.asarray(Image.fromarray(forest_u8).filter(ImageFilter.GaussianBlur(.35)), dtype=np.uint8).copy()
    fields, rotations, parcels = field_parcels(world, shapes, legal, size, world_size, fbm(size, world_size, SEED+717), farmland_prior, broad)
    green, blue = np.array(fields), np.array(rotations)
    red = np.uint8(red.astype(np.float32)*(1.-.95*green.astype(np.float32)/255.))
    red, green = soften_settlements(red, green, sites, world, world_size)
    # Keep data zero in forbidden areas, not just visually hidden by alpha.
    outside = alpha <= 0.
    red[outside], green[outside], blue[outside] = 0, 0, 0
    mask = Image.merge("RGBA", (Image.fromarray(red), Image.fromarray(green), Image.fromarray(blue), alpha_image))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    mask.save(args.output, optimize=True)
    material_paths = (ROOT/"assets/terrain/forest_topdown_tile.png", ROOT/"assets/terrain/fields_topdown_tile.png")
    sources = {p.name: digest(p) for p in (world_path, geometry_path, sites_path, *material_paths) + ((rivers_path,) if rivers_path.exists() else ())}
    dem_path = args.scenario/"source_geography/japan_dem_z8.png"
    sources[dem_path.name] = digest(dem_path)
    if lake_path.exists(): sources[lake_path.name] = digest(lake_path)
    manifest = {"schema": 1, "map_id": "japan_1400", "world_rect": [0, 0, *world_size], "pixel_size": list(size),
                "mask_texture": "res://assets/terrain/japan_1400_landscape_mask.png",
                "forest_texture": "res://assets/terrain/forest_topdown_tile.png",
                "field_texture": "res://assets/terrain/fields_topdown_tile.png", "tile_size": TILE_SIZE,
                "base_texture": "res://assets/terrain/japan_1400_ground.jpg", "base_metadata": "res://data/scenarios/japan_1400/ground.json",
                "blue_channel": "field_rotation_turns", "material_uv_rotation": "inverse of blue * 2pi",
                "mask_color_space": "linear_data", "channels": {"r": "forest_cover", "g": "field_cover", "b": "field_rotation_turns", "a": "legal_land_exclusions"},
                "source_sha256": sources, "mask_sha256": digest(args.output), "seed": SEED,
                "coast_guard": COAST_GUARD, "river_margin": RIVER_MARGIN,
                "settlement_policy": {"alpha_holes": False, "town_core": 2.5, "capital_core": 3.2,
                    "forest_floor": .08, "field_floor": .30, "irregular_transition_width": 10.5,
                    "roof_pixels_occlude_terrain": True},
                "provisional_without_rivers": not rivers_path.exists(), "local_forest_parameters": local_counts,
                "legal_area": legal.area, "forest_visible_pixels": int(np.count_nonzero((red > 32) & (alpha > .5))),
                "field_visible_pixels": int(np.count_nonzero((green > 32) & (alpha > .5))),
                "rice_field_parcels": parcels, "removed_forest_specks": specks,
                "notes": "Macro UV must not be warped; only repeating material UV may vary. Coast guard includes linear sampling support."}
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if args.preview:
        make_preview(args.preview, mask, world, shapes, world_size)
    print(f"Saved {args.output}: {size[0]}x{size[1]} RGBA mask; {parcels} field parcels; rivers {len(rivers['rivers'])}; legal {legal.area:.1f}world2")


if __name__ == "__main__":
    main()
