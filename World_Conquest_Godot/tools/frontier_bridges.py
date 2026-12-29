"""Frontier campaign bridge bake for JapanBridgeLayer.

Run python tools/frontier_bridges.py [--check] after the road survey.
The output is a sidecar, so the road geometry and save IDs never change.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

import shapely as geo
from shapely.ops import substring

import prepare_japan_bridges as spans


ROOT = Path(__file__).resolve().parents[1]
DISTRICTS = ROOT / 'data/regions/frontier'
OUTPUT = DISTRICTS / 'bridges.json'
# Leave sufficient room for two improved decks, their parapets and stone heads.
WIDTH, SHOULDER, UPGRADE = .53, .18, .14
CLEARANCE = (WIDTH + UPGRADE) * .5 + SHOULDER


def crossing_groups(roads, rivers):
    # The base baker defers its GIS imports to support its --vendor option.
    spans.shapely = geo
    spans.Point = geo.Point
    spans.LineString = geo.LineString
    spans.substring = substring
    gap = spans.MIN_DRY_GAP
    try:
        # Keep upgraded ramps apart on double crossings of meandering streams.
        spans.MIN_DRY_GAP = 2 * (CLEARANCE + spans.ABUTMENT) + .02
        return spans.spans(roads, rivers)
    finally:
        spans.MIN_DRY_GAP = gap


def shared_deck_groups(groups):
    """Treat adjoining bridge approaches as one continuous multi-arm crossing.

    This retains each real road/river hit and every deck on its surveyed road.
    The independent audit still forbids overlap between the resulting sites.
    """
    if not groups:return groups
    decks=[geo.union_all([member['deck'] for member in group]) for group in groups]
    parent=list(range(len(groups)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    tree=geo.STRtree(decks)
    for i,j in tree.query(decks,predicate='dwithin',distance=CLEARANCE*2+.0001).T:
        a,b=find(int(i)),find(int(j))
        if a!=b:parent[max(a,b)]=min(a,b)
    combined={}
    for i,group in enumerate(groups):combined.setdefault(find(i),[]).extend(group)
    return [combined[i] for i in sorted(combined)]


def channels(water):
    result = []
    for index, river in enumerate(water['rivers']):
        # Match FrontierRelief._ribbon's vertex filter. The solid channel ends
        # inside a soft, fading bank at 0.87 of the width on each side.
        points = []
        for point in river['points']:
            if not points or math.dist(points[-1], point)**2 > .001:
                points.append(point)
        if len(points) < 2:
            continue
        # Include the 0.10 bank allowance and 0.30 dry abutment applied by
        # spans(). All starts have full width, including confluences.
        result.append(dict(id=f'frontier_river:{index:04}', points=points,
                           width_map_units=1.52*river['width'], start_lake=True))
    return result


def rounded(point):
    return round(point.x, 6), round(point.y, 6)


def bake(module, water, provinces):
    roads = [dict(id=f'{pid}:{j}', province=pid, points=[p[:2] for p in path])
             for pid, paths in sorted(module['road_paths'].items())
             for j, path in enumerate(paths)]
    rivers = channels(water)
    districts = sorted(module['polygons'])
    shapes = [geo.union_all([geo.Polygon(r).buffer(0) for r in module['polygons'][pid]])
              for pid in districts]
    tree = geo.STRtree(shapes)
    bridges = []
    for group in shared_deck_groups(crossing_groups(roads, rivers)):
        hits = sorted({rounded(p) for member in group for p in member['hits']})
        point = geo.Point(hits[len(hits)//2])
        local = tree.query(point, predicate='intersects')
        if len(local):
            pid = min(districts[i] for i in local)
        else:
            # One cross-border approach reaches the Yalu river line 0.029
            # units past the frontier. Its road owner operates the bridge.
            pid = group[0]['road']['province']
            if point.distance(shapes[districts.index(pid)]) > .1:
                raise ValueError(f'No district for crossing at {point}')
        # A province boundary divides a route into two strips. Merge them
        # before assigning abutments. Only real junctions need multiple arms.
        # Node junctions and dissolve shared approach lengths before tracing arms.
        # A plain MultiLineString can otherwise merge a loop into a non-simple deck.
        merged = geo.line_merge(geo.union_all([r['deck'] for r in group]))
        lines = spans.line_parts(merged)
        longest = max(lines, key=lambda line: line.length)
        x,y = longest.coords[0]
        u,v = longest.coords[-1]
        paths = [[(round(a,6),round(b,6)) for a,b in line.coords] for line in lines]
        development = provinces[pid]['development']
        bridges.append(dict(province=pid, point=rounded(point),
            angle=round(math.atan2(v-y,u-x),8), deck_paths=paths,
            width_map_units=WIDTH, footprint_padding=SHOULDER,
            bank_span=round(max(row['bank_span'] for row in group),6),
            deck_length=round(longest.length,6),
            road_ids=sorted({r['road']['id'] for r in group}),
            river_ids=sorted({k for r in group for k in r['river_ids']}),
            crossings=hits, lane_kind='intercity',
            authored_development=sum(development[k] for k in ('Agriculture','Commerce','Infrastructure'))))
    bridges.sort(key=lambda row:(row['province'],row['point']))
    for i, row in enumerate(bridges):
        row['id'] = f'frontier_bridge:{i:04}'
    audit(roads, rivers, bridges, water, module, provinces)
    return dict(schema=1, map_id='japan_1400', bridges=bridges,
                source_sha256={f:spans.digest(DISTRICTS/f) for f in ('water.json','geometry.json')})


def audit(roads, rivers, bridges, water, module, provinces):
    roads_by_id = {r['id']:geo.LineString(r['points']) for r in roads}
    river_lines = [geo.LineString(r['points']) for r in rivers]
    # Independently enumerate every centreline crossing before grouping.
    road_lines = list(roads_by_id.values())
    intersections = geo.STRtree(river_lines).query(road_lines, predicate='intersects')
    expected = {rounded(point) for i,j in intersections.T
                for point in spans.hit_points(road_lines[i].intersection(river_lines[j]))}
    hits = [p for row in bridges for p in row['crossings']]
    if len(hits)!=len(expected) or set(hits)!=expected:
        raise ValueError('Missing or duplicated centreline crossing')
    lakes = geo.union_all([geo.make_valid(geo.Polygon(q['rings'][0], q['rings'][1:]))
                          for q in water['lakes']])
    geo.prepare(lakes)
    decks = []
    for row in bridges:
        paths = [geo.LineString(path) for path in row['deck_paths']]
        deck = geo.union_all(paths)
        if not all(p.is_simple and p.length>1e-4 for p in paths):
            raise ValueError(f'Invalid deck at {row["id"]}')
        if geo.dwithin(lakes, deck, CLEARANCE):
            raise ValueError(f'Lake under bridge {row["id"]}')
        if any(geo.Point(xy).distance(deck)>.00001 for xy in row['crossings']):
            raise ValueError(f'Uncovered crossing at {row["id"]}')
        track = geo.union_all([roads_by_id[k] for k in row['road_ids']])
        if not track.buffer(.00002,quad_segs=3).covers(deck):
            raise ValueError(f'Off-road deck at {row["id"]}')
        decks.append(deck)
    tree = geo.STRtree(decks)
    for i,j in tree.query(decks,predicate='dwithin',distance=CLEARANCE*2).T:
        if i<j:
            raise ValueError(f'Overlapping bridge footprints {i}, {j}')
    reserved = [geo.Point(a['point']).buffer(a['radius']) for a in module['fort_sites'].values()]
    reserved += [geo.Point(a['point']).buffer(3.) for a in module['harbors']]
    korea = spans.read(DISTRICTS.parent/'korea/geometry.json')
    reserved += [geo.LineString(path).buffer(CLEARANCE)
                 for row in korea['bridges'] for path in row['deck_paths']]
    if tree.query(reserved,predicate='dwithin',distance=CLEARANCE).size:
        raise ValueError('Deck conflicts with another crossing, quay or fort')
    print(f'{len(roads)} road strips, {len(hits)} crossings, {len(bridges)} bridge plans',
          dict(Counter(provinces[b["province"]]["frontier_chart"] for b in bridges)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    provinces = spans.read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json')['provinces']
    data = bake(spans.read(DISTRICTS/'geometry.json'),spans.read(DISTRICTS/'water.json'),provinces)
    raw = (json.dumps(data,separators=(',',':'),allow_nan=False)+'\n').encode()
    if args.check:
        if OUTPUT.read_bytes()!=raw:
            raise ValueError('Rebuild frontier/bridges.json')
    else:
        OUTPUT.write_bytes(raw)


if __name__ == '__main__':
    main()

