"""Bake the playable Japanese shoreline and seamless noise used by sea and sky."""
import json
from pathlib import Path

import numpy as np
from PIL import Image
import shapely
from shapely.geometry import Polygon, shape

from prepare_japan_landscape import raster

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "data/scenarios/japan_1400"
OUT = ROOT / "assets/terrain"


def seamless_noise(random, size, features):
    frequencies = np.fft.fftfreq(size) * size
    radius = np.hypot(frequencies[:, None], frequencies[None, :])
    spectrum = np.fft.fft2(random.standard_normal((size, size)))
    amplitude = np.exp(-.5 * (radius / features) ** 2)
    field = np.fft.ifft2(spectrum * amplitude).real
    return (field - field.mean()) / field.std()


def main():
    source = json.loads((SCENARIO / 'map.json').read_text(encoding="utf-8"))
    rings = json.loads((SCENARIO / 'polygons.json').read_text())['polygons']
    land = shapely.union_all([Polygon(r) for pid, region in rings.items()
                              if not source['provinces'][pid].get('water') for r in region])
    lake_source = json.loads((SCENARIO / 'source_geography/natural_earth_lakes.geojson').read_text())
    lakes = shapely.union_all([shape(feature["geometry"]) for feature in lake_source["features"]]).intersection(land)
    size, extent = (4096, 3277), (source['width'], source['height'])
    dry = raster(land.difference(lakes), size, extent, antialias=2)
    dry.save(OUT / 'japan_1400_land_coverage.png', optimize=True)
    # Exact triangles preserve small islands and the lake's shoreline at 16x.
    mesh = shapely.constrained_delaunay_triangles(lakes)
    triangles = [[round(x, 5), round(y, 5)] for tri in mesh.geoms
                 for x,y in list(tri.exterior.coords)[:3]]
    (SCENARIO / 'lake_beds.json').write_text(json.dumps({"triangles":triangles}, separators=(",",":")))
    rng = np.random.default_rng(14001212)
    planes = []
    for features in [(3, 10, 28, 73), (6, 18, 42, 100)]:
        clouds = sum(weight * seamless_noise(rng, 512, scale)
                     for weight, scale in zip((.72, .35, .18, .08), features))
        planes.append(np.uint8(np.clip(128 + 53 * clouds, 0, 255)))
    Image.fromarray(np.dstack((planes[0], planes[1], planes[0]))).save(OUT / 'sea_sky_noise.png', optimize=True)


if __name__ == '__main__':
    main()
