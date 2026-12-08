"""Focused economic rules for the isolated p001 trade prototype."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from prototypes.trade_population.model import Economy


class TradePrototypeTests(unittest.TestCase):
    def setUp(self):self.game=Economy.scenario()

    def test_reference_population_produces_five_costs_three_leaves_two(self):
        p=self.game.data['provinces']['P-SWE'];r=self.game.province_result(p)
        self.assertEqual((p['urban'],p['rural']),(2000,20000))
        self.assertAlmostEqual(r['gross'],5);self.assertAlmostEqual(r['upkeep'],3);self.assertAlmostEqual(r['net'],2)

    def test_buildings_share_workforce_and_failed_build_is_atomic(self):
        before=deepcopy(self.game.data)
        with self.assertRaisesRegex(ValueError,'workforce'):self.game.build('P-SWE','mine')
        self.assertEqual(self.game.data,before)
        self.game.build('P-SWE','armory')
        p=self.game.data['provinces']['P-SWE'];r=self.game.province_result(p)
        self.assertEqual(r['labor']['urban'],2000);self.assertEqual(r['army_capacity'],200)
        self.assertAlmostEqual(r['net'],1.7)
        with self.assertRaises(ValueError):self.game.build('P-SWE','workshop')

    def test_population_cannot_abandon_employed_workers(self):
        before=deepcopy(self.game.data)
        with self.assertRaises(ValueError):self.game.set_population('P-SWE',500,20000)
        self.assertEqual(before,self.game.data)
        self.game.set_population('P-SWE',3000,21000)
        self.assertEqual(self.game.labor(self.game.data['provinces']['P-SWE']),dict(urban=1000,rural=20000))

    def test_ten_export_and_five_import_workshops_yield_five_percent(self):
        route=dict(self.game.data['routes']['baltic_straits'],direction_bonus=0,transport_cost=0,risk=0)
        self.assertAlmostEqual(self.game.factor(route,self.game.region_results()),1.05)

    def test_source_capacity_and_population_demand_bound_shared_offers(self):
        d=self.game.data;d['rules']['demand_per_1000']=.0001
        report=self.game.forecast()
        for region,r in report['regions'].items():
            outgoing=sum(v['offered'] for v in report['routes'].values() if v['source']==region)
            incoming=sum(v['accepted'] for v in report['routes'].values() if v['target']==region)
            self.assertLessEqual(outgoing,min(r['pool'],r['export_capacity'])+1e-10)
            self.assertLessEqual(incoming,r['demand']+1e-10)
        self.assertTrue(any(v['unsold']>0 for v in report['routes'].values()))

    def test_competing_imports_are_proportional_not_route_ordered(self):
        self.game.data['rules']['demand_per_1000']=.0001
        a=self.game.forecast();self.game.data['routes']=dict(reversed(list(self.game.data['routes'].items())))
        b=self.game.forecast()
        for key in a['routes']:self.assertAlmostEqual(a['routes'][key]['accepted'],b['routes'][key]['accepted'])
        rows=[r for r in a['routes'].values() if r['target']=='straits' and r['offered']>0]
        self.assertEqual(len(rows),2)
        self.assertAlmostEqual(rows[0]['accepted']/rows[0]['offered'],rows[1]['accepted']/rows[1]['offered'])

    def test_monthly_ledger_does_not_count_export_principal_twice(self):
        base=sum(self.game.province_result(p)['net'] for p in self.game.data['provinces'].values())
        before=sum(n['treasury'] for n in self.game.data['nations'].values());report=self.game.advance()
        delta=sum(n['treasury'] for n in self.game.data['nations'].values())-before
        self.assertAlmostEqual(delta,base+sum(r['profit'] for r in report['routes'].values()))
        self.assertEqual(self.game.data['month'],1)

    def test_trade_cannot_reexport_received_value_or_saved_treasury(self):
        original=self.game.forecast()
        for _ in range(24):self.game.advance()
        after=self.game.forecast()
        for key in original['routes']:
            self.assertAlmostEqual(after['routes'][key]['offered'],original['routes'][key]['offered'])
        self.assertEqual(self.game.data['month'],24)

    def test_ai_compares_risk_adjusted_return_and_avoids_losses(self):
        d=self.game.data;d['regions']['baltic']['player_controlled']=False
        risky=d['routes']['baltic_england'];risky.update(direction_bonus=.5,risk=.9)
        report=self.game.forecast()
        self.assertEqual(report['routes']['baltic_england']['offered'],0)
        self.assertGreater(report['routes']['baltic_straits']['offered'],0)

    def test_zero_demand_and_total_risk_have_no_hidden_positive_income(self):
        self.game.data['rules']['demand_per_1000']=0
        report=self.game.forecast();self.assertTrue(all(v['accepted']==0 for v in report['routes'].values()))
        self.game.data['rules']['demand_per_1000']=1
        self.game.data['routes']['baltic_straits']['risk']=1
        row=self.game.forecast()['routes']['baltic_straits']
        self.assertEqual(row['returned'],0);self.assertAlmostEqual(row['profit'],-row['accepted'])

    def test_deficit_regions_cannot_export_savings(self):
        self.game.data['rules']['household_upkeep_per_1000']=100
        report=self.game.forecast()
        self.assertTrue(all(v['pool']==0 for v in report['regions'].values()))
        self.assertTrue(all(v['offered']==0 for v in report['routes'].values()))
        self.assertTrue(all(v<0 for v in report['income'].values()))

    def test_craft_bonus_is_capped_and_allocation_edits_are_atomic(self):
        p=self.game.data['provinces']['P-SWE'];p['urban']=100000;p['buildings']['workshop']=1000
        self.assertEqual(self.game.region_results()['baltic']['craft_bonus'],.5)
        before=deepcopy(self.game.data)
        with self.assertRaises(ValueError):self.game.set_share('baltic_straits',60)
        self.assertEqual(self.game.data,before)

    def test_multiowner_market_profit_follows_positive_local_surplus(self):
        d=self.game.data;copy=deepcopy(d['provinces']['P-SWE']);copy.update(name='Second owner',owner='DAN');d['provinces']['P-OTHER']=copy
        report=self.game.forecast();profits=sum(r['profit'] for r in report['routes'].values() if r['source']=='baltic')
        base=sum(self.game.province_result(p)['net'] for p in d['provinces'].values() if p['owner']=='SWE')
        self.assertAlmostEqual(report['income']['SWE']-base,profits/2)

    def test_prototype_saves_roundtrip_without_accepting_main_saves(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'session.wctrade';self.game.advance();self.game.save(path)
            self.assertEqual(Economy.load(path).data,self.game.data)
            bad=Path(folder)/'main.wcgame';bad.write_text('{"save_format":79}')
            with self.assertRaises(ValueError):Economy.load(bad)
            with self.assertRaises(ValueError):self.game.save(bad)
            self.assertEqual(bad.read_text(),'{"save_format":79}')

    def test_invalid_nonfinite_economy_is_rejected(self):
        for mutate in (lambda d:d['rules'].update(demand_per_1000=float('nan')),
                       lambda d:d['provinces']['P-SWE'].update(urban=-1),
                       lambda d:d.update(provinces={}),
                       lambda d:d['routes']['baltic_straits'].update(risk=2)):
            d=deepcopy(self.game.data);mutate(d)
            with self.assertRaises(ValueError):Economy(d)


if __name__=='__main__':unittest.main()
