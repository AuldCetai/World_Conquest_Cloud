"""Bake the Japan campaign's non-playable land mask without introducing map IDs.

The shared Natural Earth public domain source and hash are documented in
data/regions/korea/SOURCES.md. Use --source ne_10m_admin_0_countries.geojson
to refresh foreign coastlines. With no source the shipped anonymous rings
are enough to validate and rebuild the triangle stream offline.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import shapely as geo
from shapely.affinity import affine_transform

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/regions/korea"
JAPAN = ROOT / "data/scenarios/japan_1400"
OUT = FOLDER / "unknown_lands.json"
SOURCE_SHA256 = "239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255"
SX, SY = 3000 / 17.8, 2400 / 16.1
OVERSCAN = 1500


def read(path):
    return json.loads(path.read_bytes())


def rings_for(name):
    for row in read(ROOT / "data/regions" / name / "coasts.json"):
        for ring in row["rings"]:
            yield geo.Polygon(ring)


def playable():
    provinces = read(JAPAN / "map.json")["provinces"]
    outlines = read(JAPAN / "polygons.json")["polygons"]
    for pid, rings in outlines.items():
        if not provinces[pid]["water"]:
            for ring in rings:
                if len(ring) >= 3:
                    yield geo.Polygon(ring).buffer(0)
    yield from rings_for("ryukyu")


def rounded(line):
    return np.round(line.coords, 4).tolist()


def paths(points, west, east):
    """Return both arcs, with the frontier first and oriented west to east."""
    index = points.index(west)
    loop = points[index:] + points[:index] + [west]
    stop = loop.index(east)
    if stop > len(loop) // 2:
        loop = loop[::-1]
        stop = loop.index(east)
    return loop[:stop+1], loop[stop:]


def extract(source, clip, original, frontier):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected Natural Earth edition")
    box = geo.box(128.5 + clip.bounds[0]/SX, 45.8 - clip.bounds[3]/SY,
                  128.5 + clip.bounds[2]/SX, 45.8 - clip.bounds[1]/SY)
    pieces = []
    for feature in json.loads(raw)["features"]:
        if feature["properties"]["ADM0_A3"] in {"JPN","PRK","KOR"}:
            continue
        shape = geo.geometry.shape(feature["geometry"])
        if not shape.intersects(box): continue
        projected = affine_transform(shape,[SX,0,0,-SY,-128.5*SX,45.8*SY])
        pieces.append(projected.intersection(clip))
    # Dissolve all administrative borders. Very small rocks use the same
    # cutoff as the campaign land survey. A ring carries no political data.
    land = geo.union_all(pieces)
    islands = sorted((p for p in geo.get_parts(land) if p.area >= 3),
                     key=lambda p: (-p.area,p.bounds))
    if any(p.interiors for p in islands):
        raise ValueError("Unexpected lake. Preserve its hole before triangulating.")
    front, coast = paths(rounded(islands[0].exterior)[:-1],original[0],original[-1])
    if front != original:
        raise ValueError("Source no longer shares the peninsula boundary")
    # Use the final Korean border vertices, including every extra intersection
    # created by district subdivision. Simplify the sea-facing arc only.
    offshore = geo.LineString(coast).simplify(.52)
    mainland = geo.Polygon(frontier + rounded(offshore)[1:-1])
    blocks = [mainland]
    for poly in islands[1:]:
        block = poly.simplify(.42, preserve_topology=True)
        blocks.append(geo.Polygon(rounded(block.exterior)))
    return [rounded(geo.orient_polygons(p,exterior_cw=True).exterior)[:-1] for p in blocks]


def build(source, check):
    x,y,width,height = read(JAPAN/"campaign.json")["world_rect"]
    bounds = [x-OVERSCAN,y-OVERSCAN,width+2*OVERSCAN,height+2*OVERSCAN]
    x,y,width,height = bounds
    clip = geo.box(x,y,x+width,y+height)
    original = read(FOLDER / "coast_input.json")["frontier"]
    peninsula = geo.union_all(list(rings_for("korea")))
    main = max(geo.get_parts(peninsula),key=lambda p:p.area)
    frontier, _ = paths(rounded(main.exterior)[:-1],original[0],original[-1])
    rings = extract(source,clip,original,frontier) if source else read(OUT)["rings"]
    shapes = [geo.Polygon(ring) for ring in rings]
    unknown = geo.MultiPolygon(shapes)
    if not unknown.is_valid:
        raise ValueError(geo.is_valid_reason(unknown))
    if not clip.covers(unknown):
        raise ValueError("Mask clipped outside the campaign overscan")
    joint = unknown.intersection(peninsula)
    if joint.area > 1e-8 or not joint.equals(geo.LineString(frontier)):
        raise ValueError("The Korean frontier has gaps or overlap")
    islands = list(playable())
    geo.prepare(unknown)
    if geo.intersects(unknown,islands).any():
        raise ValueError("Mask touches a playable Japanese or Ryukyu province")
    # Each triplet is a complete, independent face. Per-ring offsets let
    # overview and detail renderers cull disconnected outer islands cheaply.
    triangles, chunks = [], []
    for poly in shapes:
        faces = geo.constrained_delaunay_triangles(poly)
        if abs(poly.area-faces.area) > 1.e-6:
            raise ValueError("Incomplete triangulation")
        offset = len(triangles)
        vertices = geo.get_coordinates(faces).reshape(-1,4,2)[:,:3].reshape(-1,2)
        triangles.extend(vertices.tolist())
        x0,y0,x1,y1 = poly.bounds
        chunks.append([x0,y0,round(x1-x0,4),round(y1-y0,4),offset,len(vertices)])
    result = dict(schema=1,bounds=bounds,frontier=frontier,rings=rings,
                  triangles=triangles,chunks=chunks)
    raw = (json.dumps(result,allow_nan=False,separators=(",",":"))+"\n").encode()
    if check:
        if OUT.read_bytes()!=raw:
            raise ValueError("Stale unknown land mask")
    else:
        OUT.write_bytes(raw)
    print(f"{len(rings)} rings, {len(triangles)//3} triangles, "
          f"{len(frontier)} frontier vertices, {len(raw)} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    build(args.source,args.check)
