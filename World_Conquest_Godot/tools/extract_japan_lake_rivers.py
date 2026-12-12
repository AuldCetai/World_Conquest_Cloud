"""Rebuild the compact WGS84 lake outlet survey excerpt from local NII files.

Download each stream.json listed in SOURCES from the indicated public URL
into one directory as <ten-digit-river-code>.json, then run this tool with
that directory. Normal river baking uses the shipped excerpt directly.
"""
import argparse
from collections import defaultdict
import hashlib
import heapq
import json
from math import dist
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, shape
from shapely.ops import nearest_points

from japan_lake_water import lake_records
from prepare_japan_rivers import ROOT, write_json


SOURCES = {
    "biwa": ("Seta–Uji–Yodo", ["8606040001", "8606040004"], (135.426, 34.656)),
    "towada": ("Oirase", ["0200750001"], (141.463, 40.602)),
    "toya": ("Sobetsu–Osaru", ["0100980002", "0100980001"], (140.836, 42.473)),
    "inawashiro": ("Nippashi–Agano", ["8404020244", "8404020001", "8404030002", "8404030001"],
                   (139.071, 37.9477)),
    "chuzenji": ("Daiya–Kinugawa", ["8303030246", "8303030203", "8303030152", "8303030001"],
                 (140.852, 35.741)),
}


def surveyed_path(lines, start, end):
    """Follow connected survey lines, preserving their direction along this itinerary."""
    graph = defaultdict(dict)
    ends = set()
    for line in shapely.get_parts(shapely.union_all(lines)):
        points = list(line.coords)
        ends.update((points[0], points[-1]))
        for a,b in zip(points, points[1:]):
            graph[a][b] = graph[b][a] = dist(a,b)
    vertices = list(graph)
    points = [Point(v) for v in vertices]
    index = shapely.STRtree(points)
    # Prefectural datasets occasionally disagree over the final few metres
    # of a shared segment. Prefer an actual surveyed edge to crossing a gap.
    for a in ends:
        for i in index.query(Point(a), predicate="dwithin", distance=.003):
            b = vertices[i]
            if a != b and b not in graph[a]:
                graph[a][b] = graph[b][a] = .05 + dist(a,b)
    first, last = (vertices[index.nearest(point)] for point in (start, end))
    heap, best, previous = [(0., first)], {first: 0.}, {}
    while heap:
        cost, a = heapq.heappop(heap)
        if cost != best[a]:
            continue
        if a == last:
            path = [a]
            while a != first:
                a = previous[a]
                path.append(a)
            return path[::-1]
        for b, weight in graph[a].items():
            new = cost + weight
            if new < best.get(b, float("inf")):
                best[b], previous[b] = new, a
                heapq.heappush(heap, (new,b))
    raise ValueError(f"No surveyed path between {start} and {end}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("--scenario", type=Path, default=ROOT / "data/scenarios/japan_1400")
    args = parser.parse_args()
    records = {lake["id"]: lake for lake in lake_records(args.scenario)}
    features, sources = [], {}
    for key, (name, codes, target) in SOURCES.items():
        sections = []
        for code in codes:
            raw = (args.downloads / (code + ".json")).read_bytes()
            sections.append([shape(f["geometry"]) for f in json.loads(raw)["features"]])
            sources[code] = {"url": f"https://geoshape.ex.nii.ac.jp/river/resource/{code[:6]}/{code}/stream.json",
                             "sha256": hashlib.sha256(raw).hexdigest()}
        x,y = records[key]["outlet"]
        start = Point(128.5 + x * 17.8 / 3000, 45.8 - y * 16.1 / 2400)
        shapes = [shapely.union_all(section) for section in sections]
        joints = [(None, start)] + [nearest_points(a,b) for a,b in zip(shapes,shapes[1:])] + [(Point(target), None)]
        points = []
        for i, section in enumerate(sections):
            path = surveyed_path(section, joints[i][1], joints[i+1][0])
            points.extend(path[1:] if points and path[0] == points[-1] else path)
        line = LineString(points).simplify(.00085)
        features.append({"type": "Feature", "properties": {"lake": key, "name": name, "source_codes": codes},
                         "geometry": {"type": "LineString", "coordinates": [[round(x,6),round(y,6)] for x,y in line.coords]}})
    write_json(args.scenario / "source_geography/lake_river_corridors.geojson", {
        "type":"FeatureCollection", "features":features, "source_files":sources,
        "attribution":"National Land Numerical Information River Dataset, National Institute of Informatics, derived from MLIT National Land Numerical Information. 『国土数値情報河川データセット』（NII作成）「国土数値情報」（国土交通省）を加工",
        "license":"CC BY 4.0", "license_url":"https://creativecommons.org/licenses/by/4.0/",
        "source_url":"https://geoshape.ex.nii.ac.jp/river/",
        "changes":"Selected, connected and simplified modern river surveys. The Kinu route uses the Kokai and lower Hitachi corridor to approximate the former Katori basin. The Agano uses the former shared Niigata mouth corridor. The Yodo follows the old Osaka branch. Contemporary banks approximate historical geography.",
        "historical_context":["https://www.kunaicho.go.jp/e-okotoba/02/address/koen-h21az-mizuforum5th.html",
                              "https://www.hrr.mlit.go.jp/agano/aganogawa/rekisi/index.html"]})


if __name__ == "__main__":
    main()
