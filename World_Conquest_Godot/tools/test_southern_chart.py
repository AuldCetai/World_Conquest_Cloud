"""Audit the published Southern chart and two-way access to the whole campaign.

Run python tools/test_southern_chart.py. Requires Shapely 2.x and NumPy.
Reads final game data only; no generator, cached intermediate or save required.
"""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import unittest
import zlib

import numpy as np
import shapely as g


ROOT = Path(__file__).resolve().parents[1]
EPS = .002  # accommodates Godot's float32 rounding out to the eastern frame
P, L = g.Point, g.LineString


def read(path):
    return json.loads(path.read_bytes())


def reachable(start, links):
    seen = {start}
    pending = [start]
    while pending:
        for destination in links[pending.pop()]:
            if destination not in seen:
                pending.append(destination)
                seen.add(destination)
    return seen


def near(line, index):
    return index.geometries[index.query(line, predicate='dwithin', distance=EPS)]


def covered(line, index):
    return g.union_all(near(line, index)).buffer(EPS).covers(line)


def quay_bounds(site):
    """Footprints of the largest allowed pier and onshore yard."""
    origin = np.array(site['point'])
    axis = np.array([math.cos(site['angle']), math.sin(site['angle'])])
    normal = np.array([-axis[1], axis[0]])
    size = site['scale']
    width = math.dist(site['shoreline'][0],site['shoreline'][-1])*.41 if site['narrow'] else size*2.30

    def box(w, a, b):
        return g.Polygon([origin+x*axis+y*size*normal for x,y in [(-w,a),(w,a),(w,b),(-w,b)]])
    return box(size*3.35,.265,4.90), box(width,-.265,-1.62)


class SouthernChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = ROOT/'data/regions'
        world = read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json')
        cls.p = world['provinces']
        path = base/'southern/geometry.json'
        pack = next(pack for pack in world['region_modules'] if pack['id']=='southern')
        if hashlib.sha256(path.read_bytes()).hexdigest() != pack['sha256']:
            raise ValueError('Stale campaign reference to Southern geometry')
        mod = read(path)
        cls.ids = set(mod['polygons'])
        cls.routes = mod['march_routes']
        cls.ferries = {tuple(pair) for pair in mod['ferries']}
        cls.sites = {h['province']:h for h in mod['harbors']}
        if len(cls.sites)!=len(mod['harbors']) or len(cls.ferries)!=len(mod['ferries']):
            raise ValueError('Duplicate harbor or ferry record')
        cls.strips = {**mod['road_paths'], **mod['road_joins']}
        cls.pt = {k:(p['x'],p['y']) for k,p in cls.p.items() if not p['water']}
        cls.cells = {}
        # Check actual drawn halves against the province containing their seat.
        for region in ('southern','frontier','ming'):
            rows = mod['polygons'] if region=='southern' else read(base/region/'geometry.json')['polygons']
            for key, rings in rows.items():
                if key not in cls.ids and key not in cls.strips and not any(key in pair for pair in cls.ferries):
                    continue
                shapes = [g.Polygon(ring) for ring in rings]
                cls.cells[key] = g.union_all([poly if poly.is_valid else poly.buffer(0) for poly in shapes])
        cls.land = g.coverage_union_all([cls.cells[k] for k in sorted(cls.ids)])
        if not cls.land.is_valid:
            cls.land = g.union_all([cls.cells[k] for k in sorted(cls.ids)])
        g.prepare(cls.land)
        cls.aligned = {k:q.buffer(EPS,quad_segs=2) for k,q in cls.cells.items()}
        for shape in cls.aligned.values():
            g.prepare(shape)
        water = json.loads(zlib.decompress((base/'seaways/water_geometry.json.z').read_bytes()))
        cls.seas = {k:g.from_wkb(wkb) for k,wkb in water.items()}
        cls.sea = max(g.get_parts(g.union_all(list(cls.seas.values()))), key=lambda s:s.area)
        g.prepare(cls.sea)
        hydro = (base/'bluewater/island_hydro.bin').read_bytes()
        magic,_,_,_,size,_ = struct.unpack_from('<4s5I',hydro)
        if magic != b'HYD1':
            raise ValueError('Unsupported island water survey')
        cls.channels = g.from_wkb(zlib.decompress(hydro[-size:]))
        g.prepare(cls.channels)
        cls.decks = g.STRtree([L(xy) for span in mod['bridges'] for xy in span['deck_paths']])
        cls.roads = g.STRtree([L([row[:2] for row in strip]) for paths in cls.strips.values() for strip in paths])
        cls.stats = {}

    @classmethod
    def tearDownClass(cls):
        print('Southern chart | '+' | '.join(f'{name} {count}' for name,count in cls.stats.items()))

    def test_01_full_campaign_in_both_directions(self):
        playable = {k for k,p in self.p.items() if p.get('habitable') and not p['water'] and not p.get('impassable')}
        self.assertEqual(self.ids, {k for k,v in self.p.items() if v.get('region_pack')=='southern' and not v['water']})
        self.assertTrue(self.ids <= playable)
        outgoing, incoming = defaultdict(list), defaultdict(list)
        for k in playable:
            p = self.p[k]
            for other in p.get('travel_neighbors',p['neighbors']):
                self.assertIn(other, self.p, k)
                if other in playable:
                    outgoing[k].append(other)
                    incoming[other].append(k)
        for field in [outgoing, incoming]:
            missing = playable-reachable(min(self.ids),field)
            self.assertFalse(missing, f'Unreachable provinces: {sorted(missing)[:10]}')
        self.stats['world round trips'] = len(playable)
        self.stats['new provinces'] = len(self.ids)
        expected = set()
        for k in self.ids:
            self.assertEqual(len(outgoing[k]), len(set(outgoing[k])), k)
            for other in outgoing[k]:
                expected.add('|'.join(sorted((k,other))))
        self.assertSetEqual(set(self.routes), expected)
        for key, points in self.routes.items():
            a,b = key.split('|')
            self.assertLess(a,b,key)
            self.assertLessEqual(math.dist(points[0],self.pt[a]),EPS,key)
            self.assertLessEqual(math.dist(points[-1],self.pt[b]),EPS,key)
            for src,dst in [(a,b),(b,a)]:
                self.assertIn(dst,outgoing[src],key)
                self.assertIn(dst,self.p[src]['neighbors'],key)
                ferry_data = self.p[src].get('ferry_neighbors',{})
                self.assertEqual(dst in ferry_data,(a,b) in self.ferries,key)
                if dst in ferry_data:
                    self.assertAlmostEqual(ferry_data[dst],L(points).length,delta=EPS,msg=key)

    def test_02_rendered_roads_and_seams(self):
        # A province cut must share a station, including both edge vectors and
        # longitudinal UV. Equal center points alone can leave a wedge-shaped gap.
        by_start, by_end = defaultdict(list), defaultdict(list)
        for pid, strips in self.strips.items():
            for rows in strips:
                q = np.array(rows)
                self.assertTrue(np.isfinite(q).all() and len(q)>1 and q.shape[1]==5,pid)
                self.assertTrue(np.all(np.diff(q[:,4])>0), pid)
                self.assertTrue(np.all(np.linalg.norm(np.diff(q[:,:2].astype('f4'),axis=0),axis=1)>0),pid)
                self.assertTrue(self.aligned[pid].covers(L(q[:,:2])),pid)
                by_start[pid].append(rows)
                by_end[pid].append(rows)
        count = joins = 0
        for key, path in self.routes.items():
            a,b = key.split('|')
            line = L(path)
            self.assertTrue(line.is_simple,key)
            delta = np.diff(np.asarray(path),axis=0)
            lengths = np.linalg.norm(delta,axis=1)
            self.assertGreater(float(lengths.min()),0,key)
            dirs = delta / lengths[:,None]
            self.assertTrue(np.all((dirs[1:]*dirs[:-1]).sum(1)>math.cos(3*math.pi/4)),key)
            if (a,b) in self.ferries:
                continue
            count += 1
            joins += int(a not in self.ids or b not in self.ids)
            self.assertTrue(covered(line,self.roads),key)
            aligned = False
            for src,dst,points in [(a,b,path),(b,a,path[::-1])]:
                for left in by_start[src]:
                    if [v[:2] for v in left]!=points[:len(left)]:
                        continue
                    for right in by_end[dst]:
                        if left[-1]==right[0] and [v[:2] for v in right]==points[len(left)-1:]:
                            aligned = True
                            break
            self.assertTrue(aligned, f'Missing or inconsistent draw seam at {key}')
        self.assertGreater(joins,0)
        self.stats.update(roads=count, gateways=joins, strips=len(self.roads.geometries))

    def test_03_ferries_do_not_cross_intermediate_land(self):
        self.assertTrue(self.ferries)
        for a,b in self.ferries:
            key = a+'|'+b
            path = self.routes[key]
            line = L(path)
            for k,approach in [(a,path),(b,path[::-1])]:
                if k not in self.ids:
                    continue
                harbor = self.sites[k]
                self.assertTrue(harbor.get('public_road'),k)
                ramp = L([*harbor['connector'],harbor['point']])
                self.assertTrue(covered(ramp,self.roads),key)
                self.assertIn(harbor['point'],approach,key)
                self.assertTrue(line.buffer(EPS).covers(ramp),key)
            # Clip only the two actual docking cells. The navigation survey and
            # detailed shoreline use different resolutions near the quay.
            water = line.difference(self.cells[a].buffer(.05)).difference(self.cells[b].buffer(.05))
            self.assertFalse(water.is_empty,key)
            self.assertFalse(self.land.intersects(water),key)
            for part in g.get_parts(water):
                if part.geom_type!='LineString':
                    continue
                # Allow up to 0.28 units at the waterline; the open leg itself
                # must stay entirely at sea, even across a very small islet.
                if part.length>.56:
                    from shapely.ops import substring
                    self.assertTrue(self.sea.covers(substring(part,.28,part.length-.28)),key)
        self.stats['ferries'] = len(self.ferries)

    def test_04_harbors(self):
        self.assertTrue(self.sites)
        for k,h in self.sites.items():
            p = self.p[k]
            self.assertIn(p['sea_id'],self.seas,k)
            self.assertIn(p['sea_id'],p['neighbors'],k)
            self.assertIn(k,self.p[p['sea_id']]['neighbors'],k)
            berth,yard = quay_bounds(h)
            self.assertTrue(self.land.disjoint(berth),k)
            self.assertTrue(self.aligned[k].covers(yard),k)
            self.assertTrue(self.seas[p['sea_id']].distance(P(h['point']))<1.2,k)
            self.assertLess(self.cells[k].boundary.distance(P(h['point'])),EPS,k)
            lane = L(h['connector'])
            self.assertTrue(self.aligned[k].covers(lane),k)
            self.assertLessEqual(math.dist(h['connector'][0],self.pt[k]),EPS,k)
            self.assertLessEqual(math.dist(h['connector'][-1],h['point']),h['scale']*.61,k)
            if not h.get('public_road') and self.channels.intersects(lane):
                decks = g.union_all([L(path) for path in h['spans']])
                self.assertLessEqual(lane.intersection(self.channels).difference(decks.buffer(EPS)).length,.05,k)
        self.stats['berths'] = len(self.sites)

    def test_05_bridges(self):
        self.assertTrue(len(self.decks.geometries))
        for deck in self.decks.geometries:
            self.assertTrue(deck.is_simple and self.channels.intersects(deck),deck.bounds)
            self.assertTrue(covered(deck,self.roads),deck.bounds)
        for road in self.roads.geometries:
            if self.channels.intersects(road):
                covered_part = g.union_all(near(road,self.decks)).buffer(EPS)
                missing = road.intersection(self.channels).difference(covered_part)
                self.assertLessEqual(missing.length,.05,road.bounds)
        self.stats['decks'] = len(self.decks.geometries)


if __name__ == '__main__':
    if '--root' in sys.argv:
        pos = sys.argv.index('--root')
        ROOT = Path(sys.argv[pos+1]).resolve()
        del sys.argv[pos:pos+2]
    unittest.main()

