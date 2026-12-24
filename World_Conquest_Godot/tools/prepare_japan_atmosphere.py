"""Bake the playable Japanese shoreline and seamless noise used by sea and sky."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops
import shapely
from shapely.geometry import Polygon

from prepare_japan_landscape import pieces, raster
from japan_lake_water import lake_geometry, lake_sources

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "data/scenarios/japan_1400"
OUT = ROOT / "Assets/terrain"


def seamless_noise(random, size, features):
    frequencies = np.fft.fftfreq(size) * size
    radius = np.hypot(frequencies[:, None], frequencies[None, :])
    spectrum = np.fft.fft2(random.standard_normal((size, size)))
    amplitude = np.exp(-.5 * (radius / features) ** 2)
    field = np.fft.ifft2(spectrum * amplitude).real
    return (field - field.mean()) / field.std()


def minimap_lake_paths(land_provinces, lakes):
    """Keep province clips separate so the political minimap can respect discovery."""
    paths = {}
    for pid, polygon in land_provinces.items():
        if not polygon.intersects(lakes):
            continue
        parts = []
        for region in pieces(polygon.intersection(lakes).simplify(.32)):
            for ring in [region.exterior, *region.interiors]:
                points = (f"{x:.2f},{y:.2f}" for x, y in list(ring.coords)[:-1])
                parts.append("M" + "L".join(points) + "Z")
        if parts:
            paths[pid] = "".join(parts)
    return paths


def main():
    source = json.loads((SCENARIO / 'map.json').read_text(encoding="utf-8"))
    rings = json.loads((SCENARIO / 'polygons.json').read_text())['polygons']
    land_provinces = {pid: shapely.union_all([Polygon(r) for r in region]) for pid, region in rings.items()
                      if not source['provinces'][pid].get('water')}
    land = shapely.union_all(list(land_provinces.values()))
    lakes = lake_geometry(SCENARIO)
    size, extent = (4096, 3277), (source['width'], source['height'])
    # Subtract water once so foreground islands survive regardless of polygon draw order.
    dry = ImageChops.subtract(raster(land, size, extent, antialias=2),
                              raster(lakes, size, extent, antialias=2))
    dry.save(OUT / 'japan_1400_land_coverage.png', optimize=True)
    # Exact triangles preserve small islands and the lake's shoreline at 16x.
    mesh = shapely.constrained_delaunay_triangles(lakes)
    triangles = [[round(x, 5), round(y, 5)] for tri in mesh.geoms
                 for x,y in list(tri.exterior.coords)[:3]]
    credit = json.loads(lake_sources(SCENARIO)[1].read_text(encoding="utf-8"))
    beds = {"triangles": triangles, "minimap_paths": minimap_lake_paths(land_provinces, lakes),
            "attribution": credit["attribution"] + " Lake Biwa: Natural Earth.",
            "source": credit["source_url"], "terms": credit["terms"]}
    (SCENARIO / 'lake_beds.json').write_text(json.dumps(beds, separators=(",",":")))
    rng = np.random.default_rng(14001212)
    planes = []
    for features in [(3, 10, 28, 73), (6, 18, 42, 100)]:
        clouds = sum(weight * seamless_noise(rng, 512, scale)
                     for weight, scale in zip((.72, .35, .18, .08), features))
        planes.append(np.uint8(np.clip(128 + 53 * clouds, 0, 255)))
    Image.fromarray(np.dstack((planes[0], planes[1], planes[0]))).save(OUT / 'sea_sky_noise.png', optimize=True)


if __name__ == '__main__':
    main()
