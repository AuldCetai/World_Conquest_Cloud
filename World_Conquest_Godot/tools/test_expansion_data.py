"""Focused data guards for coastal ports, governments and v268 rules."""
import json, math
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))
class ExpansionData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world=read('data/scenarios/japan_1400/campaign_frontier.json')
        cls.ports=read('data/scenarios/japan_1400/coastal_ports.json')
        cls.rules=read('data/content/country_governance.json')
    def test_all_physical_coasts_have_one_plan(self):
        plans={p['province'] for p in read('data/scenarios/japan_1400/harbors.json')['harbors']}
        for module in self.world['region_modules']:
            plans.update(p['province'] for p in read(module['geometry'].removeprefix('res://')).get('harbors',[]))
        added=[p['province'] for p in self.ports['harbors']]
        self.assertEqual(len(added),len(set(added)))
        self.assertFalse(plans.intersection(added),'Retain authored plans, do not duplicate them')
        self.assertFalse(self.ports['unplaced'])
        self.assertTrue(set(self.ports['coastal_provinces'])<=plans.union(added))
        self.assertTrue(all(i in self.world['provinces'] for i in added))
        self.assertTrue(all(sum(math.dist(a,b) for a,b in zip(row['connector'],row['connector'][1:]))<=2*row['scale'] for row in self.ports['harbors']),'Quays must not introduce long roads')
        print('Physical coasts:',len(self.ports['coastal_provinces']),'retained plans:',len(plans),'new:',len(added))
    def test_every_tag_has_supported_government(self):
        ids=set(self.world['countries'])-{'Neutral'}
        families=self.rules['government_type_by_tag']
        self.assertTrue(ids<=families.keys())
        self.assertTrue(all(families[tag] in {'monarchy','republic','theocracy','tribal'} for tag in ids))
        content=read('data/content/wc_content.json')
        self.assertTrue(all('government_'+s['id'] in self.rules['decisions'] for s in content['governments']))
        self.assertEqual(len(self.rules['mandate']['reforms']),7)
    def test_starting_law_and_coring(self):
        self.assertEqual(self.rules['categories']['conscription']['laws']['voluntary']['effects']['conscription_fraction'],.015)
        self.assertEqual(read('data/content/nation_systems.json')['coring_days'],730)
        self.assertTrue(all(self.rules['government_reforms'][family] for family in ['monarchy','republic','theocracy','tribal']))
if __name__=='__main__':unittest.main(verbosity=2)
