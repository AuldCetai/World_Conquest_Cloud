"""Offline Japan strait crossings between road landings, in map units."""
import heapq
import json
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points


def _coast(folder):
    world = json.loads((folder / "map.json").read_text(encoding="utf-8"))
    raw = json.loads((folder / "polygons.json").read_text(encoding="utf-8"))["polygons"]
    land = shapely.union_all([Polygon(r) for pid, rings in raw.items()
                              if not world["provinces"][pid].get("water")
                              for r in rings if len(r) >= 3])
    # Same subpixel seam repair as the road baker. Fill all enclosed holes
    # so the crossing cannot cut through a lake or inland map seam.
    land = land.buffer(.002).buffer(-.002)
    return shapely.union_all([Polygon(p.exterior) for p in shapely.get_parts(land)])


def _water_path(start, end, candidates, guard):
    """Shortest visible route around headlands and islands, with dry clearance."""
    if not guard.intersects(LineString([start, end])):
        return np.array([start, end])
    points = np.vstack((start, end, candidates))
    estimate = np.linalg.norm(points - end, axis=1)
    cost = np.full(len(points), np.inf)
    cost[0] = 0.
    previous = np.full(len(points), -1)
    queue = [(estimate[0], 0., 0)]
    while queue:
        _, travelled, current = heapq.heappop(queue)
        if current == 1:
            path = []
            while current != -1:
                path.append(points[current])
                current = previous[current]
            return np.array(path[::-1])
        if travelled > cost[current]:
            continue
        proposed = travelled + np.linalg.norm(points - points[current], axis=1)
        possible = np.flatnonzero(proposed < cost)
        if not len(possible):
            continue
        origins = np.broadcast_to(points[current], (len(possible), 2))
        lines = shapely.linestrings(np.stack((origins, points[possible]), axis=1))
        clear = ~shapely.intersects(guard, lines)
        for node in possible[clear]:
            cost[node] = proposed[node]
            previous[node] = current
            heapq.heappush(queue, (cost[node] + estimate[node], cost[node], node))
    return None


def _round_turns(path, land):
    """Ease headland turns only when the entire curve stays offshore."""
    points = [path[0]]
    for a, corner, b in zip(path, path[1:], path[2:]):
        left, right = a - corner, b - corner
        before, after = np.linalg.norm(left), np.linalg.norm(right)
        radius = min(5., .40 * before, .40 * after)
        for scale in (1., .5, .25, .1):
            t = np.linspace(0., 1., 7)[:, None]
            curve = corner + radius * scale * ((1. - t)**2 * left / before + t**2 * right / after)
            if not land.intersects(LineString(curve)):
                points.extend(curve)
                break
        else:
            points.append(corner)
    points.append(path[-1])
    return np.asarray(points)


def strait_paths(folder, roads, pairs):
    """Return each ordered province pair's route from one dry ramp to the other."""
    if not pairs:
        return {}
    land = _coast(folder)
    offshore = land.buffer(.75, quad_segs=6)
    guard = land.buffer(.20, quad_segs=4)
    shapely.prepare(land)
    shapely.prepare(guard)
    candidates = np.unique(shapely.get_coordinates(offshore.simplify(.35)), axis=0)
    landings = {n["id"]: n["point"] for n in roads["nodes"] if n["kind"] == "landing"}
    approaches = {}
    for pid in sorted({p for pair in pairs for p in pair}):
        dry = landings["landing:" + pid]
        sea = nearest_points(Point(dry), offshore.boundary)[1]
        ramp = LineString([dry, sea])
        wet = ramp.difference(land)
        if wet.geom_type != "LineString" or wet.is_empty or ramp.length - wet.length > .55:
            raise ValueError(f"No short open-water access from {pid}")
        approaches[pid] = dry, np.asarray(wet.coords[0]), np.asarray(sea.coords[0])

    result = {}
    for a, b in pairs:
        dry_a, shore_a, start = approaches[a]
        dry_b, shore_b, end = approaches[b]
        padding = max(10., math.dist(start, end))
        nearby = ((candidates >= np.minimum(start, end) - padding) &
                  (candidates <= np.maximum(start, end) + padding)).all(axis=1)
        route = _water_path(start, end, candidates[nearby], guard)
        if route is None:
            route = _water_path(start, end, candidates, guard)
        if route is None:
            raise ValueError(f"Unreachable strait {a} to {b}")
        water = _round_turns(np.vstack((shore_a, route, shore_b)), land)
        sailing = LineString(water).simplify(.015)
        line = LineString([dry_a, *sailing.coords, dry_b])
        if not line.is_simple or sailing.intersection(land).length > .00001:
            raise ValueError(f"Strait {a} to {b} loops or crosses land")
        result[a, b] = [list(dry_a), *np.round(sailing.coords, 6).tolist(), list(dry_b)]
    return result
