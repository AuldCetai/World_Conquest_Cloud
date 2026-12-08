"""New-game developer cache bypass and initial capital camera."""
import ast,unittest
from pathlib import Path
from types import SimpleNamespace

SOURCE=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
TREE=ast.parse(SOURCE)

class StartupViewTests(unittest.TestCase):
    def test_initial_camera_places_player_capital_at_canvas_center_at_three_x(self):
        calls=[];env=dict(root=SimpleNamespace(update_idletasks=lambda:None),
            canvas=SimpleNamespace(winfo_width=lambda:900,winfo_height=lambda:600),
            PLAYER=0,TERRITORIES={'Capital':(200,120,'Europe')},country_capital=lambda player:('Seat','Capital'),
            territory_center=lambda province:(200,120),MAP_ZOOM=2.,MAP_PAN_X=0,MAP_PAN_Y=0,MAP_ZOOM_MIN=2.,MAP_ZOOM_MAX=6,
            _update_map_zoom_counter=lambda:calls.append('counter'),draw_map=lambda:calls.append('draw'),log=lambda message:None)
        node=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='_start_at_player_capital')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<capital camera>','exec'),env)
        env['_start_at_player_capital']()
        self.assertEqual(env['MAP_ZOOM'],3.)
        self.assertEqual(200*3+env['MAP_PAN_X'],450)
        self.assertEqual(120*3+env['MAP_PAN_Y'],300)
        self.assertEqual(calls,['counter','draw'])
        env['_start_at_player_capital']()
        self.assertEqual(calls,['counter','draw'])
    def test_normal_start_preloads_and_developer_start_bypasses_only_preload(self):
        setup=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='open_new_game_setup')
        start=next(n for n in setup.body if isinstance(n,ast.FunctionDef) and n.name=='start_configured_game')
        branch=next(n for n in start.body if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=='skip_pregame_cache')
        for skip in (False,True):
            calls=[];env=dict(skip_pregame_cache=skip,log=lambda message:calls.append('skip'),
                preload_map_caches=lambda **kw:calls.append('preload'))
            exec(compile(ast.Module(body=[branch],type_ignores=[]),'<startup caching>','exec'),env)
            self.assertEqual(calls,['skip'] if skip else ['preload'])
        self.assertFalse(start.args.defaults[0].value)
        button=next(n for n in ast.walk(setup) if isinstance(n,ast.Call) and any(k.arg=='text' and isinstance(k.value,ast.Constant) and k.value.value=='Developer: skip map cache' for k in n.keywords))
        command=next(k.value for k in button.keywords if k.arg=='command')
        calls=[];callback=eval(compile(ast.Expression(command),'<developer button>','eval'),dict(start_configured_game=lambda **kw:calls.append(kw)))
        callback();self.assertEqual(calls,[{'skip_pregame_cache':True}])


class ResetViewTests(unittest.TestCase):
    def test_reset_uses_initial_capital_camera(self):
        node=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='reset_map_view')
        calls=[];scope={'_start_at_player_capital':lambda:calls.append('capital')}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<reset>','exec'),scope)
        scope['reset_map_view']();self.assertEqual(calls,['capital'])
