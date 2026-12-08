import copy,json,tempfile,unittest
from pathlib import Path
from core.map_editor_document import MapDocument
from core.editor_memberships import set_memberships,membership,area_id,definitions,validate_market_catalog
from core.editor_map_modes import starting_markets
from core.market_geography import catchments
class MembershipTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);folder=Path(self.tmp.name)/'maps/world_1400';folder.mkdir(parents=True)
        rows=[];polygons={}
        for i,p in enumerate('ABCDE'):
            ns=';'.join(q for j,q in enumerate('ABCDE') if abs(i-j)==1)
            rows.append(' | '.join([p,'Europe',str(i*10+5),'5','SWED',ns,'food','Plains','Grassland','{}','{"tag":"SWED","since_day":1}','{}','{}']))
            polygons[p]=[[[i*10,0],[i*10+10,0],[i*10+10,10],[i*10,10]]]
        path=folder/'wc_world_map.txt';path.write_text('[map]\nwidth=200\nheight=200\n[territories]\n'+'\n'.join(rows),encoding='utf-8');path.with_name('province_polygons.json').write_text(json.dumps({'polygons':polygons}))
        d=self.d=MapDocument(path);d.countries={'countries':[dict(tag='SWED',name='Test',color='#123456',capital_provinces={'world_1400':'A'})]}
        d.catalogs['regions.json']['maps']['world_1400']={'regions':{'R':dict(name='Region',color='#555555',provinces=list('ABCDE'))},'initial_visibility':{},'initial_known_water':{}}
        d.catalogs['areas.json']['maps']['world_1400']={'areas':{'a':dict(name='A',region='R',color='#111111',provinces=list('ABC'),links=[['A','B'],['B','C']]),'b':dict(name='B',region='R',color='#222222',provinces=list('DE'),links=[['D','E']],exception='Island')}}
        d.catalogs['historical_demographics_1400.json']['maps']['world_1400']={p:{'cultures':{'Test':100},'religions':{'Sunni Islam':100}} for p in 'ABCDE'}
        d.catalogs['historical_markets.json']={'schema':1,'maps':{'world_1400':[dict(id='first',name='First',province='A'),dict(id='second',name='Second',province='E')]}}
    def test_move_membership_and_single_centre_then_undo(self):
        state=self.d.snapshot();set_memberships(self.d,{'C'},'b','second',True)
        self.assertEqual(area_id(self.d,'C'),'b');self.assertEqual(membership(self.d,'C'),'second')
        self.assertEqual(next(h['province'] for h in definitions(self.d) if h['id']=='second'),'C')
        self.assertEqual(sum(h['id']=='second' for h in definitions(self.d)),1)
        self.assertFalse(any(h['province']=='E' for h in definitions(self.d)))
        self.d.restore(state);self.assertEqual(area_id(self.d,'C'),'a');self.assertEqual(definitions(self.d)[1]['province'],'E')
    def test_invalid_disconnected_area_and_occupied_centre_are_atomic(self):
        state=self.d.snapshot()
        with self.assertRaisesRegex(ValueError,'adjacent'):set_memberships(self.d,{'A'},'b','second',False)
        self.assertEqual(self.d.snapshot(),state)
        with self.assertRaisesRegex(ValueError,'existing Market centre|already another'):set_memberships(self.d,{'A'},'a','second',True)
        self.assertEqual(self.d.snapshot(),state)
        with self.assertRaisesRegex(ValueError,'keeps one'):set_memberships(self.d,{'A'},'a','first',False)
        self.assertEqual(self.d.snapshot(),state)
    def test_explicit_unassigned_and_automatic_membership(self):
        set_memberships(self.d,{'C'},'a','unassigned');self.assertIsNone(membership(self.d,'C'))
        set_memberships(self.d,{'C'},'a','second');self.assertEqual(membership(self.d,'C'),'second')
        set_memberships(self.d,{'C'},'a','automatic');self.assertEqual(membership(self.d,'C'),'first')
    def test_configuration_export_reload_keeps_membership_and_centre(self):
        set_memberships(self.d,{'C'},'b','second',True);manifest=self.d.export_configuration(Path(self.tmp.name)/'export')
        other=MapDocument(manifest);self.assertEqual(area_id(other,'C'),'b');self.assertEqual(membership(other,'C'),'second');self.assertEqual(definitions(other)[1]['province'],'C')
    def test_regional_author_respects_modern_and_historical_cuts(self):
        from tools.us_states_v186 import author,geometry,U
        from shapely.geometry import box
        mask=box(0,0,50,10);zones={'Left':box(0,0,25,10),'Right':box(25,0,50,10)};front=('SWED','SWED')
        result=author(self.d,(set(self.d.rows),zones),prefix='Fixture198',finalize_cache=False,integer_seeds=True,group_counts={('Left',front):2,('Right',front):4},front_shapes={front:mask},maximum_curve=.2)
        self.assertEqual(result['after'],6);self.assertEqual(result['area_error'],0)
        for p,label in result['states'].items():self.assertLess(geometry(self.d.geometry['polygons'][p]).difference(zones[label]).area,1e-7)
        self.assertEqual(set(r[4] for r in self.d.rows.values()),{'SWED'})
    def test_occupation_does_not_remove_geographic_membership(self):
        row=self.d.full_row('C');row[10]='{"tag":"Neutral","since_day":1}';self.d.update('C',row)
        self.assertEqual(membership(self.d,'C'),'first')
        self.assertNotIn('C',starting_markets(self.d).assignment)
    def test_divide_inherits_explicit_market(self):
        from core.editor_division import divide
        set_memberships(self.d,{'C'},'a','second')
        divide(self.d,'C','C2',[(26,-1),(26,11)])
        self.assertEqual(membership(self.d,'C2'),'second');validate_market_catalog(self.d)
    def test_merge_preserves_membership_and_single_centre(self):
        set_memberships(self.d,{'D'},'b','second')
        self.d.merge({'D','E'},'D');validate_market_catalog(self.d)
        self.assertEqual(definitions(self.d)[1]['province'],'D');self.assertEqual(membership(self.d,'D'),'second')
        self.assertNotIn('E',self.d.catalogs['historical_markets.json']['assignments']['world_1400'])
    def test_batch_cannot_reassign_an_existing_centre(self):
        state=self.d.snapshot()
        with self.assertRaisesRegex(ValueError,'existing Market centre'):set_memberships(self.d,{'D','E'},'b','first')
        self.assertEqual(self.d.snapshot(),state)
    def test_centre_cannot_be_made_uninhabitable(self):
        row=self.d.full_row('A');row[12]='{"uninhabited":true}'
        with self.assertRaisesRegex(ValueError,'Market centre'):self.d.update('A',row)
        self.assertEqual(self.d.full_row('A')[12],'{}')
    def test_duplicate_centre_definitions_are_rejected(self):
        t={p:(i,0,'Europe') for i,p in enumerate('AB')}
        for defs in ([dict(id='one',province='A'),dict(id='one',province='B')],[dict(id='one',province='A'),dict(id='two',province='A')]):
            with self.assertRaises(ValueError):catchments(defs,t,{},set())
if __name__=='__main__':unittest.main()
