"""Current save boundary: reject earlier geography before replacing live state."""
import ast,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1]
class SaveContractTests(unittest.TestCase):
 def test_current_format_matches_baseline(self):
  tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
  value=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SAVE_FORMAT_VERSION' for t in n.targets))
  baseline=json.loads((ROOT/'BASELINE_V233.json').read_text(encoding='utf-8'))
  self.assertEqual(value,baseline['save_format']);self.assertGreater(value,79)
 def test_old_geography_rejected_without_mutating_live_state(self):
  tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
  fn=next(n for n in tree.body if getattr(n,'name',None)=='load_game')
  version=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SAVE_FORMAT_VERSION' for t in n.targets))
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'prior.wcgame';text=json.dumps({'format_version':79});path.write_text(text,encoding='utf-8')
   owners={'sentinel':1};messages=SimpleNamespace(showerror=Mock())
   env=dict(root=None,json=json,SAVE_FORMAT_VERSION=version,filedialog=SimpleNamespace(askopenfilename=lambda **kw:str(path)),messagebox=messages,territory_owner=owners)
   exec(compile(ast.Module(body=[fn],type_ignores=[]),'load_game','exec'),env);env['load_game']()
   messages.showerror.assert_called_once();self.assertIn('Start a new campaign',messages.showerror.call_args.args[1])
   self.assertIs(env['territory_owner'],owners);self.assertEqual(path.read_text(encoding='utf-8'),text)
if __name__=='__main__':unittest.main()
