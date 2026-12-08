"""Focused monthly objectives and core-based peace regressions."""
import copy,unittest
from core.peace_deals import empty_offer,preview,plan_settlement
from core.peace_nations import candidates,liberate_assignments
from core.war_campaign import WarCampaign
class CorePeaceTests(unittest.TestCase):
 def setUp(self):
  self.args=dict(owners={'home':0,'fin1':1,'fin2':1,'shared':1,'return':1,'elsewhere':2},controllers={'home':0,'fin1':0,'fin2':1,'shared':1,'return':5,'elsewhere':2},treasury={'0':100,'1':100},stocks={'0':{},'1':{}},economy={},capitals={},at_war=lambda a,b:a!=b,score=100,exhaustion={},cores={'fin1':[3],'fin2':[3],'shared':[4,6],'return':[2],'elsewhere':[3]},core_peace=dict(liberation_cost=80,return_cost=50,all_bundle=True,conflicts='skip'))
  self.offer=empty_offer(0,1);self.terms=self.offer['concessions']['1']
 def test_liberation_bundle_revives_dormant_tags_at_fixed_cost(self):
  self.terms['liberate']=[3,4,6];before=copy.deepcopy(self.args);p=plan_settlement(self.offer,**self.args);n=p['preview']['nation_plans'][1]
  self.assertEqual(n['cost'],80);self.assertEqual(n['liberated'],[3,4]);self.assertEqual(n['blocked'],[6]);self.assertEqual(p['owners']['fin1'],3);self.assertEqual(p['owners']['fin2'],3);self.assertEqual(p['owners']['shared'],4);self.assertEqual(p['owners']['elsewhere'],2);self.assertEqual(p['controllers']['fin2'],3);self.assertEqual(self.args,before)
 def test_return_all_target_cores_only_from_defeated_party(self):
  self.terms['return_cores']=[2];p=plan_settlement(self.offer,**self.args);self.assertEqual(p['owners']['return'],2);self.assertEqual(p['controllers']['return'],5);self.assertEqual(p['preview']['costs'][1]['nations'],50);self.assertEqual(p['owners']['fin1'],1)
 def test_low_score_rejects_without_mutation(self):
  self.terms['liberate']=[3,4,6];self.args['score']=0;before=copy.deepcopy(self.args)
  with self.assertRaises(ValueError):plan_settlement(self.offer,**self.args)
  self.assertEqual(self.args,before)
 def test_eligibility_and_bundle_validated_again_at_commit(self):
  for field,values in [('liberate',[2]),('return_cores',[3]),('return_cores',[True]),('return_cores',[2,2]),('liberate',[3])]:
   offer=empty_offer(0,1);offer['concessions']['1'][field]=values
   with self.assertRaises(ValueError):preview(offer,**self.args)
  self.terms['liberate']=[3,4,6];self.args['owners']['elsewhere']=3
  with self.assertRaises(ValueError):plan_settlement(self.offer,**self.args)
 def test_conflicting_cession_and_core_terms_reject(self):
  self.terms.update(liberate=[3,4,6],provinces=['fin1'])
  with self.assertRaises(ValueError):plan_settlement(self.offer,**self.args)
 def test_maximum_matching_does_not_greedily_block_nation(self):
  assignment,blocked=liberate_assignments([3,4],{3:['A','B'],4:['A']});self.assertEqual(assignment,{'A':4,'B':3});self.assertFalse(blocked)
 def test_old_offers_and_ordinary_peace_are_unchanged(self):
  for side in self.offer['concessions'].values():side.pop('liberate');side.pop('return_cores')
  p=plan_settlement(self.offer,**self.args);self.assertEqual(p['owners'],self.args['owners']);self.assertEqual(p['controllers']['fin1'],1)
 def test_empty_terms_do_not_scan_core_eligibility(self):
  from unittest.mock import patch
  from core.peace_nations import resolve
  with patch('core.peace_nations.candidates',side_effect=AssertionError('Unnecessary province scan')):
   self.assertEqual(resolve({},1,{}, {},set())['cost'],0)
 def test_empty_nonlist_core_fields_still_reject(self):
  for field in ('liberate','return_cores'):
   self.terms[field]={}
   with self.assertRaises(ValueError):preview(self.offer,**self.args)
   self.terms[field]=[]
class MonthlyObjectiveTests(unittest.TestCase):
 def test_month_boundary_dedup_reload_and_cap(self):
  c=WarCampaign();c.begin(0,1,1,'goal');args=({'0:1':'war'},{'goal':1},{'goal':0},{},{})
  c.update(1,*args,month=16801);self.assertEqual(c.breakdown(0,1)['objective'],0)
  c.update(2,*args,month=16801);self.assertEqual(c.breakdown(0,1)['objective'],0)
  for m in range(16802,16820):
   c.update(m-16800+2,*args,month=m);value=c.score(0,1);c.update(m-16800+2,*args,month=m);self.assertEqual(c.score(0,1),value)
  self.assertEqual(c.breakdown(0,1)['objective'],25)
  loaded=WarCampaign.from_payload(c.to_payload(),{'goal':None},2);loaded.update(25,*args,month=16819);self.assertEqual(loaded.breakdown(0,1)['objective'],25)
 def test_defender_control_after_grace_and_no_daily_decay(self):
  c=WarCampaign();c.begin(0,1,1,'goal');args=({'0:1':'war'},{'goal':1},{'goal':1},{},{})
  c.update(1,*args,month=1);c.update(31,*args,month=2);self.assertEqual(c.breakdown(1,0)['objective'],2)
  c.update(32,{'0:1':'war'},{'goal':1},{'goal':2},{},{},month=2);self.assertEqual(c.breakdown(1,0)['objective'],2)
if __name__=='__main__':unittest.main()
