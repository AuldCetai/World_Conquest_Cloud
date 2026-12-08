"""Focused map modifier, flag shortcut and removed dashboard regressions."""
import ast,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from renderer_next.pointer_input import modifiers,release_modifiers,install_native_mouse_modifiers
from core.flag_navigation import bind_diplomacy
ROOT=Path(__file__).resolve().parents[1]
class InputTests(unittest.TestCase):
    def test_win32_message_modifier_bits_are_preserved_and_reader_restored(self):
        seen=[];window=NS(_get_modifiers=lambda:0)
        window._view_event_handlers={0x204:lambda *a:seen.append(window._get_modifiers())}
        reader=window._get_modifiers
        self.assertTrue(install_native_mouse_modifiers(window,1,2))
        window._view_event_handlers[0x204](0x204,0x000c,0)
        self.assertEqual(seen,[3]);self.assertIs(window._get_modifiers,reader)
        self.assertTrue(install_native_mouse_modifiers(window,1,2))
    def test_native_and_event_modifiers_and_early_release(self):
        self.assertEqual(modifiers(0,1,2,lambda key:0x8000 if key==0x10 else 0),(True,False))
        self.assertEqual(modifiers(2,1,2,lambda key:0),(False,True))
        self.assertEqual(release_modifiers((True,False),(False,False)),(True,False))
    def test_real_event_handlers_preserve_press_shift(self):
        tree=ast.parse((ROOT/'renderer_next/__main__.py').read_text())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        nodes=[n for n in main.body if isinstance(n,ast.FunctionDef) and n.name in ('on_mouse_press','on_mouse_release')]
        for n in nodes:
            n.decorator_list=[]
            for i,statement in enumerate(n.body):
                if isinstance(statement,ast.Nonlocal):n.body[i]=ast.copy_location(ast.Global(statement.names),statement)
        states=iter(((True,False),(False,False)));events=[]
        window=NS(get_framebuffer_size=lambda:(200,100),width=200,height=100)
        env=dict(press=None,snapshot=NS(appearances={'P':None},visibility={'P':2},revision=1),window=window,
            camera=NS(unproject=lambda xy:xy),prepared=NS(pick=lambda p,known:'P'),renderer=NS(overlay_layer=None),live=True,emit=events.append,
            pyglet=NS(window=NS(mouse=NS(LEFT=1,RIGHT=4,MIDDLE=2),key=NS(MOD_SHIFT=1,MOD_CTRL=2))),
            pointer_modifiers=lambda *a:next(states),release_modifiers=release_modifiers)
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<pointer handlers>','exec'),env)
        env['on_mouse_press'](50,50,4,0);env['on_mouse_release'](50,50,4,0)
        self.assertTrue(events[0]['shift']);self.assertEqual(events[0]['button'],'right')
    def test_flag_binding_keeps_left_click_and_releases_modal_grab(self):
        calls=[]
        class Widget:
            def __init__(self):self.bindings={'<Button-1>':'center'};self.released=False
            def bind(self,key,fn):self.bindings[key]=fn
            def winfo_toplevel(self):return self
            def grab_current(self):return self
            def grab_release(self):self.released=True
        for owner in (2,7):
            w=Widget();bind_diplomacy(w,owner,calls.append)
            self.assertEqual(w.bindings['<Shift-Button-3>'](None),'break');self.assertTrue(w.released)
            self.assertEqual(w.bindings['<Button-1>'],'center')
        self.assertEqual(calls,[2,7])
    def test_dashboard_creation_and_update_removed(self):
        source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        for name in ('dashboard_turn_value','dashboard_phase_value','dashboard_territories_value','dashboard_armies_value','def dashboard_card('):self.assertNotIn(name,source)
        self.assertIn('manpower_topbar_value',source);self.assertIn('stability_topbar_value',source)
    def test_province_diplomacy_uses_observed_owner_not_hidden_current_owner(self):
        source=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='open_territory_diplomacy')
        calls=[];env=dict(TERRITORIES={'P':None},province_explored=lambda p:True,map_observed_owner=lambda p:0,
            territory_owner={'P':2},PLAYER=1,PLAYER_NAMES=['Neutral','Player','Foreign'],root=None,
            messagebox=NS(showinfo=lambda *a,**kw:calls.append(a)),location_display_name=lambda p:p)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<province diplomacy>','exec'),env)
        env['open_territory_diplomacy']('P');self.assertEqual(calls[0][0],'Neutral location')
if __name__=='__main__':unittest.main()
