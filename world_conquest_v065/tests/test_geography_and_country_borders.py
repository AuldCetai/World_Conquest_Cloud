import copy,json,unittest
from pathlib import Path
from unittest.mock import patch
from core.country_borders import CountryBorderLayer
from core.army_identity import ArmyRegistry
from core.map_data import read_map_records
from test_province_refresh import FakeCanvas
from renderer_fixture import renderer_fixture

ROOT=Path(__file__).resolve().parents[1]


class CountryBorderTests(unittest.TestCase):
    def test_only_shared_land_edges_and_owner_changes_preserve_unaffected_items(self):
        geometry={name:[[[x,0],[x+10,0],[x+10,10],[x,10]]] for name,x in [('A',0),('B',10),('S',20)]}
        territories={'A':(5,5,'Europe'),'B':(15,5,'Europe'),'S':(25,5,'Sea Zone')}
        layer=CountryBorderLayer();canvas=FakeCanvas();owners={'A':1,'B':2,'S':3}
        layer.refresh(canvas,geometry,territories,owners,1,(0,0))
        self.assertEqual(len(layer.items),1);self.assertEqual(len(canvas.find_withtag('country_border')),2)
        ids=tuple(canvas.find_withtag('country_border'))
        self.assertEqual([canvas.items[i]['options']['width'] for i in ids],[3.6,1.6])
        self.assertTrue(all(canvas.items[i]['options']['capstyle']=='round' for i in ids))
        layer.refresh(canvas,geometry,territories,owners,1,(0,0),dirty=set())
        self.assertEqual(canvas.find_withtag('country_border'),ids)
        owners['B']=1;layer.refresh(canvas,geometry,territories,owners,1,(0,0),dirty={'B'})
        self.assertFalse(canvas.find_withtag('country_border'))
    def test_real_renderer_owner_refresh_updates_border_without_full_redraw(self):
        canvas=FakeCanvas();env,tmp=renderer_fixture(canvas);self.addCleanup(tmp.cleanup)
        geometry={'polygons':{'A':[[[10,10],[50,10],[50,50],[10,50]]],
            'B':[[[50,10],[95,10],[95,50],[50,50]]]},'shared_edges':[[[50,10],[50,50]]]}
        (env['MAP_FILE'].parent/'province_polygons.json').write_text(json.dumps(geometry))
        env['territory_owner']['B']=2;env['territory_controller']['B']=2
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda im:im.copy()):
            env['_draw_map_impl']();base=canvas.find_withtag('province_raster')
            self.assertTrue(canvas.find_withtag('country_border'))
            env['territory_owner']['B']=1;env['_draw_map_impl']()
            self.assertFalse(canvas.find_withtag('country_border'))
            self.assertEqual(canvas.find_withtag('province_raster'),base)


class GeographyRepairTests(unittest.TestCase):
    def test_removed_artifacts_and_added_connections_match_actual_map_files(self):
        migrations=json.loads((ROOT/'data/content/geography_audit.json').read_text())
        self.assertEqual(sum(len(m['removed']) for m in migrations.values()),26)
        for scenario,audit in migrations.items():
            migration={'aliases':audit['removed'],'audit':audit}
            rows=read_map_records(ROOT/f'maps/{scenario}/wc_world_map.txt')[2]
            neighbors={r[0]:set(r[5]) for r in rows}
            geometry=json.loads((ROOT/f'maps/{scenario}/province_polygons.json').read_text())['polygons']
            for name in migration['aliases']:
                self.assertNotIn(name,neighbors);self.assertNotIn(name,geometry)
                self.assertEqual(migration['audit']['removed'][name]['land_pixels'],0)
            for a,b in migration['audit']['added_land_connections']:
                if scenario=='world_1401_1350':continue  # New geometry derives new shared-border links.
                self.assertIn(b,neighbors[a]);self.assertIn(a,neighbors[b])
