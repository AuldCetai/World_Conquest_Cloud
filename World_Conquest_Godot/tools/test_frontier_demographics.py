"""Focused data guards for the v261 frontier affiliation update."""
import copy
import hashlib
import json
import unittest
from collections import Counter
from frontier_demographics import ROOT, RULES, CAMPAIGN, apply, dominant, distance, read


def protected_signature(world):
    world = copy.deepcopy(world)
    for p in world['provinces'].values():
        if p.get('region_pack') == 'frontier':
            p['demographics'].pop('cultures', None)
            p['demographics'].pop('religions', None)
    for c in world['countries'].values():
        if c.get('region_pack') == 'frontier':
            c.pop('primary_religion', None)
    return hashlib.sha256(json.dumps(world, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


class FrontierDemographicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = read(CAMPAIGN)
        cls.rules = read(RULES)
        cls.local = {k: p for k, p in cls.world['provinces'].items()
                     if p.get('region_pack') == 'frontier'}

    def test_existing_world_except_requested_affiliations_preserved(self):
        # Golden signature of the actual v260 chart immediately before this pass.
        expected = read(ROOT/'BASELINE_V261.json')['protected_world_sha256']
        self.assertEqual(protected_signature(self.world), expected)
        self.assertEqual(Counter(p['frontier_chart'] for p in self.local.values()),
                         {'north': 1157, 'philippines': 394, 'vietnam': 350, 'taiwan': 104})

    def test_distributions_and_palette(self):
        colors = read(ROOT/'data/content/religion_colors.json')['colors']
        for key, p in self.local.items():
            for kind in ['cultures', 'religions']:
                shares = p['demographics'][kind]
                self.assertAlmostEqual(sum(shares.values()), 100, places=6, msg=key)
                self.assertTrue(all(0 < v <= 100 for v in shares.values()), key)
            self.assertTrue(set(p['demographics']['religions']) <= colors.keys(), key)
        used = {k for p in self.local.values() for k in p['demographics']['religions']}
        self.assertEqual(len({colors[k] for k in used}), len(used))

    def test_minority_cultures_have_nearby_land_anchors(self):
        for key, p in self.local.items():
            primary = dominant(p['demographics']['cultures'])
            self.assertGreaterEqual(p['demographics']['cultures'][primary], 82)
            for culture in p['demographics']['cultures']:
                if culture == primary:
                    continue
                candidates = [self.local[n] for n in p['neighbors'] if n in self.local
                              and self.local[n]['frontier_chart'] == p['frontier_chart']
                              and n not in p.get('ferry_neighbors', {})
                              and key not in self.local[n].get('ferry_neighbors', {})
                              and distance(p, self.local[n]) <= self.rules['border_radius_km']
                              and dominant(self.local[n]['demographics']['cultures']) == culture]
                self.assertTrue(candidates, (key, culture))

    def test_chronological_and_local_religious_corrections(self):
        self.assertEqual(self.local['JPN-007428']['demographics']['religions']['Sunni Islam'], 65)
        self.assertLess(self.local['JPN-007425']['demographics']['religions'].get('Sunni Islam', 0), 50)
        for p in self.local.values():
            culture = dominant(p['demographics']['cultures'])
            faiths = p['demographics']['religions']
            self.assertFalse(any('Christian' in k for k in faiths))
            if culture in ['Seediq', 'Truku']:
                self.assertGreater(faiths.get('Utux traditions', 0), 50)
            if culture in ['Mongol', 'Oirat']:
                self.assertGreater(faiths.get('Tengrism', 0), 50)

    def test_repeat_apply_is_identical(self):
        world = copy.deepcopy(self.world)
        self.assertEqual(apply(world, self.rules), {})
        self.assertEqual(world, self.world)

    def test_authored_profiles_reference_real_cultures_and_provinces(self):
        cultures = {name for p in self.local.values() for name in p['demographics']['cultures']}
        self.assertTrue(set(self.rules['culture_religions']) <= cultures)
        self.assertTrue(set(self.rules['province_religion_overrides']) <= self.local.keys())
        for p in self.local.values():
            if dominant(p['demographics']['cultures']) == 'T\u00e0y':
                self.assertGreater(p['demographics']['religions']['Spirit worship'], 50)


if __name__ == '__main__':
    unittest.main()
