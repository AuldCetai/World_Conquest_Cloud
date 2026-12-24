"""Continuous nadir ground from the project-aligned real Terrarium DEM.

Both broad and fine relief come from measured/source elevation, including
negative sea depths. Only very small albedo grain is illustrative. No province
terrain classes, ownership, river lines, settlements or repeating image tiles
enter the image. See the adjacent DEM source/attribution JSON for provenance.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT/"data/scenarios/japan_1400"
DEM = (Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")
SEED = 1400261213


def lattice(ix, iy, seed):
    with np.errstate(over="ignore"):
        value = ix.astype(np.uint32)*np.uint32(73856093) ^ iy.astype(np.uint32)*np.uint32(19349663) ^ np.uint32(seed)
        value ^= value >> np.uint32(13)
        value *= np.uint32(1274126177)
        value ^= value >> np.uint32(16)
    return value.astype(np.float32)/np.float32(4294967295.)


def value_noise(x, y, scale, seed):
    u, v = x/scale, y/scale
    ix, iy = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    tx, ty = u-ix.astype(np.float32), v-iy.astype(np.float32)
    tx = tx*tx*tx*(tx*(tx*6.-15.)+10.)
    ty = ty*ty*ty*(ty*(ty*6.-15.)+10.)
    a = lattice(ix, iy, seed)*(1.-tx)+lattice(ix+1, iy, seed)*tx
    b = lattice(ix, iy+1, seed)*(1.-tx)+lattice(ix+1, iy+1, seed)*tx
    return (a*(1.-ty)+b*ty).astype(np.float32)


def elevation(size, path=DEM):
    if not path.exists():
        raise ValueError("The final project-aligned japan_dem_z8.png is required; no synthetic height fallback")
    image = Image.fromarray(np.asarray(Image.open(path), dtype=np.float32)-12000.)
    if image.size != size:
        image = image.resize(size, Image.Resampling.BILINEAR)
    return np.asarray(image, dtype=np.float32)


def blur_float(array, sigma):
    radius = max(1, math.ceil(sigma*3.))
    offsets = np.arange(-radius, radius+1, dtype=np.float32)
    weights = np.exp(-offsets*offsets/(2.*sigma*sigma))
    weights /= weights.sum()
    h, w = array.shape
    padded = np.pad(array, ((0,0),(radius,radius)), mode="edge")
    horizontal = np.zeros_like(array)
    for i, weight in enumerate(weights):
        horizontal += padded[:, i:i+w]*weight
    padded = np.pad(horizontal, ((radius,radius),(0,0)), mode="edge")
    result = np.zeros_like(array)
    for i, weight in enumerate(weights):
        result += padded[i:i+h]*weight
    return result


def coast_distance(land, size, world_size):
    # Exact Euclidean vector distances on a coarse guide, then continuous
    # interpolation. This affects only a several-hundred-unit far-ocean fade.
    import shapely
    from shapely.geometry import LineString
    from shapely.strtree import STRtree
    boundary = land.boundary
    lines = [boundary] if boundary.geom_type == "LineString" else list(boundary.geoms)
    chunks = []
    for line in lines:
        coords = np.asarray(line.coords)
        for i in range(0, len(coords)-1, 32):
            chunks.append(LineString(coords[i:i+33]))
    chunks = np.asarray(chunks, dtype=object)
    tree = STRtree(chunks)
    width, height = 384, round(384*world_size[1]/world_size[0])
    yy, xx = np.mgrid[0:height,0:width]
    points = shapely.points((xx.ravel()+.5)*world_size[0]/width, (yy.ravel()+.5)*world_size[1]/height)
    nearest = tree.nearest(points)
    distances = shapely.distance(points, chunks[nearest]).reshape(height,width).astype(np.float32)
    return np.asarray(Image.fromarray(distances).resize(size, Image.Resampling.BILINEAR), dtype=np.float32)


def terrain_fields(size, world_size=(3000., 2400.)):
    actual = np.maximum(elevation(size), 0.)
    detailed = blur_float(actual, .55)
    broad = blur_float(actual, 3.0)
    gy, gx = np.gradient(detailed, world_size[1]/size[1], world_size[0]/size[0])
    ruggedness = np.clip(np.hypot(gx, gy)/220., 0., 1.)
    return broad, detailed, ruggedness


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=4096)
    parser.add_argument("--output", type=Path, default=ROOT/"Assets/terrain/japan_1400_ground.jpg")
    parser.add_argument("--metadata", type=Path, default=SCENARIO/"ground.json")
    parser.add_argument("--manifest", type=Path, default=SCENARIO/"landscape.json")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    world = json.loads((SCENARIO/"map.json").read_text(encoding="utf-8"))
    size = (args.width, round(args.width*world["height"]/world["width"]))
    broad, detailed, ridges = terrain_fields(size)
    dx, dy = world["width"]/size[0], world["height"]/size[1]
    gy, gx = np.gradient(detailed, dy*744.6, dx)
    latitude = 45.8-(np.arange(size[1], dtype=np.float32)+.5)*16.1/size[1]
    gx /= (659.*np.cos(np.deg2rad(latitude)))[:, None]
    gx *= 2.2
    gy *= 2.2
    norm = np.sqrt(1.+gx*gx+gy*gy)
    shade = np.zeros_like(detailed)
    for lx, ly, lz, amount in ((-.58,-.58,.57,.60),(.52,-.58,.63,.25),(-.65,.15,.74,.15)):
        light = (-gx*lx-gy*ly+lz)/norm
        shade += np.clip(.61+.56*light, .45, 1.18)*amount
    local_relief = detailed-blur_float(detailed, 6.)
    shade *= 1.+np.clip(local_relief/450., -.20, .17)
    # Muted natural surface colours remain independent of political boundaries.
    stops = [0.,100.,300.,650.,1100.,1700.,2400.,3000.,3800.]
    colors = [(144,160,113),(133,154,106),(115,145,96),(101,132,90),(122,134,104),(151,148,125),(185,181,160),(212,210,195),(229,228,217)]
    xx = np.broadcast_to((np.arange(size[0], dtype=np.float32)+.5)[None,:]*dx, detailed.shape)
    yy = np.broadcast_to((np.arange(size[1], dtype=np.float32)+.5)[:,None]*dy, detailed.shape)
    variation = (value_noise(xx, yy, 1.7, SEED+69)-.5)*2.0
    rgb = np.empty((size[1], size[0], 3), dtype=np.uint8)
    for channel in range(3):
        color = np.interp(broad, stops, [p[channel] for p in colors])
        rgb[:, :, channel] = np.uint8(np.clip(color*shade+variation, 0, 255))
    from prepare_japan_landscape import pieces, raster
    from shapely.geometry import Polygon
    import shapely
    geometry = json.loads((SCENARIO/"polygons.json").read_text(encoding="utf-8"))["polygons"]
    land = shapely.union_all([Polygon(r) for pid, rings in geometry.items() if not world["provinces"][pid].get("water") for r in rings])
    # Continuous signed DEM bathymetry replaces the old L1/box coast halo.
    depth = np.maximum(0., -blur_float(elevation(size), 1.8))
    distance = coast_distance(land, size, (world["width"], world["height"]))
    fade = np.clip((distance-120.)/330., 0., 1.)
    fade = fade*fade*(3.-2.*fade)
    depth += fade*np.maximum(0., 3500.-depth)
    sea_stops = [0.,40.,200.,800.,2200.,4500.,8000.,11000.]
    sea_colors = [(89,143,150),(74,132,144),(54,111,132),(37,87,113),(25,65,91),(19,49,72),(15,38,59),(13,32,51)]
    ocean = np.empty_like(rgb)
    for channel in range(3):
        ocean[:,:,channel] = np.uint8(np.clip(np.interp(depth, sea_stops, [c[channel] for c in sea_colors]),0,255))
    water_image = Image.fromarray(ocean)
    land_mask = raster(land, size, (world["width"], world["height"]), antialias=2)
    output = Image.composite(Image.fromarray(rgb), water_image, land_mask)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.save(args.output, quality=92, subsampling=0, optimize=True)
    provenance = {"schema": 1, "texture": "res://Assets/terrain/japan_1400_ground.jpg", "world_rect": [0,0,world["width"],world["height"]],
                  "pixel_size": list(size), "projection": "vertical_orthographic", "seed": SEED,
                  "elevation_source": "project-aligned Mapzen Terrarium z8 real DEM (SRTM/GMTED/ETOPO1); PNG16 metres+12000",
                  "detail": "all relief and bathymetry from the actual DEM; tiny albedo grain only",
                  "source_metadata": "res://data/scenarios/japan_1400/source_geography/japan_dem_source.json",
                  "far_ocean_fade": {"distance": "Euclidean playable coastline", "world_start": 120., "world_end": 450., "depth_floor_far": 3500.},
                  "contains": {"rivers": False,"cities": False,"borders": False,"forest_canopies": False,"rice_rows": False},
                  "source_sha256": {DEM.name: hashlib.sha256(DEM.read_bytes()).hexdigest()},
                  "source_elevation_range_m": [int(v)-12000 for v in Image.open(DEM).getextrema()],
                  "texture_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}
    args.metadata.parent.mkdir(parents=True, exist_ok=True)
    args.metadata.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    manifest_path = args.manifest
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["base_texture"] = provenance["texture"]
        manifest["base_metadata"] = "res://data/scenarios/japan_1400/ground.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if args.preview:
        args.preview.parent.mkdir(parents=True, exist_ok=True)
        output.resize((1440, round(1440*size[1]/size[0])), Image.Resampling.LANCZOS).save(args.preview)
    print(f"Saved {args.output}: {size[0]}x{size[1]} RGB; DEM range {provenance['source_elevation_range_m']}m; no political classes or baked objects")


if __name__ == "__main__":
    main()
