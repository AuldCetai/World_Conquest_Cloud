"""Dormant user-supplied population metadata; no campaign economy changes."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from core.map_data import read_location_properties, read_map_records

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / 'maps/world_1400/wc_world_map.txt'


class PopulationReferenceTests(unittest.TestCase):
    def test_all_land_ids_and_values_match_supplied_csv(self):
        with (ROOT / 'data/reference/world_1444_population.csv').open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        source = {r['province_id']: int(r['population']) for r in rows}
        self.assertEqual(len(source), len(rows))
        records = read_map_records(MAP)[2]
        land = {r[0] for r in records if r[1] not in ('Sea Zone', 'Ocean')}
        self.assertEqual(set(source), land)
        props = read_location_properties(MAP)
        self.assertEqual({p: v['population_1444'] for p, v in props.items() if p in land}, source)
        self.assertEqual(sum(source.values()), 412840000)
        self.assertTrue(all('population_1444' not in v for p, v in props.items() if p not in land))

    def test_all_existing_map_fields_preserved(self):
        protected = []
        for line in MAP.read_text(encoding='utf-8-sig').splitlines():
            if '|' not in line:
                continue
            fields = [v.strip() for v in line.split('|')]
            props = json.loads(fields[12]);props.pop('population_1444', None)
            protected.append(fields[:12] + [props])
        digest = hashlib.sha256(json.dumps(protected, sort_keys=True).encode()).hexdigest()
        report = json.loads((ROOT / 'validation_current/population_v235.json').read_text())
        self.assertEqual(digest, report['protected_map_fields_sha256'])

    def test_optional_population_accepts_zero_and_rejects_bad_values(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'map.txt'
            for value in (None, 0, 100, -1, True, 1.5, '100'):
                with self.subTest(value=value):
                    props = {} if value is None else {'population_1444': value}
                    path.write_text('[territories]\nP | Europe | 1 | 1 | Neutral | | food | Plains | Grassland | {} | {} | {} | ' + json.dumps(props), encoding='utf-8')
                    if value is None or type(value) is int and value >= 0:
                        self.assertEqual(read_location_properties(path)['P'], props)
                    else:
                        with self.assertRaises(ValueError):
                            read_location_properties(path)
            path.write_text('[territories]\nS | Sea Zone | 1 | 1 | Neutral | | none | Ocean | None | {} | {} | {} | {"population_1444": 1}', encoding='utf-8')
            with self.assertRaises(ValueError):
                read_location_properties(path)

    def test_reference_does_not_replace_economy_population(self):
        from test_trade_type1 import fixture
        env, runtime = fixture()
        before = {p: dict(v['trade_type_1']) for p, v in env['territory_economy'].items()}
        env['_LOCATION_PROPERTIES'] = {'A': {'population_1444': 2796000}}
        runtime.seed()
        self.assertEqual({p: v['trade_type_1'] for p, v in env['territory_economy'].items()}, before)


if __name__ == '__main__':
    unittest.main()
