import copy,json,unittest
from pathlib import Path
from core.areas import AreaCatalog,partition,repair_document_areas
from core.intelligence import RegionCatalog
from core.map_editor_document import MapDocument
from core.regional_markets import MarketSystem
from core.location_environment import edge_days
ROOT=Path(__file__).resolve().parents[1]
class SharedMarketTests(unittest.TestCase):
    def setUp(self):
        self.t={p:(i*10,0,'Europe') for i,p in enumerate('abcd')};self.n={'a':['b'],'b':['a','c'],'c':['b','d'],'d':['c']};self.o={'a':0,'b':1,'c':1,'d':2};self.a={str(i):{'food':30} for i in range(3)};self.gold={str(i):100 for i in range(3)}
        self.s=MarketSystem();self.s.centre_definitions=[dict(id='venice',name='Venice',province='a')]
        self.rebuild();self.s.project(self.a)
    def rebuild(self):self.s.rebuild(self.t,self.n,self.o,self.o,{}, {},self.a)
    def test_shared_hub_crosses_borders_and_distant_members_can_trade(self):
        self.assertEqual(len(self.s.hubs),1);self.assertEqual({m['hub'] for m in self.s.markets.values()},{'venice'})
        self.assertNotEqual(self.s.assignment['a'],self.s.assignment['d'])
        k=self.s.assignment['d'];ok,offer=self.s.post_offer(k,'food',5,2,2,1);self.assertTrue(ok)
        buyer=self.s.assignment['a'];self.assertIn(offer,[x['id'] for x in self.s.board(buyer,self.n,lambda a,b:False)])
        self.assertEqual(self.s.board(buyer,self.n,lambda a,b:True),[])
        self.assertTrue(self.s.purchase_offer(offer,buyer,2,self.gold,self.a,1,self.n,lambda a,b:False)[0]);self.assertEqual(sum(a['food'] for a in self.a.values()),90);self.assertEqual(sum(self.gold.values()),300)
    def test_uninhabited_passage_carries_market_links_without_joining_it(self):
        self.s.rebuild(self.t,self.n,self.o,self.o,{}, {},self.a,transit_only={'b'})
        self.assertNotIn('b',self.s.assignment);self.assertIn('d',self.s.assignment)
        self.assertEqual(self.s.markets[self.s.assignment['a']]['hub'],self.s.markets[self.s.assignment['d']]['hub'])
    def test_participants_share_price_but_not_stock(self):
        self.a['0']['food']=0;self.a['2']['food']=90;self.s.sync(self.a)
        a,b=self.s.assignment['a'],self.s.assignment['d']
        self.assertEqual(self.s.price(a,'food','buy'),self.s.price(b,'food','buy'))
        self.assertEqual(self.s.markets[a]['stock']['food'],0);self.assertEqual(self.s.markets[b]['stock']['food'],90)
    def test_capture_preserves_catchment_and_national_goods(self):
        before=copy.deepcopy(self.a);geo=dict(self.s._catchment_assignment);self.o['a']=2;self.rebuild()
        self.s.project(self.a);self.assertEqual(self.a,before);self.assertEqual(self.s._catchment_assignment,geo)
        loaded=MarketSystem.from_payload(self.s.to_payload(),self.t,3,self.a);self.assertEqual(loaded.to_payload(),self.s.to_payload())
    def test_blocked_hub_and_remote_land_do_not_invent_capital_markets(self):
        self.s.centre_definitions=[dict(id='venice',name='Venice',province='a',reach=5)];self.rebuild()
        self.assertEqual(set(self.s.assignment),{'a'});self.assertFalse(self.s.owned(2,True))
        self.s.rebuild(self.t,self.n,self.o,self.o,{}, {},self.a,{'a'});self.assertFalse(self.s.assignment)
        self.s.project(self.a);self.assertEqual(sum(a['food'] for a in self.a.values()),90)
class AreaEnvironmentTests(unittest.TestCase):
    def test_new_environment_changes_movement(self):
        self.assertEqual(edge_days(10,('Marshland','Wetland'),('Marshland','Wetland')),21)
        self.assertEqual(edge_days(10,('Savanna','Grassland'),('Savanna','Grassland')),9)
        self.assertLessEqual(edge_days(10,('Plains','Farmlands'),('Plains','Farmlands')),edge_days(10,('Plains','Forest'),('Plains','Forest')))
    def test_partition_has_connected_three_to_five_groups(self):
        graph={str(i):{str(j) for j in (i-1,i+1) if 0<=j<17} for i in range(17)}
        groups=partition(set(graph),graph);self.assertEqual({p for g in groups for p in g},set(graph));self.assertTrue(all(3<=len(g)<=5 for g in groups))
    def test_maintained_catalogs_and_maps(self):
        for mid in ('world_1400','north_america','japan_1400'):
            d=MapDocument(ROOT/'maps'/mid/'wc_world_map.txt');t={p:(float(r[2]),float(r[3]),r[1]) for p,r in d.rows.items()};reg=RegionCatalog(d.catalogs['regions.json']['maps'][mid],t)
            cat=AreaCatalog(d.catalogs['areas.json']['maps'][mid],reg,t);self.assertEqual(len(cat.assignment),sum(r[1] not in ('Sea Zone','Ocean') for r in d.rows.values()))
            self.assertTrue(all(3<=len(a['provinces'])<=5 or a.get('exception') for a in cat.areas.values()))
    def test_area_repair_after_editor_merge_removes_stale_ids(self):
        d=MapDocument(ROOT/'maps/japan_1400/wc_world_map.txt')
        area=next(a for a in d.catalogs['areas.json']['maps'][d.map_id]['areas'].values() if len(a['provinces'])>=3);old=area['provinces'][-1]
        # Exercise catalog repair with the same ID removal performed by merge.
        del d.rows[old]
        for reg in d.catalogs['regions.json']['maps'][d.map_id]['regions'].values():reg['provinces']=[p for p in reg['provinces'] if p!=old]
        repair_document_areas(d);self.assertFalse(any(old in a['provinces'] or any(old in edge for edge in a['links']) for a in d.catalogs['areas.json']['maps'][d.map_id]['areas'].values()))
if __name__=='__main__':unittest.main()
