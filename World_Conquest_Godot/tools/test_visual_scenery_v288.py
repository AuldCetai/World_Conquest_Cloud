import struct
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np
import shapely as g
from rebuild_visual_scenery import site_bindings, sample_traffic, ROOT, MAX_ROUTES
from road_mesh_axes import rendered_axes


class VisualSceneryTests(unittest.TestCase):
    def test_five_component_settlement_lots_use_center_and_size(self):
        module = {'polygons': {'P': [[[0, 0], [20, 0], [20, 20], [0, 20]]]},
                  'towns': {'OLD': {'site': [4, 4, 6, 6, 8]},
                            'OTHER': {'site': [12, 12, 14, 14, 2]}}}
        result = site_bindings(module, {'P': {}})
        self.assertEqual(result['towns']['P']['site'], [4, 4, 6, 6, 8])

    def test_merge_sites_and_ports_without_changing_population(self):
        module = {'polygons': {'P1': [[[0, 0], [20, 0], [20, 20], [0, 20]]]},
                  'towns': {'OLD': {'site': [4, 4, 2]}, 'P1': {'site': [10, 10, 4]}},
                  'fort_sites': {'OLD': {'point': [5, 5], 'radius': 2}},
                  'harbors': [{'province': 'OLD', 'point': [22, 5], 'connector': [[19, 5], [22, 5]], 'scale': 1},
                              {'province': 'P1', 'point': [22, 7], 'connector': [[19, 7], [22, 7]], 'scale': 2}],
                  'road_paths': {'OLD': [[[1, 4, 0, 1, 0], [19, 4, 0, 1, 18]]]}}
        provinces = {'P1': {'water': False, 'sea_id': 'SEA', 'population': 1000}}
        before = json.dumps(provinces, sort_keys=True)
        result = site_bindings(module, provinces)
        self.assertEqual(list(result['towns']), ['P1'])
        self.assertEqual(result['towns']['P1']['site'][2], 4)
        self.assertEqual(result['fort_sites']['P1']['point'], [5, 5])
        self.assertEqual(len(result['harbors']), 1)
        self.assertEqual(result['harbors'][0]['scale'], 2)
        self.assertEqual(len(result['road_paths']['P1'][0][0]), 5)
        self.assertEqual(json.dumps(provinces, sort_keys=True), before)

    def test_roads_follow_boundaries_and_keep_normals(self):
        module = {'polygons': {'A': [[[0, 0], [10, 0], [10, 10], [0, 10]]],
                               'B': [[[10, 0], [20, 0], [20, 10], [10, 10]]]},
                  'road_paths': {'OLD': [[[1, 5, 0, 1, 0], [19, 5, 0, 1, 18]]]}}
        result = site_bindings(module, {'A': {}, 'B': {}})['road_paths']
        self.assertEqual(set(result), {'A', 'B'})
        self.assertEqual(result['A'][0][-1], result['B'][0][0])
        self.assertEqual(result['A'][0][-1][:2], [10, 5])

    def test_traffic_crossed_cells_and_deterministic_budget(self):
        cells = {'A': g.box(0, 0, 30, 20), 'B': g.box(30, 0, 80, 20)}
        segments = np.array([[[1, 10], [79, 10]], [[1, 30], [79, 30]]])
        a, refs, count = sample_traffic(segments, cells, limit=1)
        b, again, _ = sample_traffic(segments, cells, limit=1)
        self.assertEqual(a.shape, (1, 96, 2))
        self.assertEqual(refs, [['A', 'B']])
        self.assertTrue(np.array_equal(a, b))
        self.assertEqual(refs, again)
        self.assertEqual(count, 1)  # The off-land candidate is rejected.
        self.assertTrue(np.all(a[:, :, 1] == 10))

    def test_published_cart_hashes_members_and_bounds(self):
        sidecar = json.loads((ROOT/'data/regions/visual_scenery.json').read_bytes())
        pack = sidecar['packs']['ming']
        traffic = pack['land_traffic']
        for field, path in [('geometry_sha256', 'data/regions/ming/geometry.json')]:
            self.assertEqual(pack[field], hashlib.sha256((ROOT/path).read_bytes()).hexdigest())
        self.assertEqual(traffic['roads_sha256'], hashlib.sha256((ROOT/'data/regions/ming/roads.bin').read_bytes()).hexdigest())
        raw = (ROOT/traffic['path'].removeprefix('res://')).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), traffic['sha256'])
        rows = np.frombuffer(raw, '<f4').reshape(-1, 96, 2)
        self.assertEqual(len(rows), len(traffic['provinces']))
        self.assertGreater(len(rows), 0)
        self.assertLessEqual(len(rows), MAX_ROUTES)
        base = (ROOT/'data/scenarios/japan_1400/wagon_routes.bin').read_bytes()
        columns, base_rows = struct.unpack_from('<II', base)
        korea = json.loads((ROOT/'data/regions/korea/geometry.json').read_bytes())
        self.assertEqual(columns, 96)
        self.assertLessEqual(base_rows + len(korea['land_traffic']['provinces']) + len(rows), 4096)
        provinces = json.loads((ROOT/'data/scenarios/japan_1400/campaign_frontier.json').read_bytes())['provinces']
        for refs in traffic['provinces']:
            self.assertTrue(refs)
            self.assertTrue(all(pid in provinces and not provinces[pid]['water'] for pid in refs))

    def test_overland_chart_matches_current_geometry(self):
        world = json.loads((ROOT/'data/scenarios/japan_1400/campaign_frontier.json').read_bytes())
        expected = next(p['sha256'] for p in world['region_modules'] if p['id'] == 'frontier')
        raw = (ROOT/'data/regions/frontier/overland.bin').read_bytes()
        magic, step, count, pad, fingerprint = struct.unpack_from('<8sIII32s', raw)
        self.assertEqual(magic, b'WCLAND01')
        self.assertEqual(fingerprint.hex(), expected)
        self.assertGreater(count, 0)
        self.assertGreater(len(raw), 52+20*count)

    def test_actual_cart_samples_follow_rendered_roads(self):
        traffic = json.loads((ROOT/'data/regions/visual_scenery.json').read_bytes())['packs']['ming']['land_traffic']
        rows = np.frombuffer((ROOT/traffic['path'].removeprefix('res://')).read_bytes(), '<f4').reshape(-1, 96, 2)
        axes = rendered_axes(ROOT/'data/regions/ming/roads.bin')
        tree = g.STRtree(g.linestrings(axes))
        points = g.points(rows[:, ::8, :].reshape(-1, 2))
        distances = g.distance(points, tree.geometries[tree.nearest(points)])
        self.assertLess(float(distances.max()), .002)


if __name__ == '__main__':
    unittest.main()
