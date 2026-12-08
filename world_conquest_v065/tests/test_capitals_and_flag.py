import ast,json,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
from core.country_data import capital_province_for_map,load_country_definitions
from core.map_data import read_map_records

ROOT=Path(__file__).resolve().parents[1]


class CapitalAndFlagTests(unittest.TestCase):
    def test_each_present_country_has_a_valid_owned_capital_for_each_map(self):
        _,countries=load_country_definitions(ROOT/'data/countries/wc_country_tags_1400.json')
        for scenario in ('world_1400','world_1401_1350','europe_1400','north_america'):
            path=ROOT/f'maps/{scenario}/wc_world_map.txt'
            owners={r[0]:r[4] for r in read_map_records(path)[2]}
            for country in countries:
                province=capital_province_for_map(country,path)
                if country['tag'] in owners.values():self.assertEqual(owners.get(province),country['tag'])
                else:self.assertEqual(province,'')
    def test_custom_map_legacy_fallback_and_explicit_absence(self):
        country=dict(capital_province='Old',capital_provinces={'world_1401_1350':None})
        self.assertEqual(capital_province_for_map(country,'maps/custom/map.txt'),'Old')
        self.assertEqual(capital_province_for_map(country,'maps/world_1401_1350/map.txt'),'')
    def test_researched_changes_and_representative_seats_are_explicit(self):
        _,countries=load_country_definitions(ROOT/'data/countries/wc_country_tags_1400.json')
        countries={c['tag']:c for c in countries}
        self.assertEqual(countries['SERB']['capital_name'],'Kru\u0161evac')
        self.assertEqual(countries['BENG']['capital_name'],'Pandua')
        self.assertEqual(countries['MING']['capital_name'],'Nanjing')
        self.assertIn('representative',countries['ETHI']['capital_name'])
        self.assertIn('representative',countries['KANM']['capital_name'])
    def test_country_flag_uses_asset_retains_dimensions_and_caches_until_tag_changes(self):
        class Button:
            def configure(self,**kwargs):self.options=kwargs
        button=Button()
        env=dict(management_opener=button,FLAGS_DIR=ROOT/'assets/flags/countries',PLAYER_COUNTRY_TAG='ENGR',
            COLORS=['#ff0000'],PLAYER=0,_map_asset_revision=lambda p:(p.stat().st_size,p.stat().st_mtime_ns))
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='refresh_management_flag')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual flag refresh>','exec'),env)
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['refresh_management_flag']();first=button.image
            self.assertEqual(first.size,(100,40));self.assertEqual(button.options['width'],100)
            env['refresh_management_flag']();self.assertIs(button.image,first)
            env['PLAYER_COUNTRY_TAG']='FRAN';env['refresh_management_flag']()
            self.assertIsNot(button.image,first);self.assertEqual(button.image.size,(100,40))
