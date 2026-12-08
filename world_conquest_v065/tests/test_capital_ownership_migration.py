import ast,json,hashlib,unittest
from pathlib import Path
from core.country_data import saved_country_order
from core.map_data import read_map_records,read_owner_tags
from tools.rebuild_capital_mappings import distinct_assignment

ROOT=Path(__file__).resolve().parents[1]


class CapitalOwnershipMigrationTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'))
    def test_close_capitals_get_distinct_optimal_provinces(self):
        self.assertEqual(distinct_assignment([[1.,2.],[1.,100.]]),[1,0])
        with self.assertRaises(ValueError):distinct_assignment([[1.],[2.]])
    def test_capital_provinces_owned_and_distinct_in_every_scenario(self):
        for scenario in self.data['capital_structural_signatures']:
            rows=read_map_records(ROOT/f'maps/{scenario}/wc_world_map.txt')[2];owners={r[0]:r[4] for r in rows}
            capitals=[(c['tag'],c['capital_provinces'][scenario]) for c in self.data['countries'] if c['capital_provinces'][scenario]]
            self.assertEqual(len(capitals),len({province for tag,province in capitals}))
            for tag,province in capitals:self.assertEqual(owners[province],tag)
        self.assertEqual(len(read_owner_tags(ROOT/'maps/world_1401_1350/wc_world_map.txt',
            {c['tag'] for c in self.data['countries']})),70)
    def test_explicit_new_saved_order_survives_map_changes_and_invalid_order_rejected(self):
        known=[c['tag'] for c in self.data['countries']];selected=known[0]
        self.assertEqual(saved_country_order({'indexed_country_tags': known},self.data['countries'],selected),known)
        with self.assertRaises(ValueError):saved_country_order({'indexed_country_tags': known[:-1]},self.data['countries'],selected)
    def test_current_coasts_preserve_land_capital_structure(self):
        from tools.build_coastal_seas import digest
        manifest=json.loads((ROOT/'data/scenarios/coastal_seas.json').read_text())['maps']
        for scenario,audit in manifest.items():
            rows=read_map_records(ROOT/f'maps/{scenario}/wc_world_map.txt')[2]
            land=[r for r in rows if r[1] not in ('Sea Zone','Ocean')];ids={r[0] for r in land}
            self.assertEqual(digest([[*r[:5],sorted(set(r[5])&ids)] for r in land]),audit['land_rows'])
