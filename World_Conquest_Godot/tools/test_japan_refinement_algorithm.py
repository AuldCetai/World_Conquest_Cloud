"""Small algorithm guards; full data invariants live in test_japan_geometry.py."""
import importlib.util
from pathlib import Path
import unittest
from shapely.geometry import LineString

SPEC = importlib.util.spec_from_file_location('refinement', Path(__file__).with_name('refine_japan_shared_boundaries.py'))
REFINE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REFINE)


class SharedChainRefinement(unittest.TestCase):
    def test_arc_length_sampling_is_independent_of_source_point_density(self):
        sparse = [(0., 0.), (20., 0.), (20., 20.)]
        dense = [(float(x), 0.) for x in range(21)] + [(20., float(y)) for y in range(1, 21)]
        a, _ = REFINE.arc_smoothed_chain(sparse, 10., .1, 3.)
        b, _ = REFINE.arc_smoothed_chain(dense, 10., .1, 3.)
        self.assertEqual(a, b)

    def test_visible_corner_curve_keeps_endpoints_and_displacement_bound(self):
        source = [(0., 0.), (20., 0.), (20., 20.)]
        changed, deviation = REFINE.arc_smoothed_chain(source, 10., .1, 3.)
        self.assertEqual((changed[0], changed[-1]), (source[0], source[-1]))
        self.assertGreater(deviation, 1.)
        self.assertLessEqual(deviation, 3.)
        self.assertTrue(LineString(changed).is_simple)
        self.assertGreater(len(changed), len(source))

    def test_straight_chain_does_not_accumulate_resampling_points(self):
        result, deviation = REFINE.arc_smoothed_chain([(0., 0.), (2., 0.), (10., 0.)], 10., .1, 3.)
        self.assertEqual(result, [(0., 0.), (10., 0.)])
        self.assertEqual(deviation, 0.)

    def test_only_shared_interior_vertices_can_move(self):
        polygons = {'A': [[[0, 0], [10, 0], [11, 5], [10, 10], [0, 10]]],
                    'B': [[[10, 0], [20, 0], [20, 10], [10, 10], [11, 5]]]}
        _, shared, fixed, adjacency, pairs = REFINE.topology(polygons, {'A', 'B'})
        self.assertEqual(len(shared), 2)
        self.assertIn((10, 0), fixed)
        self.assertIn((10, 10), fixed)
        self.assertNotIn((11, 5), fixed)
        paths = REFINE.chains(shared, fixed, adjacency, pairs)
        self.assertEqual(len(paths), 1)
        self.assertEqual(set(paths[0]['owners']), {'A', 'B'})


if __name__ == '__main__':
    unittest.main()
