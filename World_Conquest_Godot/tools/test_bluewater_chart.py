"""Check the first bluewater release. Optionally compare with a pristine v295 tree."""
import argparse
import hashlib
import json
import struct
from collections import deque
from pathlib import Path

import numpy as np
import shapely as g

import scenery_cache_manifest as cache
from bluewater_chart import (ROOT, REG, PACK, CAMPAIGN, OLD, RECT, EXPANSION,
                             OUTER, load, digest, old_seas, polygons)


def fleet(root):
    blob = (root / REG / 'frontier/merchant_fleet.bin').read_bytes()
    assert blob[:8] == b'WCFLEET1'
    end = 12 + struct.unpack_from('<I', blob, 8)[0]
    meta = json.loads(blob[12:end])
    payload = blob[end:]
    assert hashlib.sha256(payload).hexdigest() == meta['sha256']
    offset = 32 * meta['vertices'] + 4 * meta['indices']
    tracks = np.frombuffer(payload, dtype='<f4', offset=offset).reshape(-1, meta['columns'], 4)
    assert len(tracks) == len(meta['routes']) * 2
    return meta, tracks[:, :, :3]


def check(base):
    campaign = load(ROOT / CAMPAIGN)
    provinces = campaign['provinces']
    water = old_seas(ROOT)
    new = {i for i, p in provinces.items() if p.get('region_pack') == 'bluewater'}
    assert campaign['world_rect'] == RECT and campaign['ocean_expansion_version'] == 1
    assert set(water) == {i for i, p in provinces.items() if p['water']}
    assert len(provinces) == 8213 and len(water) == 308
    assert new == {f'JPN-{i:06d}' for i in range(10000, 10154)}
    assert all(p.is_valid and not p.is_empty for p in water.values())
    graph = {}
    for i, cell in water.items():
        p = provinces[i]
        graph[i] = set(p['neighbors']).intersection(water)
        if i in new:
            assert cell.contains(g.Point(p['x'], p['y'])), i
            assert not p['habitable'] and p['impassable'] and not p['travel_neighbors']
            assert len(graph[i]) == len(p['neighbors']) > 0
            assert p['owner'] == p['controller'] == 'Neutral'
        for j in graph[i]:
            assert i in provinces[j]['neighbors'], (i, j)
            if j < i:
                assert cell.boundary.intersection(water[j].boundary).length > .001, (i, j)

    distance = {OUTER: 0}
    queue = deque(distance)
    while queue:
        i = queue.popleft()
        for j in graph[i] - distance.keys():
            distance[j] = distance[i] + 1
            queue.append(j)
    assert distance.keys() == water.keys(), set(water) - distance.keys()
    print('Connected waters', len(distance), 'maximum hops from Northwest Pacific', max(distance.values()))
    land = g.union_all([g.Polygon(r) for r in load(ROOT / PACK / 'unknown_lands.json')['rings']],
                       grid_size=.0001)
    assert land.is_valid and land.intersection(OLD).area < .001
    tiles = [water[i] for i in sorted(new)]
    ocean = g.union_all(tiles, grid_size=.0001)
    # The source mesh has four decimals of precision. The tolerance below is
    # aggregate rounding across the full 300 million square unit extension.
    gap = g.difference(EXPANSION, g.union(ocean, land, grid_size=.0001), grid_size=.0001).area
    overlap = abs(sum(c.area for c in tiles) - ocean.area) + ocean.intersection(land).area
    assert gap < .5 and overlap < .5, (gap, overlap)
    print('Extension', len(tiles), 'cells, residual gap/overlap in square units', gap, overlap)
    for pack in campaign['region_modules']:
        assert digest(ROOT / pack['geometry'].removeprefix('res://')) == pack['sha256']
    preview = load(ROOT / 'Assets/campaign_previews/japan_1400/index.json')
    assert preview['map_sha256'] == digest(ROOT / CAMPAIGN)
    assert not cache.check(ROOT)
    meta, samples = fleet(ROOT)
    assert len(meta['routes']) == 75
    if base:
        old = load(base / CAMPAIGN)['provinces']
        assert old.keys() == provinces.keys() - new
        for i, p in old.items():
            copy = provinces[i].copy()
            if p['water']:
                copy['neighbors'] = [n for n in copy['neighbors'] if n not in new]
            assert p == copy, i
        prior = old_seas(base)
        assert all(water[i].equals_exact(p, 0) for i, p in prior.items() if i != OUTER)
        previous = g.union(prior[OUTER], EXPANSION.difference(land), grid_size=.0001)
        actual = g.union(ocean, water[OUTER], grid_size=.0001)
        delta = g.symmetric_difference(g.MultiPolygon(polygons(previous)),
                                       g.MultiPolygon(polygons(actual)), grid_size=.0001)
        assert delta.area < .5, delta.area
        old_meta, old_samples = fleet(base)
        assert meta['routes'] == old_meta['routes'] and np.array_equal(old_samples, samples)
        print('Preserved', len(old), 'original records and', samples.size // 3, 'timed sailing samples')
    print('PASS bluewater chart')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    check(parser.parse_args().base)
