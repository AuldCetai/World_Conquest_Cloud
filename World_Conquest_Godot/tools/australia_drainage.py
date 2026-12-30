"""Offline mainland Australian floodplain and salt-pan weights for relief shading.

The inputs are the Natural Earth 1:10m rivers + lake centerlines and lakes ZIPs.
These fields describe colour influence only. Clip them to the terrain land mask
when blending, particularly at river mouths.
"""

from pathlib import Path

import numpy as np
import shapefile
import shapely
from shapely.affinity import scale
from shapely.geometry import shape


_MAINLAND = (112.5, -39.2, 154.0, -10.5)
_KM_PER_DEGREE = 111.2


def _features(folder, dataset):
    with shapefile.Reader(str(folder / f"ne_10m_{dataset}.zip")) as reader:
        for item in reader.iterShapeRecords(bbox=_MAINLAND, fields=["featurecla", "scalerank"]):
            yield item.record, shape(item.shape.__geo_interface__)


def _window(feature, lon, lat, margin_km):
    """Project a small window at this feature's middle latitude for km distances."""
    west, south, east, north = feature.bounds
    dx = _KM_PER_DEGREE * np.cos(np.deg2rad((north + south) / 2))
    dy = _KM_PER_DEGREE
    cols = np.flatnonzero((lon >= west - margin_km / dx) & (lon <= east + margin_km / dx))
    rows = np.flatnonzero((lat >= south - margin_km / dy) & (lat <= north + margin_km / dy))
    x, y = np.meshgrid(lon[cols] * dx, lat[rows] * dy)
    return np.ix_(rows, cols), shapely.points(x, y), scale(feature, dx, dy, origin=(0, 0))


def rasterize(folder: Path, width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    """Return north-up float32 (river moisture, salt pan) arrays in [0, 1]."""
    lon = 111.5 + (np.arange(width) + 0.5) * 43 / width
    lat = -9.5 - (np.arange(height) + 0.5) * 35 / height
    moisture = np.zeros((height, width), dtype=np.float32)
    salt = np.zeros_like(moisture)

    # Keep river centerlines through present-day reservoirs to join the reaches.
    # Cartographic rank controls the artistic width. Blend a narrow riparian
    # band into a softer floodplain without accumulating excess at confluences.
    for record, river in _features(folder, "rivers_lake_centerlines"):
        sigma = 5.6 * 0.84 ** (record.scalerank - 3)
        strength = 0.52 if "Intermittent" in record.featurecla else 1.0
        region, points, line = _window(river, lon, lat, 10 * sigma)
        d2 = (shapely.distance(points, line) / sigma) ** 2
        wet = strength * (0.72 * np.exp(-0.5 * d2) + 0.28 * np.exp(-0.08 * d2))
        moisture[region] = np.maximum(moisture[region], wet)

    # Feather both sides of the actual shoreline, preserving inlets and islands.
    feather = max(2.4, 0.75 * _KM_PER_DEGREE * max(43 / width, 35 / height))
    for record, lake in _features(folder, "lakes"):
        if record.featurecla != "Alkaline Lake":
            continue
        region, points, polygon = _window(lake, lon, lat, feather)
        shapely.prepare(polygon)
        distance = shapely.distance(points, polygon.boundary)
        distance[~shapely.contains(polygon, points)] *= -1
        t = np.clip(0.5 + distance / (2 * feather), 0.0, 1.0)
        salt[region] = np.maximum(salt[region], t * t * (3 - 2 * t))

    return moisture, salt
