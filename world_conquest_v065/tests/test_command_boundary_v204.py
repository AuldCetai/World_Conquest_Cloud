"""Exercise actual main-program command adapters without starting Tk."""
import ast,unittest
from pathlib import Path
from types import SimpleNamespace
from core.realtime import CommandQueue
class CommandBoundaryTests(unittest.TestCase):
 def fixture(self):
  e=dict(PLAYER_COMMANDS=CommandQueue(),_COMMAND_HANDLERS={},TURN_RESOLUTION_ACTIVE=True,TURN_RESOLUTION_FAILED=False,game_over=False,PLAYER=0,
         ARMY_SELECTION=SimpleNamespace(ids=['A'],reconcile=lambda *a:None),ARMY_REGISTRY=None,inspected_territory='A',_DIPLOMACY_ACTION_TARGET=4,selected_diplomacy_target=lambda:4,tk=SimpleNamespace(TclError=RuntimeError),log=lambda *a:None)
  src=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
  names={'_execute_player_command','_bind_player_command','_turn_input_gate','_automatic_turn_callback','request_end_turn'};nodes=[n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name in names]
  exec(compile(ast.Module(body=nodes,type_ignores=[]),'<actual queued commands>','exec'),e);return e
 def test_captured_target_and_selection_revalidated_and_ui_context_restored(self):
  e=self.fixture();seen=[]
  e['build']=lambda good:seen.append((good,e['inspected_territory'],list(e['ARMY_SELECTION'].ids),e['_DIPLOMACY_ACTION_TARGET']))
  e['_bind_player_command']('build');self.assertTrue(e['build']('Farm'))
  e['ARMY_SELECTION'].ids=['B'];e['inspected_territory']='B';e['_DIPLOMACY_ACTION_TARGET']=9;e['TURN_RESOLUTION_ACTIVE']=False
  e['PLAYER_COMMANDS'].drain(e['_execute_player_command']);self.assertEqual(seen,[('Farm','A',['A'],4)])
  self.assertEqual(e['ARMY_SELECTION'].ids,['B']);self.assertEqual(e['inspected_territory'],'B');self.assertEqual(e['_DIPLOMACY_ACTION_TARGET'],9)
 def test_stale_target_rejection_does_not_discard_later_command(self):
  e=self.fixture();seen=[]
  def bad():raise ValueError('Province changed owner')
  e.update(bad=bad,good=lambda:seen.append('accepted'))
  for n in ('bad','good'):e['_bind_player_command'](n);e[n]()
  e['TURN_RESOLUTION_ACTIVE']=False;e['PLAYER_COMMANDS'].drain(e['_execute_player_command']);self.assertEqual(seen,['accepted'])
 def test_button_press_queues_once_and_release_cannot_double_invoke(self):
  e=self.fixture();seen=[]
  class Button:
   def __str__(self):return '.build'
   def invoke(self):seen.append(e['inspected_territory'])
  class Menu:pass
  e['tk']=SimpleNamespace(Button=Button,Checkbutton=Button,Menubutton=Menu,TclError=RuntimeError)
  e['ttk']=SimpleNamespace(Button=Button,Checkbutton=Button)
  button=Button();e['root']=SimpleNamespace(nametowidget=lambda path:button)
  self.assertEqual(e['_turn_input_gate'](SimpleNamespace(widget=button,type='4')),'break')
  self.assertEqual(e['_turn_input_gate'](SimpleNamespace(widget=button,type='5')),'break')
  self.assertEqual(len(e['PLAYER_COMMANDS'].pending),1)
  e['inspected_territory']='B';e['TURN_RESOLUTION_ACTIVE']=False
  e['PLAYER_COMMANDS'].drain(e['_execute_player_command']);self.assertEqual(seen,['A'])
 def test_modal_command_commit_cannot_start_another_simulation_day(self):
  e=self.fixture();scheduled=[]
  e.update(TURN_RESOLUTION_ACTIVE=False,phase='attack',_auto_turn_generation=1,_game_speed_name='Uncapped',SIMULATION_CLOCK=SimpleNamespace(fraction=1.),_schedule_auto_turn=lambda *a:scheduled.append(a))
  def execute(command):
   self.assertTrue(e['PLAYER_COMMANDS'].draining)
   self.assertFalse(e['request_end_turn']())
   e['_automatic_turn_callback'](1)
  e['PLAYER_COMMANDS'].submit('dialog');e['PLAYER_COMMANDS'].drain(execute)
  self.assertEqual(scheduled,[(1,25)]);self.assertFalse(e['PLAYER_COMMANDS'].draining)
 def test_unexpected_failure_retains_unprocessed_orders(self):
  q=CommandQueue();q.submit('bad');q.submit('later')
  def bad(c):raise RuntimeError('unexpected')
  with self.assertRaises(RuntimeError):q.drain(bad)
  self.assertEqual([c.name for c in q.pending],['later'])
if __name__=='__main__':unittest.main()
