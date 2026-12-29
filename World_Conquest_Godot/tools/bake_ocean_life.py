"""Bake visual-only shoals, flocks and pods on the bluewater survey.

Python + NumPy + Shapely 2.1, from the project root. Every anchor is
quantized *before* validation. No game state, navigation or weather changes.
"""
from pathlib import Path
import struct
import zlib
import json
import numpy as np
import shapely as g

REG = Path(__file__).resolve().parents[1] / 'data/regions'
OUTPUT = REG / 'bluewater/ocean_life.bin'
ORIGIN = np.array([-7600., -5580.])
SPAN = np.array([21600, 25600])
# Far passages, intermediate leads and intimate local shoals.
SIZES = (472, 181, 74)
# Half-span of the complete track plus animated wings, tails and wake.
# The polar flock flies over floating ice and may cross tiny islets.
# Indices: none, humpback, pair, orcas, flying fish, terns, petrels.
MARGINS = np.array([0., 48., 57., 57., 26., 9., 9.])
# A handful of recurring encounters, by island or sea. A nearby cell
# centre is never forced through a shore to meet an art direction mark.
GUIDES = [
    (12440, 3752, 2), (12512, 3600, 5), (12620, 3813, 4),  # Maui
    (-5629, 4934, 2), (-5720, 4970, 5), (-5620, 5050, 4),  # Andaman
    (4466, 9436, 2), (4600, 9490, 4), (9185, 12044, 1),
    (6707, 17306, 6), (6769, 17291, 6), (7440, 14920, 3),
]


def bake():
    rows = json.loads(zlib.decompress((REG / 'seaways/water_geometry.json.z').read_bytes()))
    cells = [g.from_wkb(w) for k, w in rows.items() if 10000 <= int(k.split('-')[1]) < 10154]
    assert len(cells) == 154
    sea = g.union_all(cells, grid_size=.0001)
    g.prepare(sea)
    # Coast and chart boundaries are equally hard limits on swimming.
    rings = g.get_rings(g.get_parts(sea))
    coords, index = g.get_coordinates(rings, return_index=True)
    links = np.stack([coords[:-1], coords[1:]], axis=1)[index[:-1] == index[1:]]
    shore = g.STRtree(g.linestrings(links))

    def classify(points):
        wet = g.contains_xy(sea, points[:, 0], points[:, 1])
        d = np.full(len(points), 120.)
        valid = np.flatnonzero(wet)
        pair, dist = shore.query_nearest(g.points(points[wet]), max_distance=120,
                                        return_distance=True, all_matches=False)
        d[valid[pair[0]]] = dist
        return wet, d

    rng = np.random.default_rng(34911)
    reserved = np.array([(x, y) for x, y, _ in GUIDES])
    payload = bytearray(b'WCLIFE01')
    counts = np.zeros(7, dtype=int)
    prev_swim = np.empty((0, 2))
    prev_radius = np.empty(0)
    for tier, size in enumerate(SIZES):
        cols, rows = (SPAN + size - 1) // size
        ij = np.indices((rows, cols))[::-1].reshape(2, -1).T
        grid = ORIGIN + ij * size
        offset = rng.integers(30, 226, size=ij.shape)
        fixed = {}
        if tier == 0:
            for x, y, kind in GUIDES:
                u, v = np.floor_divide(np.array([x, y]) - ORIGIN, size).astype(int)
                j = u + v * cols
                if j not in fixed:
                    fixed[j] = kind
                    offset[j] = np.rint((np.array([x, y])-grid[j]) * 255 / size)
        centers = grid + offset * (size / 255.)
        points = g.points(centers)
        wet, dist = classify(centers)
        lat = 45.8 - centers[:, 1] * (16.1 / 2400.)
        temperate = np.abs(lat)
        # Keep swimming mammals out of solid pack ice. Large petrels
        # and albatrosses follow the ice edge instead.
        ice = (lat < -56.) | (lat > 63.)
        coin = rng.random(len(ij))
        tropical = (temperate < 28.) & (tier > 0)
        birds = (dist < 57.) | (coin < .19) | ice
        mammal = np.where((temperate > 40.) & (coin < .78), 3,
                          np.where(coin < .61, 2, 1))
        kind = np.where(birds, np.where(temperate > 43., 6, 5),
                        np.where(tropical & (coin < .68), 4, mammal))
        occupied = rng.random(len(ij)) < np.where(ice, .40, .79)
        for j, k in fixed.items():
            kind[j] = k
            occupied[j] = True
        if tier:
            # Even where tiers overlap, avoid two routes at the same spot.
            near = g.STRtree(g.points(reserved)).query(points, predicate='dwithin', distance=56.)
            occupied[near[0]] = False
        keep = wet & occupied & (dist >= MARGINS[kind])
        # A whale pod can reach 32 units either side of its anchor. Cull
        # crossing pods and shoals once, even across adjacent survey tiers.
        swimmers = np.flatnonzero(keep & (kind <= 4))
        wet_pts = points[swimmers]
        radius = np.where(kind[swimmers] <= 3, 37., 20.)
        if tier:
            hits = g.STRtree(g.points(prev_swim)).query(wet_pts, predicate='dwithin', distance=74.)
            lhs, rhs = hits
            span = np.linalg.norm(centers[swimmers[lhs]]-prev_swim[rhs], axis=1)
            keep[swimmers[lhs[span < radius[lhs]+prev_radius[rhs]]]] = False
        lhs, rhs = g.STRtree(wet_pts).query(wet_pts, predicate='dwithin', distance=74.)
        cut = lhs < rhs
        lhs, rhs = lhs[cut], rhs[cut]
        span = np.linalg.norm(centers[swimmers[lhs]]-centers[swimmers[rhs]], axis=1)
        for l, r in zip(lhs[span < radius[lhs]+radius[rhs]], rhs[span < radius[lhs]+radius[rhs]]):
            a, b = swimmers[l], swimmers[r]
            if keep[a] and keep[b]:
                keep[a if b in fixed else b] = False
        current = keep[swimmers]
        prev_swim = np.vstack([prev_swim, centers[swimmers[current]]])
        prev_radius = np.append(prev_radius, radius[current])
        kind[~keep] = 0
        assert np.all(dist[keep] >= MARGINS[kind[keep]])
        assert not np.any((kind > 0) & (kind <= 4) & ice)
        records = np.column_stack([offset, kind, rng.integers(0, 256, len(ij))]).astype('u1')
        records[~keep] = 0
        payload += struct.pack('<3I', size, cols, rows) + records.tobytes()
        reserved = np.vstack([reserved, centers[keep]])
        counts += np.bincount(kind[keep], minlength=7)
        print('Cell', size, 'active', int(keep.sum()), 'of', len(ij))
        for j in fixed:
            print('Pilot', *np.rint(centers[j]).astype(int), 'kind', kind[j], 'clearance', round(dist[j], 2))
    assert np.all(counts[1:] > 0)
    print('Species', counts, 'bytes', len(payload))
    OUTPUT.write_bytes(payload)


if __name__ == '__main__':
    bake()
