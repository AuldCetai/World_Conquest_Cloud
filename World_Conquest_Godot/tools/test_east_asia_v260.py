import unittest,json,collections
from pathlib import Path
from update_east_asia_demography import connected,JAPAN,TOTAL,rows
ROOT=Path(__file__).resolve().parents[1]
class DemographyTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.world=json.loads((ROOT/'data/scenarios/japan_1400/campaign_frontier.json').read_text(encoding='utf-8-sig'));cls.ps=rows(cls.world)
 def test_identifiers_links_and_capitals(self):
  self.assertEqual(set(self.ps),{f'JPN-{i:06d}' for i in range(1,8068)})
  for k,p in self.ps.items():
   self.assertTrue(all(n in self.ps for n in p['neighbors']),k)
  for tag,c in self.world['countries'].items():
   capital=c.get('capital','')
   if capital:self.assertIn(capital,self.ps)
 def test_population_preserved_and_hundreds(self):
  ps=[p for p in self.ps.values() if p.get('region') in JAPAN and p.get('habitable',False)]
  self.assertEqual(sum(p['urban']+p['rural'] for p in ps),TOTAL)
  for p in ps:
   self.assertEqual(p['urban']%100,0);self.assertEqual(p['rural']%100,0)
   self.assertGreaterEqual(p['urban']+p['rural'],100)
 def test_connected_small_areas_under_regions(self):
  areas=collections.defaultdict(set)
  for k,p in self.ps.items():
   if p.get('region_pack') in ['ming','korea'] and p.get('habitable',False):areas[p['area']].add(k)
  self.assertGreater(len(areas),1000)
  for key,ids in areas.items():
   self.assertTrue(2<=len(ids)<=5,(key,len(ids)));self.assertTrue(connected(ids,self.ps),key)
   self.assertEqual(len({self.ps[k]['region'] for k in ids}),1,key)
   self.assertEqual(set(self.world['areas'][key]['provinces']),ids)
 def test_cultures_sum_to_one_hundred(self):
  names=set()
  for p in self.ps.values():
   if p.get('region_pack')!='ming':continue
   shares=p['demographics']['cultures'];names.update(shares)
   self.assertAlmostEqual(sum(shares.values()),100.);self.assertTrue(all(0<v<=100 for v in shares.values()))
  self.assertTrue({'Wu Han','Min Han','Miao','Yi','Zhuang','Northern Han'}<=names)
 def test_all_authored_variants_use_same_japanese_census(self):
  for name in ['map.json','campaign_ryukyu.json','campaign.json','campaign_ming.json']:
   other=rows(json.loads((ROOT/'data/scenarios/japan_1400'/name).read_text(encoding='utf-8-sig')))
   for k,p in other.items():
    if p.get('region') in JAPAN and p.get('habitable',False):
     self.assertEqual((p['urban'],p['rural']),(self.ps[k]['urban'],self.ps[k]['rural']))
if __name__=='__main__':unittest.main()
