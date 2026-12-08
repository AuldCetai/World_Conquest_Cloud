"""Impassable location schema, movement/market rejection and geographic integrity."""
import json,tempfile,unittest
from pathlib import Path
from core.map_data import read_map_records,read_location_properties,read_produced_goods,read_location_environments
from core.location_titles import read_location_titles
from core.movement import MovementState,entry_permission,friendly
from core.regional_markets import MarketSystem

ROOT=Path(__file__).resolve().parents[1]

class ImpassableSchemaTests(unittest.TestCase):
    def write(self,blocked_neighbors='',incoming='',property_value=True,owner='Neutral'):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        path=Path(temporary.name)/'map.txt'
        fields=['Wilderness','Asia','50','50',owner,blocked_neighbors,'none','Mountains','None','{}','{"tag":"Neutral","since_day":1}','{}',json.dumps(dict(impassable=property_value))]
        path.write_text('[map]\nwidth=200\nheight=200\n[territories]\n'+ ' | '.join(fields)+'\nTown | Asia | 100 | 100 | TAG0 | '+incoming+'\n')
        return path
    def test_valid_property_reads_with_environment_titles_and_no_goods(self):
        path=self.write();_,_,rows=read_map_records(path)
        self.assertEqual(rows[0][5],())
        self.assertTrue(read_location_properties(path)['Wilderness']['impassable'])
        self.assertEqual(read_produced_goods(path)['Wilderness'],'none')
        self.assertEqual(read_location_environments(path)['Wilderness'],('Mountains','None'))
        self.assertEqual(read_location_titles(path)['Wilderness']['cores'],{})
    def test_incoming_and_outgoing_links_rejected(self):
        for outgoing,incoming in [('Town',''),('','Wilderness')]:
            with self.assertRaisesRegex(ValueError,'[Ii]mpassable'):read_map_records(self.write(outgoing,incoming))
    def test_flag_must_be_boolean(self):
        for bad in ('true',1,None):
            with self.assertRaises(ValueError):read_location_properties(self.write(property_value=bad))
    def test_national_ownership_rejected(self):
        with self.assertRaises(ValueError):read_map_records(self.write(owner='TAG0'))
    def test_movement_rejects_neutral_enemy_own_and_accessible_blocked_land(self):
        for owner in (0,1,2):
            state=MovementState({'a':(0,0,'Asia'),'b':(1,0,'Asia')},{'a':['b'],'b':['a']},{'a':0,'b':owner},{'a':3,'b':0},{},[],neutral_owner=2,at_war=lambda a,b:True,military_access=lambda a,b:True,impassable=frozenset({'b'}))
            self.assertFalse(entry_permission(state,'b',0));self.assertFalse(friendly(state,'b',owner))
    def test_impassable_economy_cannot_generate_raw_goods_or_income(self):
        import ast
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_province_economy_record')
        env={'_IMPASSABLE_PROVINCES':{'wild'},'territory_economy':{'wild':dict(base_income=999,buildings=['Mine'])}}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<economy>','exec'),env)
        self.assertEqual(env['_province_economy_record']('wild'),dict(income=0,resources={}))

    def test_impassable_excluded_from_markets(self):
        market=MarketSystem()
        market.rebuild({'a':(0,0,'Asia'),'b':(1,0,'Asia')},{'a':[],'b':[]},{'a':0,'b':0},{'a':0,'b':0},{},{0:'a'},{'0':{}},impassable={'b'})
        self.assertIn('a',market.assignment);self.assertNotIn('b',market.assignment)

class MaintainedGeographyTests(unittest.TestCase):
    def test_every_impassable_location_is_isolated_and_unproductive(self):
        for scenario in ('world_1401_1350','japan_1400'):
            path=ROOT/'maps'/scenario/'wc_world_map.txt';_,_,rows=read_map_records(path)
            properties=read_location_properties(path);goods=read_produced_goods(path)
            blocked={p for p,v in properties.items() if v.get('impassable')}
            if scenario=='world_1401_1350':self.assertTrue(blocked)
            for p,continent,x,y,owner,neighbors in rows:
                if p in blocked:self.assertEqual((owner,neighbors,goods[p]),('Neutral',(),'none'))
                self.assertFalse(set(neighbors)&blocked)
    def test_region_and_demographic_records_match_actual_topology(self):
        regions=json.loads((ROOT/'data/scenarios/regions.json').read_text());demo=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text())
        for scenario in ('world_1401_1350','japan_1400'):
            _,_,rows=read_map_records(ROOT/'maps'/scenario/'wc_world_map.txt');names={r[0] for r in rows};land={r[0] for r in rows if r[1] not in ('Ocean','Sea Zone')}
            assigned=[p for region in regions['maps'][scenario]['regions'].values() for p in region['provinces']]
            self.assertEqual(set(assigned),names);self.assertEqual(len(assigned),len(set(assigned)))
            self.assertEqual(set(demo['maps'][scenario]),land)
    def test_removed_provinces_not_present_and_capitals_valid(self):
        report=json.loads((ROOT/'data/scenarios/geography_changes_v127.json').read_text())
        for scenario,record in report['maps'].items():
            _,_,rows=read_map_records(ROOT/'maps'/scenario/'wc_world_map.txt');names={r[0] for r in rows}
            self.assertFalse(names&set(record['removed_ids']))
            geometry=json.loads((ROOT/'maps'/scenario/'province_polygons.json').read_text())
            self.assertEqual(set(geometry['polygons']),names)
            for filename in ('wc_country_tags_1400.json','wc_japan_clans_1400.json'):
                countries=json.loads((ROOT/'data/countries'/filename).read_text())['countries']
                for country in countries:
                    p=country.get('capital_provinces',{}).get(scenario)
                    if p:self.assertIn(p,names)
    def test_padding_disabled_with_valid_profiles(self):
        from core.graphics_budget import BUDGET
        self.assertEqual((BUDGET['camera_padding'],BUDGET['camera_safety']),(0,0))
    def test_sahara_expansion_and_asian_corridor_removal_preserve_capital_ids(self):
        report=json.loads((ROOT/'data/scenarios/geography_changes_v127.json').read_text());edit=report['v127']
        self.assertEqual(report['maps']['world_1401_1350']['capital_changes'],[])
        self.assertEqual([layer['direction'] for layer in edit['sahara_layers']],['south','south','west'])
        self.assertEqual(set(edit['explicit_merges']),{'Province 1401-0889','Province 1401-0917'})
        self.assertEqual(edit['protected_capital_enclaves'],['Province 1401-0977'])
        self.assertEqual(len(edit['removed_asian_corridors']),6)
    def test_every_authored_corridor_reaches_two_external_land_gates(self):
        for scenario in ('world_1401_1350','japan_1400'):
            path=ROOT/'maps'/scenario/'wc_world_map.txt';rows={r[0]:r for r in read_map_records(path)[2]};props=read_location_properties(path)
            corridors={p for p,v in props.items() if v.get('geography_kind')};blocked={p for p,v in props.items() if v.get('impassable')}
            for start in corridors:
                component={start};queue=[start];gates=set()
                for p in queue:
                    for q in rows[p][5]:
                        if q in corridors and q not in component:component.add(q);queue.append(q)
                        elif q not in corridors and q not in blocked and rows[q][1] not in ('Sea Zone','Ocean'):gates.add(q)
                self.assertGreaterEqual(len(gates),2,start)
