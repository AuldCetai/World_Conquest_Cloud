import ast,unittest
from pathlib import Path
from types import SimpleNamespace

SOURCE=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
TREE=ast.parse(SOURCE)

class GameControlsTests(unittest.TestCase):
    def test_toolbar_retains_end_turn_and_excludes_legacy_and_game_menu_actions(self):
        specs=next(node.value for node in TREE.body if isinstance(node,ast.Assign)
            and any(isinstance(t,ast.Name) and t.id=='button_specs' for t in node.targets))
        self.assertEqual([item.elts[0].value for item in specs.elts],['Retreat','End Turn'])
        deal=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='negotiate_peace_deal')
        pause=next(i for i,n in enumerate(deal.body) if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='set_game_speed')
        prefix=ast.FunctionDef(name='begin_deal',args=deal.args,body=deal.body[:pause+1],decorator_list=[])
        calls=[];env=dict(selected_diplomacy_target=lambda:2,relation_between=lambda a,b:'war',PLAYER=1,log=lambda *a:None,set_game_speed=calls.append)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[prefix],type_ignores=[])),'<peace pause>','exec'),env)
        env['begin_deal']();self.assertEqual(calls,['Paused'])
    def test_end_game_cancel_preserves_window_and_confirm_pauses_before_close(self):
        events=[];answer=[False]
        env=dict(root=SimpleNamespace(destroy=lambda:events.append('close')),
            set_game_speed=lambda value:events.append(value),
            messagebox=SimpleNamespace(askyesno=lambda *args,**options:answer[0]))
        node=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='end_game')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<end game>','exec'),env)
        env['end_game']();self.assertFalse(events)
        answer[0]=True;env['end_game']();self.assertEqual(events,['Paused','close'])

    def test_obsolete_fortify_and_movement_dialog_entry_points_are_removed(self):
        names={node.name for node in TREE.body if isinstance(node,ast.FunctionDef)}
        self.assertFalse(names & {'fortify','begin_fortify_phase','open_army_movement'})
