import json
import unittest
from datetime import date, timedelta
from pathlib import Path

from core.map_data import read_map_records, read_owner_tags
from core.graph import build_adjacency, validate_graph
from core.calendar import date_for_turn, turn_for_date, legacy_month_turn
from core.country_data import load_country_definitions

ROOT = Path(__file__).resolve().parents[1]


class CoreServiceTests(unittest.TestCase):
    def test_current_world_count_matches_map_registry(self):
        path = ROOT / "maps" / "world_1401_1350" / "wc_world_map.txt"
        width, height, records = read_map_records(path)
        self.assertEqual((width, height), (3000, 1620))
        definitions=json.loads((ROOT/'data/content/wc_map_registry.json').read_text())['maps']
        expected=next(d['province_count'] for d in definitions if d['id']=='world_1401_1350')
        self.assertEqual(len(records),expected)
        self.assertEqual(len({r[0] for r in records}),expected)

    def test_map_adjacency_is_symmetric_and_valid(self):
        names = ["A", "B", "C"]
        edges = [("A", "B"), ("B", "C"), ("A", "B")]
        graph = build_adjacency(names, edges)
        self.assertEqual(graph["A"], ["B"])
        self.assertEqual(graph["B"], ["A", "C"])
        self.assertEqual(graph["C"], ["B"])
        self.assertEqual(validate_graph(names, [("A", "B"), ("B", "C")]), [])

    def test_calendar_is_scenario_independent(self):
        start, end = date(1401, 1, 1), date(1800, 12, 31)
        self.assertEqual(date_for_turn(1, start, end, timedelta), start)
        self.assertEqual(date_for_turn(2, start, end, timedelta), date(1401, 1, 2))
        self.assertEqual(turn_for_date(date(1401, 1, 2), start, end), 2)
        self.assertEqual(legacy_month_turn(date(1402, 3, 1), 1401), 15)

    def test_country_data_service_loads_existing_tags(self):
        data, countries = load_country_definitions(ROOT / "data" / "countries" / "wc_country_tags_1400.json")
        self.assertTrue(data)
        self.assertGreater(len(countries), 10)
        self.assertEqual(len({c["tag"] for c in countries}), len(countries))

    def test_owner_tags_are_read_from_new_world_map(self):
        path = ROOT / "maps" / "world_1401_1350" / "wc_world_map.txt"
        tags = read_owner_tags(path, {"HUNG": {}, "SWED": {}, "ENGR": {}})
        self.assertTrue(tags)



if __name__ == "__main__":
    unittest.main()
