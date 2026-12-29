"""Audit live Japanese transport including crossings and the current island sidecar."""
import argparse
import json
from pathlib import Path
import numpy as np
import shapely as geo
from prepare_island_links import BASE, EPS, NEW_FERRIES, GATEWAYS, bake, key, load, neighbours
from scenery_cache_manifest import check


def audit(root):
    world = load(root/BASE/'campaign_frontier.json')
    ps = world['provinces']
    land = {i for i,p in ps.items() if p.get('habitable', True) and not p.get('water')
            and not p.get('impassable') and not p.get('uninhabited') and p.get('terrain') not in ('Ocean','Sea Zone')}
    roads = {i: set(neighbours(ps[i])) & land for i in land}
    asym = [(i,j) for i in land for j in roads[i] if i not in roads[j]]
    assert not asym, asym[:5]
    start = min(land)
    seen, work = {start}, [start]
    while work:
        for i in roads[work.pop()]-seen:
            seen.add(i)
            work.append(i)
    assert land == seen, sorted(land-seen)[:12]
    visual = load(root/'data/regions/visual_scenery.json')['packs']
    packs = {n: dict(load(root/f'data/regions/{n}/geometry.json'), **visual[n]) for n in ('ryukyu','frontier')}
    actual = visual['frontier']['island_marches']
    correction, lengths = bake(root, world, packs)
    assert actual.keys() == correction['island_marches'].keys()
    assert visual['frontier']['ferry_approaches'] == correction['ferry_approaches']
    for leg, path in actual.items():
        a,b = leg.split('|')
        assert b in roads[a] and a in roads[b], leg
        assert np.allclose(path, correction['island_marches'][leg], rtol=0., atol=EPS), leg
        assert geo.LineString(np.float32(path)).is_simple, leg
    for i, j in NEW_FERRIES + GATEWAYS:
        a, b = key(i), key(j)
        assert a in ps[b]['neighbors'] and b in ps[a]['neighbors']
        assert ps[a]['ferry_neighbors'][b] == ps[b]['ferry_neighbors'][a] > 0
        if (i,j) in NEW_FERRIES:
            assert abs(ps[a]['ferry_neighbors'][b] - lengths[a+'|'+b]) < .001
    assert not check(root)
    assert len(land) >= 7903
    return dict(passable=len(land), connected=len(seen), asymmetric=len(asym),
                ferries=len(NEW_FERRIES), supplemental_marches=len(actual))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    print(json.dumps(audit(parser.parse_args().root)))

