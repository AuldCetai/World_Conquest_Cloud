"""Bake dry fort pads for the Ryukyu module. Use --check to audit without writing.

Trees are raw canopy.bin row numbers. Plants index the province's own
scenery.plants array. Both are zero based, before any runtime filtering.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import shapely as geo

from ryukyu_terrain import relief
from ryukyu_towns import _pads

ROOT = Path(__file__).resolve().parents[1]
REGION = ROOT / "data/regions/ryukyu"
BASE = ROOT / "data/scenarios/japan_1400"
OUTPUT = REGION / "fort_sites.json"
LIMIT = 3.10
GAP = .05
SHORE = .16


def read(path):
    return json.loads(path.read_bytes())


def footprints(g, scenery):
    # Reuse the full-build docks, mines, historical gusuku and path envelopes.
    roads, buildings, paths = _pads(g, scenery["sites"])
    pads = []
    for town in scenery["towns"].values():
        for key in ("site", "district"):
            row = town[key]
            pads.append(geo.Point(row[2:4]).buffer(row[4], quad_segs=48))
        pads.extend([geo.LineString(town["spur"]).buffer(.17),
                     geo.LineString([town["entry"], town["district"][:2]]).buffer(.17),
                     geo.Point(town["site"][:2]).buffer(.62)])
    return {"road": roads, "structure": buildings, "path": paths,
            "town": geo.union_all(pads)}


def canopy(scenery):
    # Landmark trees may reappear in classic mode. Only town clearings
    # are unconditional. Reserve the full moving frond, not just its trunk.
    wood = np.fromfile(REGION / "canopy.bin", "<f4").reshape(-1, 8)
    keep = np.delete(np.arange(len(wood)), scenery["town_clearings"])
    scale = read(BASE / "trees.json")["crown_scale"]
    crowns = [(*wood[i, :2], wood[i, 2] * scale, "", int(i)) for i in keep]
    for pid, rows in scenery["plants"].items():
        crowns.extend((v[0], v[1], v[2] * .53, pid, i) for i, v in enumerate(rows))
    return crowns, geo.STRtree([geo.Point(x, y) for x, y, *_ in crowns])


def shoulder_mesh(g):
    """Audit the actual clipped Float32 road surfaces, including their end caps."""
    offset, count, n = g["road_mesh"]["shoulders"]
    raw = (REGION / "roads.bin").read_bytes()
    vertices = np.frombuffer(raw, "<f4", count * 6, offset).reshape(-1, 6)
    indices = np.frombuffer(raw, "<u4", n, offset + count * 24).reshape(-1, 3)
    return geo.union_all(geo.polygons(vertices[indices, :2]))


def survey(pid, ground, reserved, trees, roads, town, heights):
    land = ground.buffer(-(SHORE - GAP)).difference(reserved)
    # Include the pole of each disconnected clearing, even on a narrow reef.
    poles = [geo.maximum_inscribed_circle(p, tolerance=.014).coords[0]
             for p in geo.get_parts(land) if p.area >= 1.]
    x0, y0, x1, y1 = land.bounds
    x = np.arange(x0, x1, .20)
    y = np.arange(y0, y1, .20)
    geo.prepare(land)
    j, i = np.nonzero(geo.contains_xy(land, x[None, :], y[:, None]))
    xy = np.vstack((np.column_stack((x[i], y[j])), poles)).round(5)
    size = np.minimum(LIMIT, geo.distance(geo.points(xy), land.boundary) - GAP)
    valid = size >= .65
    xy, size = xy[valid], size[valid]
    if not len(xy):
        raise ValueError(f"No dry fort site in {pid}")
    levels = relief(heights, x, y)
    ix = np.clip(np.rint((xy[:, 0]-x0)/.2).astype(int), 0, len(x)-1)
    iy = np.clip(np.rint((xy[:, 1]-y0)/.2).astype(int), 0, len(y)-1)
    hill = np.clip(levels[iy, ix] / max(30., float(levels.max())), 0., 1.)
    distance = np.linalg.norm(xy - town, axis=1)
    walk = geo.distance(geo.points(xy), roads)

    # Compare larger pads with smaller ones that spare the nearest crowns.
    # Evaluate all breakpoints in one pass so even a dense grove is cheap.
    crowns, index = trees
    row, col = index.query(geo.points(xy), predicate="dwithin", distance=size + 1.2)
    dist = geo.distance(geo.points(xy[row]), index.geometries[col])
    dist -= np.array([crowns[k][2] for k in col]) + GAP
    near = dist < size[row]
    row, col, dist = row[near], col[near], dist[near]
    # Plants outside this province are never eligible for clearing.
    cost = np.array([.032 if not crowns[k][3] else .19 if crowns[k][3] == pid else 100.
                     for k in col])
    ids = np.r_[row, np.arange(len(size))]
    radius = np.r_[dist, size]
    order = np.lexsort((radius, ids))
    ids, radius = ids[order], radius[order]
    total = np.r_[0., np.cumsum(np.r_[cost, np.zeros(len(size))][order])][:-1]
    penalty = total - total[np.unique(ids, return_index=True)[1]][ids]
    score = 1.30 * np.minimum(radius, 2.45) + .58 * radius - penalty
    # Keep a full-size garrison where it fits, then spare the denser groves.
    score += .82 * (radius >= 2.45)
    score += .22 * hill[ids] - .015 * distance[ids] - .028 * (walk[ids] - radius)
    score[radius < .65] = -np.inf
    best = int(np.argmax(score.round(7)))
    k = ids[best]
    point = geo.Point(xy[k])
    target = geo.shortest_line(point, roads).coords[1]
    angle = math.atan2(point.x - target[0], target[1] - point.y)
    result = dict(point=xy[k].tolist(), radius=math.floor(radius[best]*1000)/1000,
                  angle=round(angle, 6))
    for n in col[(row == k) & (dist < result["radius"])]:
        _, _, _, owner, slot = crowns[n]
        if owner and owner != pid:
            raise ValueError(f"{pid} affects a neighboring grove in {owner}")
        result.setdefault("plants" if owner else "trees", []).append(slot)
    for key in ("plants", "trees"):
        if key in result:
            result[key].sort()
    return result


def approaches(records, lands, obstacles, trees, roads):
    """Only add a gate lane if its full width reaches a clear public junction."""
    crowns, index = trees
    clear = [obstacles[k] for k in ("town", "structure", "path")]
    network = geo.union_all([target.geoms[0] for target in roads.values()])
    disks = {k: geo.Point(v["point"]).buffer(v["radius"], quad_segs=48)
             for k, v in records.items()}
    for pid, row in records.items():
        point = np.array(row["point"])
        forward = np.array([-math.sin(row["angle"]), math.cos(row["angle"])])
        gate = point + .8 * row["radius"] * forward
        # A clipped strip may end on the province boundary. Stop at the
        # nearest station that can hold the entire junction on this side.
        stations = roads[pid].geoms[0].intersection(lands[pid].buffer(-.18))
        if stations.is_empty:
            continue
        end = np.array(geo.shortest_line(geo.Point(gate), stations).coords[1])
        delta = end - gate
        length = np.linalg.norm(delta)
        if length > 5. or np.dot(delta, forward) < .9 * length:
            continue
        t = np.linspace(0., 1., 18 if length > 1.4 else 2)[:, None]
        for bend in ((.058, -.058) if length > 1.4 else (0.,)):
            curve = gate + t*delta + np.sin(math.pi*t)**2 * bend * np.array([-delta[1], delta[0]])
            path = geo.LineString(curve.round(6))
            pad = path.buffer(.11 + GAP)
            if not lands[pid].contains(pad) or any(pad.intersects(x) for x in clear):
                continue
            if any(pad.intersects(x) for k, x in disks.items() if k != pid):
                continue
            # Only the last few centimetres may meet the road centre line.
            if path.difference(geo.Point(end).buffer(.001)).intersects(network):
                continue
            if geo.Point(path.coords[-1]).distance(network) > .00001:
                continue
            remove = []
            for n in index.query(path, predicate="dwithin", distance=1.35):
                x, y, radius, owner, slot = crowns[n]
                if path.distance(geo.Point(x, y)) < radius + .11 + GAP:
                    remove.append((owner, slot))
            if any(owner not in ("", pid) for owner, _ in remove):
                continue
            for owner, slot in remove:
                key = "plants" if owner else "trees"
                row[key] = sorted(set(row.get(key, [])) | {slot})
            row["path"] = list(map(list, path.coords))
            clear.append(pad)
            break
    print("Connected gates", sum("path" in row for row in records.values()))


def validate(records, lands, obstacles, trees, roads):
    if set(records) != set(lands):
        raise ValueError("Fort sites and land provinces differ")
    gaps = {}
    crowns, index = trees
    for pid, site in records.items():
        point = geo.Point(site["point"])
        r = site["radius"]
        if not .65 <= r <= LIMIT or not lands[pid].contains(point):
            raise ValueError(f"Bad fort site in {pid}")
        actual = {"coast/border": point.distance(lands[pid].boundary) - r}
        actual.update({label: point.distance(area) - r for label, area in obstacles.items()})
        for n in index.query(point, predicate="dwithin", distance=r + 1.2):
            x, y, radius, owner, slot = crowns[n]
            key = "plants" if owner else "trees"
            if owner in ("", pid) and slot in site.get(key, []):
                continue
            actual[key] = min(actual.get(key, math.inf), math.dist((x, y), site["point"]) - radius - r)
        for label, gap in actual.items():
            if gap < (SHORE if label == "coast/border" else GAP) - .005:
                raise ValueError(f"{pid}: {label} gap {gap:.4f}")
            gaps[label] = min(gaps.get(label, math.inf), gap)
        target = geo.shortest_line(point, roads[pid]).coords[1]
        angle = math.atan2(point.x - target[0], target[1] - point.y)
        if abs(angle - site["angle"]) > .000001:
            raise ValueError(f"{pid}: gate faces away from the road")
        print(f"{pid}  r={r:.3f}  coast/border={actual['coast/border']:.2f}  "
              f"road={actual['road']:.2f}  trees={len(site.get('trees', []))}  "
              f"plants={len(site.get('plants', []))}")
    print(f"{len(records)} sites, {sum(v['radius'] >= 2.45 for v in records.values())} large, "
          f"{sum(len(v.get('trees', [])) for v in records.values())} trees, "
          f"{sum(len(v.get('plants', [])) for v in records.values())} plants cleared, 0 conflicts")
    print("Minimum gaps", {key: round(float(v), 4) for key, v in gaps.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate the shipped data without writing")
    args = parser.parse_args()
    g, scenery = read(REGION / "geometry.json"), read(REGION / "scenery.json")
    provinces = read(BASE / "campaign.json")["provinces"]
    ids = sorted(pid for pid in g["polygons"] if not provinces[pid]["water"])
    if set(ids) != set(scenery["towns"]):
        raise ValueError("Missing or obsolete Ryukyu towns")
    with np.load(REGION / "heights.npz") as source:
        heights = dict(source)
    trees = canopy(scenery)
    obstacles = footprints(g, scenery)
    reserved = geo.union_all(list(obstacles.values()))
    records, lands, roads = {}, {}, {}
    for pid in ids:
        town = scenery["towns"][pid]["site"][:2]
        land = geo.union_all([geo.Polygon(r).buffer(0) for r in g["polygons"][pid]])
        lands[pid] = next(x for x in geo.get_parts(land) if x.contains(geo.Point(town)))
        # The march anchor is on the road, but the visible town is offset.
        center = geo.Point(scenery["towns"][pid]["site"][2:4])
        network = geo.MultiLineString([[v[:2] for v in strip] for strip in g["road_paths"][pid]])
        roads[pid] = geo.GeometryCollection([network, center])
        records[pid] = survey(pid, lands[pid], reserved, trees, roads[pid], town, heights)
    approaches(records, lands, obstacles, trees, roads)
    if args.check and read(OUTPUT) != records:
        raise ValueError("Stale fort sites. Regenerate with ryukyu_fort_sites.py")
    obstacles["baked shoulders"] = shoulder_mesh(g)
    validate(records, lands, obstacles, trees, roads)
    if not args.check:
        OUTPUT.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
