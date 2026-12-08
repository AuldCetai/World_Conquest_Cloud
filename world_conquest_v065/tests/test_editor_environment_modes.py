"""Focused editor mode and ocean graph regressions."""
import json,unittest
from pathlib import Path
from core.editor_map_modes import MODES,province_colors,starting_markets,TERRAIN_COLORS,VEGETATION_COLORS
from core.map_editor_document import MapDocument
from core.location_environment import TERRAIN_TRAVEL,VEGETATION_TRAVEL
ROOT=Path(__file__).resolve().parents[1]
class EditorModesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents=[MapDocument(ROOT/'maps'/m/'wc_world_map.txt') for m in ('world_1400','north_america','japan_1400')]
    def test_environment_palettes_cover_supported_types(self):
        self.assertEqual(set(TERRAIN_COLORS),set(TERRAIN_TRAVEL))
        self.assertEqual(set(VEGETATION_COLORS),set(VEGETATION_TRAVEL))
        for d in self.documents:
            for mode,col,palette in [('Terrain',7,TERRAIN_COLORS),('Vegetation',8,VEGETATION_COLORS)]:
                colors=province_colors(d,mode)
                self.assertEqual(set(colors),set(d.rows))
                for p in d.rows:
                    row=d.full_row(p)
                    if row[1] not in ('Ocean','Sea Zone') and not json.loads(row[12]).get('impassable'):
                        self.assertEqual(colors[p],palette[row[col]])
    def test_market_preview_and_edits(self):
        from types import SimpleNamespace
        def row(p,owner,neighbors):return [p,'Europe','0','0',owner,neighbors,'food','Plains','Grassland','{}',json.dumps({'tag':owner}),'{}','{}']
        rows={'a':row('a','A','b'),'b':row('b','A','a;c'),'c':row('c','B','b')}
        d=SimpleNamespace(rows=rows,full_row=lambda p:rows[p],countries={'countries':[{'tag':'A'},{'tag':'B'}]},map_id='test',catalogs={'historical_markets.json':{'maps':{'test':[{'id':'hub','name':'Hub','province':'a'}]}}})
        m=starting_markets(d)
        self.assertEqual(m.assignment['a'],m.assignment['b']);self.assertNotEqual(m.assignment['b'],m.assignment['c'])
        old=province_colors(d,'Markets')
        rows['b'][4]='B';rows['b'][10]=json.dumps({'tag':'B'})
        m=starting_markets(d)
        self.assertEqual(m.assignment['b'],m.assignment['c']);self.assertNotEqual(m.assignment['a'],m.assignment['b'])
        self.assertEqual(old,province_colors(d,'Markets'))
        self.assertEqual(len(m.hubs),1)
    def test_current_graph_and_removed_edges(self):
        report=json.loads((ROOT/'validation_current/editor_modes_oceans_v196.json').read_text())
        for d in self.documents:
            for p,r in d.rows.items():
                for q in filter(None,r[5].split(';')):
                    self.assertIn(p,d.rows[q][5].split(';'))
                    if r[1]=='Ocean':self.assertIn(d.rows[q][1],('Ocean','Sea Zone'))
            for e in report[d.map_id]['removed_ocean_links']:
                self.assertNotIn(e['b'],d.rows[e['a']][5].split(';'))
                seen={e['a']};todo=[e['a']]
                while todo:
                    for n in filter(None,d.rows[todo.pop()][5].split(';')):
                        if n not in seen:seen.add(n);todo.append(n)
                self.assertIn(e['b'],seen)
if __name__=='__main__':unittest.main()
