import unittest
from core.presentation_repairs import PresentationRepairs
class Repairs(unittest.TestCase):
 def test_only_successful_repeated_repairs_merge_inside_transaction(self):
  batch=PresentationRepairs();calls=[]
  @batch.once
  def repair():calls.append('repair')
  @batch.transaction
  def ui():repair();repair()
  ui();ui();self.assertEqual(calls,['repair','repair']);repair();repair();self.assertEqual(len(calls),4)
 def test_nested_scopes_do_not_repair_twice_or_leak(self):
  batch=PresentationRepairs();calls=[]
  @batch.once
  def repair():calls.append(1)
  inner=batch.transaction(repair)
  @batch.transaction
  def ui():repair();inner();repair()
  ui();self.assertEqual(calls,[1]);self.assertEqual(batch.depth,0);self.assertFalse(batch.done)
 def test_failure_retries_and_scope_restores(self):
  batch=PresentationRepairs();calls=[]
  @batch.once
  def repair():calls.append(1);raise ValueError('invalid')
  @batch.transaction
  def ui():
   for _ in range(2):
    with self.assertRaises(ValueError):repair()
  ui();self.assertEqual(len(calls),2);self.assertFalse(batch.done)
 def test_independent_repairs_and_ui_exception(self):
  batch=PresentationRepairs();calls=[]
  a=batch.once(lambda:calls.append('a'));b=batch.once(lambda:calls.append('b'))
  @batch.transaction
  def ui():a();b();raise RuntimeError('widget')
  with self.assertRaises(RuntimeError):ui()
  self.assertEqual(calls,['a','b']);self.assertEqual(batch.depth,0);self.assertFalse(batch.done)
if __name__=='__main__':unittest.main()
