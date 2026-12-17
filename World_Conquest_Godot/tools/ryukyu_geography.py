"""Rebuild the Japanese campaign's southern islands in original Japan map units.

Use Python 3.12 and Shapely 2.1.2. The normal invocation uses the small
offline contour extract. See data/regions/ryukyu/coast_sources.md for credit,
the original public data and the optional --source import.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import shapely as geo
from shapely.affinity import affine_transform
from shapely.ops import nearest_points


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data/regions/ryukyu"
OUTLINE = DEST / "coast_input.json"
HASHES = {
    46: "18efd2d01ef85d22a9b256d301b4a29bb422fac273fdaf6a0f87d2d940eef055",
    47: "e456307cf15bd3fd436412fe8e5c9a978cf0d247a11c8f99f0d902557cfe94c4",
}
SX, SY = 3000 / 17.8, 2400 / 16.1
SEATS = {
    "Nakijin": (127.93028, 26.69083),
    "Urasoe": (127.73164, 26.24754),
    "Ozato": (127.689121, 26.128031),
}
# Modern local boundaries provide repeatable natural divides, grouped here
# into gameplay districts. Medieval borders and allegiances are approximate.
# Province, area, polity (or island group), terrain and source municipalities.
DISTRICTS = [
    ("Tokara", "Tokara", "Tokara", "Mountains", [46304]),
    ("Amami-Oshima", "Amami", "Amami", "Mountains", [46222, 46523, 46524, 46525, 46527]),
    ("Kikai", "Amami", "Amami", "Plains", [46529]),
    ("Tokunoshima", "Amami", "Amami", "Hills", [46530, 46531, 46532]),
    ("Okinoerabu", "Amami", "Amami", "Plains", [46533, 46534]),
    ("Yoron", "Amami", "Amami", "Plains", [46535]),
    ("Iheya", "Northern Islands", "Hokuzan", "Hills", [47359, 47360]),
    ("Ie", "Northern Islands", "Hokuzan", "Plains", [47315]),
    ("Kunigami", "Kunigami", "Hokuzan", "Mountains", [47301, 47302, 47303]),
    ("Nakijin", "Kunigami", "Hokuzan", "Hills", [47306, 47308]),
    ("Nago", "Kunigami", "Hokuzan", "Hills", [47209, 47313, 47314]),
    ("Yomitan", "Nakagami", "Chuzan", "Hills", [47311, 47324, 47325, 47326]),
    ("Katsuren", "Nakagami", "Chuzan", "Hills", [47213, 47211, 47327, 47328]),
    ("Urasoe", "Nakagami", "Chuzan", "Plains", [47205, 47208, 47201, 47329]),
    ("Ozato", "Shimajiri", "Nanzan", "Plains", [47210, 47212, 47350]),
    ("Tamagusuku", "Shimajiri", "Nanzan", "Hills", [47215, 47362, 47348]),
    ("Kerama", "Kerama", "Nanzan", "Hills", [47353, 47354]),
    ("Kume", "Kume", "Chuzan", "Hills", [47361, 47355, 47356]),
    ("Miyako", "Miyako", "Miyako", "Plains", [47214, 47375]),
    ("Ishigaki", "Yaeyama", "Yaeyama", "Hills", [47207]),
    ("Iriomote", "Yaeyama", "Yaeyama", "Mountains", [47381]),
    ("Yonaguni", "Yaeyama", "Yaeyama", "Hills", [47382]),
]


def dump(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8", newline="\n")


def extract(folder):
    towns = {}
    for code, digest in HASHES.items():
        raw = (folder / f"source-{code}.geojson").read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Different source edition for prefecture {code}")
        for feature in json.loads(raw)["features"]:
            towns[int(feature["id"])] = geo.geometry.shape(feature["geometry"]).buffer(0)
    outlines = {}
    for name, _, _, _, codes in DISTRICTS:
        group = geo.union_all([towns[i] for i in codes])
        parts = []
        for p in geo.get_parts(group):
            # Keep complete islands south of the old map edge. Exclude outlying
            # Senkaku rocks and tiny reefs, breakwaters and artificial quays.
            if p.bounds[3] > 29.7 or (name == "Ishigaki" and p.bounds[1] > 25):
                continue
            if p.area * SX * SY >= 3:
                parts.append(list(p.exterior.coords)[:-1])
        outlines[name] = parts
    dump(OUTLINE, outlines)


def project(lon, lat):
    return (lon - 128.5) * SX, (45.8 - lat) * SY


def coastline(source):
    pieces, names = [], []
    for name, rings in source.items():
        for ring in rings:
            p = geo.Polygon(ring)
            pieces.append(affine_transform(p, [SX, 0, 0, -SY, -128.5 * SX, 45.8 * SY]))
            names.append(name)
    assert geo.coverage_is_valid(pieces)
    # Simplify the shared province boundaries as a single coverage so that
    # the complete chain of nodes is exactly identical in either direction.
    by_name = {name: [] for name in source}
    for name, piece in zip(names, geo.coverage_simplify(pieces, .35)):
        poly = geo.orient_polygons(piece, exterior_cw=True)
        ring = [[round(x, 4), round(y, 4)] for x, y in list(poly.exterior.coords)[:-1]]
        assert all(-960 <= x <= 500 and 2400 <= y <= 3320 for x, y in ring)
        assert geo.Polygon(ring).is_valid and len(ring) >= 3
        by_name[name].append(ring)
    return by_name


def soften_naha(rings):
    """Replace modern parallel seawalls and straight runway fills with
    two short illustrative shorelines. Keep all inland borders shared."""
    for name, first, last, points in [
        ("Urasoe", (-136.37,2913.52), (-144.30,2925.11),
         [[-136.94,2914.32],[-136.86,2915.18],[-137.47,2916.43],
          [-138.32,2916.82],[-139.12,2917.73],[-139.74,2918.05],
          [-140.24,2918.89],[-139.76,2919.47],[-139.93,2920.04],
          [-141.65,2920.34],[-142.93,2920.21],[-143.85,2920.79],
          [-144.19,2921.43],[-143.96,2922.44],[-144.31,2923.02],
          [-144.37,2923.81],[-144.15,2924.34]]),
        ("Ozato", (-144.30,2925.11), (-141.50,2934.32),
         [[-143.61,2925.59],[-143.27,2926.24],[-142.41,2926.26],
          [-141.37,2926.97],[-140.46,2927.18],[-139.82,2928.05],
          [-139.97,2928.72],[-140.93,2929.47],[-141.71,2929.53],
          [-142.26,2930.07],[-142.25,2930.81],[-141.32,2931.36],
          [-140.81,2932.43],[-141.05,2933.11]])]:
        ring=max(rings[name],key=lambda r:geo.Polygon(r).area)
        i,j=(min(range(len(ring)),key=lambda k:math.dist(ring[k],target)) for target in (first,last))
        if math.dist(ring[i],first)>.03 or math.dist(ring[j],last)>.03:
            raise ValueError(f"{name} shoreline has changed, review the coastal control points")
        if i>j:
            ring[:]=ring[i:]+ring[:i]
            j=(j-i)%len(ring)
            i=0
        ring[i+1:j]=points


def anchor(name, p):
    # Preserve the capital's historic seat whenever it has room for a town.
    # Keep an unsafe seat as close to its location as the footprint permits.
    if name in SEATS:
        seat = geo.Point(project(*SEATS[name]))
        assert p.contains(seat)
        inland = p.buffer(-3.55)
        if not inland.is_empty:
            return nearest_points(seat, inland)[1]
    return geo.Point(geo.maximum_inscribed_circle(p, tolerance=.005).coords[0])


def build():
    rings = coastline(json.loads(OUTLINE.read_bytes()))
    soften_naha(rings)
    land = {}
    for name, parts in rings.items():
        parts.sort(key=lambda r: -geo.Polygon(r).area)
        land[name] = geo.MultiPolygon([geo.Polygon(r) for r in parts])
        assert land[name].is_valid
    assert geo.coverage_is_valid(list(land.values()))
    rows = []
    for name, area, kingdom, terrain, _ in DISTRICTS:
        p = land[name]
        center = [round(v, 4) for v in anchor(name, p.geoms[0]).coords[0]]
        assert p.contains(geo.Point(center))
        neighbors = [other for other, q in land.items()
                     if other != name and q.boundary.intersection(p.boundary).length > .001]
        rows.append(dict(name=name, area=area, kingdom=kingdom, terrain=terrain,
                         center=center, rings=rings[name], capital=name in SEATS, neighbors=neighbors))
        print(f"{name:15} {len(rings[name]):2} rings  {center!s:24} "
              f"clearance {p.boundary.distance(geo.Point(center)):.2f}  {', '.join(neighbors)}")
    assert sum(r["capital"] for r in rows) == 3
    dump(DEST / "coasts.json", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="directory with the original 46 and 47 extracts")
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    if args.source:
        extract(args.source)
    build()
