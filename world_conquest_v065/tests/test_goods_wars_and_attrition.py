import copy,json,unittest
from datetime import date
from pathlib import Path
from core.goods_market import transfer,manufacture,PRICES,NATURAL_GOODS
from core.map_data import read_map_records,read_produced_goods,read_location_properties
from core.finance_projection import projections
from core.war_campaign import WarCampaign
from core.campaign_attrition import CampaignAttrition,replenish
from core.regiments import army_men
from army_ui_fixture import army_ui_fixture

ROOT=Path(__file__).resolve().parents[1]

class GoodsAndProjectionTests(unittest.TestCase):
    def test_every_mapped_land_location_has_one_natural_good_and_no_manufactured_good(self):
        for path in (ROOT/'maps').glob('*/wc_world_map.txt'):
            records=read_map_records(path)[2];goods=read_produced_goods(path);properties=read_location_properties(path)
            self.assertEqual(set(goods),{r[0] for r in records})
            for name,continent,*_ in records:
                self.assertEqual(goods[name],'none') if continent in ('Sea Zone','Ocean') or any(properties[name].get(k) for k in ('impassable','uninhabited')) else self.assertIn(goods[name],NATURAL_GOODS)
                self.assertNotIn(goods[name],('tools','cloth'))
    def test_market_conserves_gold_and_goods_and_rejects_unfilled_orders_atomically(self):
        money={'1':100,'2':10};stocks={'1':{'food':1},'2':{'food':8}}
        self.assertTrue(transfer(1,2,'food',3,4,money,stocks)[0])
        self.assertEqual(sum(money.values()),110);self.assertEqual(sum(s['food'] for s in stocks.values()),9)
        before=copy.deepcopy((money,stocks))
        for quantity in (True,0,-1,101,7):self.assertFalse(transfer(1,2,'food',quantity,4,money,stocks)[0])
        self.assertEqual((money,stocks),before)
        money['1']=0;before=copy.deepcopy((money,stocks));self.assertFalse(transfer(1,2,'food',1,4,money,stocks)[0]);self.assertEqual((money,stocks),before)
    def test_workshops_consume_inputs_gold_and_create_tools_without_map_production(self):
        money={'1':10};stocks={'1':{'wood':3,'iron':2}}
        self.assertTrue(manufacture(1,'tools',2,money,stocks)[0])
        self.assertEqual(stocks['1'],dict(wood=1,iron=0,tools=2));self.assertEqual(money['1'],6)
        before=copy.deepcopy((money,stocks));self.assertFalse(manufacture(1,'tools',1,money,stocks)[0]);self.assertEqual((money,stocks),before)
    def test_monthly_projections_are_capped_and_use_calendar_month_length(self):
        result=projections(date(1401,2,15),75,-2,995,1000,10,100,40)
        self.assertEqual(result['days'],28);self.assertEqual(result['manpower'],5)
        self.assertEqual(result['stability'],-2);self.assertEqual(result['treasury'],60)
        self.assertEqual(projections(date(1404,2,1),0,-4,0,2000,10,40,60)['days'],29)

class WarCampaignTests(unittest.TestCase):
    def state(self):return {'A':1,'B':2},{'A':1,'B':2},{'A':{'development':{'Infrastructure':2}},'B':{'development':{}}},{1:'A',2:'B'}
    def test_bounded_symmetric_battle_score_and_duplicate_receipt_protection(self):
        ledger=WarCampaign();ledger.adjust(1,2,6,1,receipt='fight');ledger.adjust(1,2,6,1,receipt='fight')
        self.assertEqual(ledger.score(1,2),6);self.assertEqual(ledger.score(2,1),-6)
        self.assertEqual(ledger.wars['1:2']['contributions']['2']['men_lost'],600)
        ledger.adjust(1,2,1000,2);self.assertEqual(ledger.breakdown(1,2)['battles'],40)
    def test_occupation_is_recomputed_instead_of_awarded_repeatedly(self):
        owners,control,economy,capitals=self.state();control['B']=1;ledger=WarCampaign()
        ledger.update(1,{'1:2':'war'},owners,control,economy,capitals)
        self.assertEqual(ledger.breakdown(1,2)['occupation'],30);self.assertEqual(ledger.breakdown(1,2)['capitals'],10)
        before=ledger.to_payload();ledger.update(1,{'1:2':'war'},owners,control,economy,capitals);self.assertEqual(ledger.to_payload(),before)
        control['B']=2;ledger.update(2,{'1:2':'war'},owners,control,economy,capitals);self.assertEqual(ledger.breakdown(1,2)['occupation'],0)
    def test_objective_is_monthly_exhaustion_daily_and_bilateral(self):
        owners,control,economy,capitals=self.state();control['B']=1;ledger=WarCampaign();ledger.begin(1,2,1,'B')
        for turn in range(1,421):ledger.update(turn,{'1:2':'war'},owners,control,economy,capitals)
        self.assertEqual(ledger.breakdown(1,2)['objective'],25);self.assertLessEqual(ledger.score(1,2),100)
        self.assertGreater(ledger.exhaustion['1'],0)
        ledger.begin(1,3,151);ledger.adjust(1,3,4,151);ledger.finish(1,2)
        self.assertEqual(ledger.score(1,2),0);self.assertEqual(ledger.score(1,3),4)
    def test_ledger_roundtrip_and_nonfinite_contributions_rejected(self):
        ledger=WarCampaign();ledger.begin(1,2,1,'B');payload=json.loads(json.dumps(ledger.to_payload()))
        self.assertEqual(WarCampaign.from_payload(payload,{'A':None,'B':None},3).to_payload(),payload)
        payload['wars']['1:2']['contributions']['1']['men_lost']=float('nan')
        with self.assertRaises(ValueError):WarCampaign.from_payload(payload,{'A':None,'B':None},3)

class PersonnelAttritionTests(unittest.TestCase):
    def fixture(self):
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup)
        state=env['_movement_state']();state.at_war=lambda a,b:a!=b
        stocks={'1':{'food':100},'2':{'food':100}};engine=CampaignAttrition()
        return env,state,stocks,engine
    def apply(self,state,stocks,engine,turn=1,limit=10,capital='A'):
        return engine.apply(state,turn,date(1401,7,turn),{1:capital,2:'B'},stocks,lambda p:limit,lambda p:{'movement_cost':1})
    def test_overstacking_causes_personnel_losses_without_destroying_whole_regiments(self):
        env,state,stocks,engine=self.fixture();key=state.registry.primary_id('A')
        state.owners['A']=2
        loss=self.apply(state,stocks,engine,limit=1)
        self.assertGreater(loss[1],0);self.assertLess(loss[1],200)
        self.assertEqual(sum(state.registry.records[key].composition.values()),3)
        before=state.registry.to_payload();self.assertEqual(self.apply(state,stocks,engine,limit=1),{});self.assertEqual(state.registry.to_payload(),before)
    def test_unsupported_armies_have_grace_and_fractional_casualties_persist(self):
        env,state,stocks,engine=self.fixture();state.neighbors={'A':[],'B':[]}
        state.owners['B']=2
        key=state.registry.primary_id('B');before=army_men(state.registry.records[key])
        self.assertEqual(self.apply(state,stocks,engine,1),{})
        self.assertEqual(self.apply(state,stocks,engine,2),{})
        self.apply(state,stocks,engine,3)
        payload=engine.to_payload();clone=CampaignAttrition.from_payload(payload,state.territories,state.registry)
        self.assertEqual(clone.to_payload(),payload)
        for turn in (4,5,6):self.apply(state,stocks,clone,turn)
        self.assertLess(army_men(state.registry.records[key]),before)
    def test_food_consumption_and_starvation_apply_to_the_same_actual_personnel(self):
        env,state,stocks,engine=self.fixture();state.owners['A']=2;stocks['1']['food']=0
        before=sum(army_men(r) for r in state.registry.records.values())
        for turn in (1,2,3):self.apply(state,stocks,engine,turn)
        after=sum(army_men(r) for r in state.registry.records.values());self.assertLess(after,before)
    def test_supplied_stationary_home_armies_do_not_take_peacetime_weather_losses(self):
        env,state,stocks,engine=self.fixture()
        loss=engine.apply(state,1,date(1401,1,1),{1:'A'},stocks,lambda p:10,lambda p:{'movement_cost':1})
        self.assertEqual(loss,{})
    def test_replenishment_conserves_people_and_charges_inputs_without_resurrection(self):
        env,state,stocks,engine=self.fixture();key=state.registry.primary_id('A');r=state.registry.records[key].regiments[0];r['men']=137
        reserves={'1':1000};money={'1':50};total=army_men(state.registry.records[key])+reserves['1']
        self.assertTrue(replenish(state,key,1,reserves,money,stocks)[0])
        self.assertEqual(army_men(state.registry.records[key])+reserves['1'],total)
        self.assertEqual(reserves['1'],937);self.assertEqual(money['1'],49);self.assertEqual(stocks['1']['food'],99)
    def test_supply_forecast_is_read_only_and_includes_weather(self):
        env,state,stocks,engine=self.fixture();key=state.registry.primary_id('A')
        before=(engine.to_payload(),state.registry.to_payload(),copy.deepcopy(stocks))
        forecast=engine.forecast(state,key,'B',date(1401,1,1),'A',stocks,lambda p:10,lambda p:{'movement_cost':1})
        self.assertTrue(forecast['supplied']);self.assertEqual(forecast['rate'],0.)  # Owned-province immunity includes weather.
        self.assertEqual((engine.to_payload(),state.registry.to_payload(),stocks),before)
