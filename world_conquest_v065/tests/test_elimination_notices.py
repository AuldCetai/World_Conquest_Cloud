"""Only elimination-message transitions and optional save metadata."""
import ast,unittest
from pathlib import Path
from types import SimpleNamespace
from core.elimination_notices import newly_eliminated,restore_notices

class EliminationNoticesTests(unittest.TestCase):
    def test_repeated_checks_announce_only_once(self):
        seen=set();self.assertEqual(newly_eliminated(range(3),{0,1},seen),[2])
        for _ in range(100):self.assertEqual(newly_eliminated(range(3),{0,1},seen),[])
    def test_revival_allows_a_new_elimination(self):
        seen={2};self.assertEqual(newly_eliminated(range(3),{0,1,2},seen),[])
        self.assertEqual(newly_eliminated(range(3),{0,1},seen),[2])
    def test_save_restore_and_old_save_seed_dead_players(self):
        self.assertEqual(restore_notices([2],range(3),{0,1}),{2})
        self.assertEqual(restore_notices(None,range(3),{0,1}),{2})
        self.assertEqual(restore_notices([2],range(3),{0,1,2}),set())
        with self.assertRaises(ValueError):restore_notices([9],range(3),{0,1})
    def test_actual_victory_callback_deduplicates_without_changing_victory(self):
        path=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
        f=next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='check_victory')
        logs=[];dialogs=[];live={0,1};env=dict(game_over=False,ACTIVE_AI_COUNT=2,PLAYER=0,AI_PLAYERS=[1,2],PLAYER_NAMES=['A','B','C'],
            alive=lambda p:p in live,log=logs.append,update_ui=lambda:None,messagebox=SimpleNamespace(showinfo=lambda *a:dialogs.append(a)))
        exec(compile(ast.Module(body=[f],type_ignores=[]),str(path),'exec'),env)
        for _ in range(8):env['check_victory']()
        self.assertEqual(logs,['C has been eliminated!']);self.assertFalse(dialogs)
        live.remove(1);env['check_victory']();env['check_victory']()
        self.assertEqual(logs,['C has been eliminated!','B has been eliminated!']);self.assertEqual(len(dialogs),1)

if __name__=='__main__':unittest.main()
