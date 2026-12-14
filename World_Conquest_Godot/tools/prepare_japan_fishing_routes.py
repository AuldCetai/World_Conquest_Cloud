"""Fit individual looping skiff tracks to surveyed Japanese fishing grounds.

Run after prepare_japan_fishing.py; no runtime pathfinding or collision checks.
The first 96 columns are equidistant points. Column 97 stores laps/hour and
the number of samples in a wake. Row order is salted by the source checksum.
"""
import argparse
import hashlib
import math
import random
import struct
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from japan_strait_paths import _coast
from prepare_japan_harbors import FOLDER, load, port_bounds
from prepare_japan_fishing import marches


COUNT = 96


def track(anchor, angle, reach, width, hand, bend):
    phase = np.linspace(0, 2 * math.pi, 192, endpoint=True)
    u = (1 - np.cos(phase)) * reach * .5
    v = hand * width * np.sin(phase) * (.5 + .072 * np.cos(phase))
    v += bend * np.sin(phase) ** 2 * width
    curve = anchor + (u + v * 1j) * complex(math.cos(angle), math.sin(angle))
    dist = np.r_[0., np.cumsum(np.abs(np.diff(curve)))]
    length = dist[-1]
    samples = np.interp(np.arange(COUNT) * length / COUNT, dist, curve)
    return np.column_stack([samples.real, samples.imag]).astype('<f4'), length


def bake():
    sites = load('fishing')['sites']
    ports = {r['province']: r for r in load("harbors")["harbors"]}
    polygons = load('polygons')['polygons']
    cells = {key: shapely.union_all([Polygon(r) for r in polygons[key] if len(r) >= 3])
             for key in {s[3] for boats in sites.values() for s in boats}}
    for zone in cells.values():
        shapely.prepare(zone)
    land = _coast(FOLDER)
    coast = shapely.STRtree(list(shapely.get_parts(land)))
    obstacles = shapely.STRtree([port_bounds(row)[0] for row in ports.values()] + list(marches()))
    anchors = [Point(s[:2]) for boats in sites.values() for s in boats]
    reserved = shapely.STRtree(anchors)
    result, paths, lengths = [], [], []
    for pid, boats in sites.items():
        port = ports[pid]
        for i, (x, y, _, cell) in enumerate(boats):
            anchor = complex(x, y)
            rng = random.Random(f'{pid}.{i}')
            bearing = math.atan2(y - port['point'][1], x - port['point'][0])
            # Tangent variations keep paths from reading as concentric circles.
            bearing += rng.uniform(-.45, .45)
            hand = rng.choice([1, -1])
            bend = rng.uniform(-.23, .23)
            neighbors = [path for path in paths if path.distance(anchors[len(paths)]) < 27.]
            neighbors = shapely.STRtree(neighbors)
            zone = cells[cell]

            def clear(line):
                if not zone.contains(line) or zone.boundary.distance(line) < 1.83:
                    return False
                if len(coast.query(line, predicate='dwithin', distance=4.2)):
                    return False
                if len(obstacles.query(line, predicate='dwithin', distance=2.1)):
                    return False
                if len(reserved.query(line, predicate='dwithin', distance=3.65)) > 1:
                    return False
                return not len(neighbors.query(line, predicate='dwithin', distance=3.65))

            points, length = np.tile([x, y], (COUNT, 1)).astype('<f4'), 0
            for reach in ([14, 11, 8, 6, 4] if i == 1 else [21, 17, 13, 10, 8, 6, 4]):
                size = reach * rng.uniform(.93, 1.08)
                width = max(3.2, size * rng.uniform(.36, .51))
                for j in range(19):
                    angle = bearing + ((j + 1) // 2) * (1 if j % 2 else -1) * (math.tau / 19)
                    candidate, run = track(anchor, angle, size, width, hand, bend)
                    if clear(LineString(np.vstack([candidate, candidate[0]]))):
                        points, length = candidate, run
                        break
                if length:
                    break
            laps = wake = 0.
            if length:
                # Integer periods make the standard one-hour shader wrap invisible.
                speed = rng.uniform(1.05, 1.48) if i == 1 else rng.uniform(1.44, 2.12)
                laps = round(3600. * min(length / 16., speed) / length)
                wake = min(19., (3.45 if i == 1 else 5.2) / length * COUNT)
            lengths.append(length)
            paths.append(LineString(np.vstack([points, points[0]])) if length else Point(x, y))
            result.append(points.tobytes() + struct.pack('<ff', laps, wake))
            if pid in ('JPN-000184', 'JPN-000391', 'JPN-000364'):
                print(pid, i, 'length', round(length, 1), 'bounds', np.round(paths[-1].bounds, 1))
    # Verify final polylines, including craft that stayed at their anchor.
    for i, path in enumerate(paths):
        assert not len(coast.query(path, predicate='dwithin', distance=4.17))
        assert not len(obstacles.query(path, predicate='dwithin', distance=2.08))
        assert all(path.distance(old) > 3.62 for old in paths[:i])
    print(len(result), 'boats;', len(result) - lengths.count(0), 'sailing; median route', np.median(lengths))
    digest = hashlib.sha256((FOLDER / 'fishing.json').read_bytes().replace(b'\r\n', b'\n')).digest()
    return b'JFS1' + digest + struct.pack('<I', len(result)) + b''.join(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    payload = bake()
    target = FOLDER / 'fishing_routes.bin'
    if args.check:
        assert target.read_bytes() == payload
    else:
        target.write_bytes(payload)
