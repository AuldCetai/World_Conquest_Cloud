"""Main-game value-economy contracts, independent of prototype files and GUI."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from core.trade_type1.runtime import Runtime,CONFIG
from core.trade_type1.construction import bound_construction


def fixture():
    e=dict(TERRITORIES={'A':(0,0,'Europe'),'B':(100,0,'Europe'),'sea':(50,0,'Ocean')},
           territory_owner={'A':0,'B':1,'sea':2},territory_controller={'A':0,'B':1,'sea':2},
           territory_economy={p:dict(buildings=[],development={},demographics={}) for p in ('A','B','sea')},
           PLAYER_NAMES=['A','B','Neutral'],PLAYER=0,turn_number=1,player_treasury={'0':1000.,'1':1000.,'2':0.},
           player_budgets={},BUDGET_DEFAULTS=dict(taxation=45,army_maintenance=75,diplomatic=0,cultural=0),
           player_stability={},player_government=lambda p:{},player_technology_effect=lambda *a:0,
           ARMY_REGISTRY=SimpleNamespace(records={}),last_economy_report={},finance_history={},
           NATION_SYSTEMS=None,log=lambda *a:None,recruitment_queues={},military_men=lambda p:600,at_war=lambda a,b:False,
           market_month=lambda:100,BUILDING_COSTS={b:r['cost'] for b,r in CONFIG['buildings'].items()})
    market=SimpleNamespace(assignment={'A':'a','B':'b'},markets={'a':dict(id='a',hub='north',centre='A',name='North'),'b':dict(id='b',hub='south',centre='B',name='South')})
    e['ensure_market_state']=lambda:market;e['owned_by']=lambda owner:[p for p,o in e['territory_owner'].items() if o==owner]
    r=Runtime(e);r.seed();e['BUILDING_PROJECTS']=bound_construction(r)()
    return e,r


class TradeType1Tests(unittest.TestCase):
    def test_income_and_settled_ledger_use_cents(self):
        e,r=fixture();e['player_technology_effect']=lambda *args:.123456
        e['player_treasury']['0']=1000.123456
        gross,cost,net=r.totals(0)
        self.assertEqual(net,round(gross-cost,2))
        self.assertTrue(all(v==round(v,2) for v in (gross,cost,net)))
        view=r.view()
        for row in view['forecast']['routes'].values():
            for key in ('requested','offered','accepted','returned','profit','unsold'):
                self.assertEqual(row[key],round(row[key],2))
        r.collect(0)
        cash=e['player_treasury']['0'];self.assertEqual(cash,round(1000.123456+net,2))
        self.assertTrue(all(v==round(v,2) for v in e['last_economy_report']['0'].values()))
        r.collect(0);self.assertEqual(cash,e['player_treasury']['0'])

    def test_seed_reference_and_empty_water(self):
        e,r=fixture();v=r.local('A')
        self.assertAlmostEqual(v['gross'],5);self.assertAlmostEqual(v['upkeep'],3)
        self.assertEqual(e['territory_economy']['sea']['trade_type_1']['urban'],0)
        self.assertEqual(r.supply('sea'),0)

    def test_monthly_collection_is_idempotent_and_preserves_fractions(self):
        e,r=fixture();r.collect(0);first=e['player_treasury']['0'];self.assertNotEqual(first,int(first))
        r.collect(0);self.assertEqual(e['player_treasury']['0'],first)
        payload=r.payload();restored=Runtime(e);restored.restore(payload);restored.collect(0)
        self.assertEqual(e['player_treasury']['0'],first)

    def test_settlement_frozen_between_staggered_national_payments(self):
        e,r=fixture();r.settle();before=deepcopy(r.frozen)
        e['territory_economy']['B']['trade_type_1']['levels']['Smithy']=0;r.invalidate()
        r.collect(1);self.assertEqual(r.frozen,before)

    def test_new_month_releases_one_new_payment(self):
        e,r=fixture();r.collect(0);one=e['player_treasury']['0'];e['market_month']=lambda:101
        r.collect(0);two=e['player_treasury']['0'];r.collect(0)
        self.assertGreater(two,one);self.assertEqual(e['player_treasury']['0'],two)

    def test_occupation_stops_output_not_household_costs(self):
        e,r=fixture();e['territory_controller']['A']=1;r.invalidate();row=r.view()['owners']['0']
        self.assertEqual(row['gross'],0);self.assertAlmostEqual(row['upkeep'],3);self.assertLess(row['net'],0)

    def test_armories_control_recruitment_and_queues_reserve_capacity(self):
        e,r=fixture();self.assertFalse(r.can_recruit(0))
        e['territory_economy']['A']['trade_type_1']['levels']['Armory']=1
        self.assertTrue(r.can_recruit(0));e['recruitment_queues']['0']=[dict(remaining=1)]
        self.assertFalse(r.can_recruit(0,queued=True))
        e['territory_controller']['A']=1;self.assertEqual(r.army_capacity(0),600)

    def test_construction_reserves_jobs_pauses_and_completes_levels(self):
        e,r=fixture();c=e['BUILDING_PROJECTS'];args=lambda b:( 'A',b,0,1,e['territory_owner'],e['territory_controller'],e['territory_economy'],e['player_treasury'],e['BUILDING_COSTS'])
        self.assertTrue(c.start(*args('Armory'))[0]);cash=e['player_treasury']['0']
        self.assertFalse(c.start(*args('Smithy'))[0]);self.assertEqual(cash,e['player_treasury']['0'])
        e['territory_controller']['A']=1;c.advance(2,e['territory_owner'],e['territory_controller'],e['territory_economy'])
        self.assertEqual(c.pending('A','Armory')['progress'],0)
        e['territory_controller']['A']=0
        for day in range(3,3+c.pending('A','Armory')['days']):c.advance(day,e['territory_owner'],e['territory_controller'],e['territory_economy'])
        self.assertEqual(e['territory_economy']['A']['trade_type_1']['levels']['Armory'],1)
        self.assertFalse(c.jobs)

    def test_construction_cancels_on_transfer_and_allows_repeat_levels(self):
        e,r=fixture();c=e['BUILDING_PROJECTS']
        self.assertTrue(c.start('A','Smithy',0,1,e['territory_owner'],e['territory_controller'],e['territory_economy'],e['player_treasury'],e['BUILDING_COSTS'])[0])
        e['territory_owner']['A']=1;c.advance(2,e['territory_owner'],e['territory_controller'],e['territory_economy'])
        self.assertFalse(c.jobs);self.assertEqual(e['territory_economy']['A']['trade_type_1']['levels']['Smithy'],10)

    def test_daily_provisions_are_shared_and_not_goods_stocks(self):
        e,r=fixture();key,stock=r.food_source('A',0);stock['food']-=3
        self.assertIs(r.food_source('B',0)[1],stock);self.assertEqual(stock['food'],17)
        e['turn_number']=2;self.assertEqual(r.food_source('A',0)[1]['food'],20)

    def test_war_blocks_manual_exports_without_destroying_principal(self):
        e,r=fixture();r.preferences['north']=dict(owner=0,manual=True,shares={'south':100})
        e['at_war']=lambda a,b:True;r.invalidate();view=r.view()
        self.assertEqual(view['forecast']['routes']['north>south']['offered'],0)
        self.assertAlmostEqual(view['owners']['0']['trade'],0)

    def test_estates_use_household_provisioning_not_unused_goods_stocks(self):
        from core.nation_systems import NationSystems
        e,r=fixture();r.settle();system=NationSystems(3)
        system.monthly(0,100,e['player_treasury'],{},stocks={},goods_availability=r.estate_availability)
        self.assertEqual(system.estates['0']['commoners']['goods_shortage']['missing'],[])
        e['territory_controller']['A']=1;e['market_month']=lambda:101;r.invalidate();r.settle()
        system.monthly(0,101,e['player_treasury'],{},stocks={},goods_availability=r.estate_availability)
        self.assertEqual(system.estates['0']['commoners']['goods_shortage']['penalty'],3)

    def test_saved_population_preferences_and_receipts_validated(self):
        e,r=fixture();r.collect(0)
        state=dict(trade_type='trade_type_1',trade_type_1=r.payload(),turn_number=1,territory_economy=deepcopy(e['territory_economy']),player_treasury=e['player_treasury'],building_projects={})
        self.assertEqual(Runtime.validate_save(state),r.payload())
        for change in ('type','population','allocation','receipt'):
            value=deepcopy(state)
            if change=='type':value['trade_type']='trade_type_0'
            if change=='population':value['territory_economy']['A']['trade_type_1']['urban']=0
            if change=='allocation':value['trade_type_1']['preferences']={'north':dict(owner=0,manual=True,shares={'south':float('nan')})}
            if change=='receipt':value['trade_type_1']['paid']=['0','0']
            with self.assertRaises(ValueError):Runtime.validate_save(value)


if __name__=='__main__':unittest.main()
