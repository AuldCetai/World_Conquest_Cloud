"""Focused Regions/Areas/biome invariants for the expanded playable map."""
import colorsys
from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest
from rebuild_administrative_areas import ROOT, CHART, POLICY, connected, graph_for, read


def protected_signature(world, tundra):
    world = json.loads(json.dumps(world))
    for field in ('areas', 'initial_visibility', 'initial_known_water', 'administrative_setup_revision'):
        world.pop(field, None)
    for key, p in world['provinces'].items():
        if p.get('water'):
            continue
        for field in ('area', 'area_id', 'area_name', 'area_color', 'region', 'region_color', 'administrative_source_area'):
            p.pop(field, None)
        if key in tundra:
            p.pop('vegetation', None)
            p.pop('climate', None)
    return hashlib.sha256(json.dumps(world, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


class AdministrativeAreas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = read(CHART)
        cls.ps = cls.world['provinces']
        cls.report = read(ROOT / 'reports/v286_administrative_changes.json')
        cls.evidence = read(ROOT / 'reports/v286_data_guards.json')

    def test_exact_land_coverage_and_no_region_crossings(self):
        covered = Counter()
        for key, area in self.world['areas'].items():
            self.assertIn(len(area['provinces']), (3, 4, 5), key)
            for pid in area['provinces']:
                p = self.ps[pid]
                self.assertFalse(p.get('water'), pid)
                self.assertEqual(p['area'], key)
                self.assertEqual(p['region'], area['region'])
                self.assertEqual(p['area_name'], area['name'])
                self.assertEqual(p['area_color'], area['color'])
                covered[pid] += 1
        self.assertEqual(covered, Counter(k for k, p in self.ps.items() if not p.get('water')))

    def test_adjacency_and_explicit_offshore_exceptions(self):
        for region in {p['region'] for p in self.ps.values() if not p.get('water')}:
            ids = {k for k, p in self.ps.items() if not p.get('water') and p['region'] == region}
            graph, bridges = graph_for(ids, self.ps)
            self.assertEqual(bridges, self.report['administrative_island_bridges'].get(region, []))
            # Exceptions must concern disconnected offshore groups, never
            # replace an available cross-region mainland adjacency.
            for a, b in bridges:
                self.assertEqual(self.ps[a]['region'], self.ps[b]['region'])
            for area in self.world['areas'].values():
                if area['region'] == region:
                    self.assertTrue(connected(set(area['provinces']), graph), area['name'])

    def test_siberian_geographic_sizes_and_starting_charts(self):
        self.assertNotIn('Siberia & Steppe', {p['region'] for p in self.ps.values()})
        self.assertEqual(sum(self.report['regions'][r]['provinces'] for r in self.report['new_region_footprints']), 1157)
        for region, footprint in self.report['new_region_footprints'].items():
            self.assertLessEqual(footprint, 1210000, region)  # largest Chinese region
            self.assertEqual(self.world['initial_visibility'][region], [region])
            water = {n for p in self.ps.values() if p.get('region') == region
                     for n in p.get('neighbors', []) if self.ps[n].get('water')}
            self.assertEqual(set(self.world['initial_known_water'][region]), water)

    def test_muted_catalog_colors(self):
        for area in self.world['areas'].values():
            rgb = tuple(int(area['color'][i:i+2], 16)/255 for i in (1, 3, 5))
            _, light, saturation = colorsys.rgb_to_hls(*rgb)
            self.assertLessEqual(saturation, .21)
            self.assertTrue(.58 <= light <= .67)

    def test_tundra_and_protected_world_data(self):
        tundra = set(self.report['tundra'])
        self.assertEqual(len(tundra), 143)
        for key in tundra:
            self.assertEqual(self.ps[key]['vegetation'], 'Tundra')
            self.assertEqual(self.ps[key]['climate'], 'Polar')
            self.assertGreaterEqual(self.ps[key]['latitude'], 66)
        self.assertEqual(protected_signature(self.world, tundra), self.evidence['protected_world_sha256'])
        for path, digest in self.evidence['geometry_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)


if __name__ == '__main__':
    unittest.main()
