"""Native embedded mouse messages, menu flag shortcuts and dashboard removal."""
import ctypes,time,json
from ctypes import wintypes
from pathlib import Path
def exercise(e,root,bridge,report):
    import tkinter as tk
    def wait(test,seconds=15):
        end=time.perf_counter()+seconds
        while not test():
            assert time.perf_counter()<end,'Native diplomacy input timeout'
            root.update();time.sleep(.01)
    def pump(seconds):
        end=time.perf_counter()+seconds
        while time.perf_counter()<end:root.update();time.sleep(.01)
    def widgets(w):
        for child in w.winfo_children():yield child;yield from widgets(child)
    assert not any(k.startswith('dashboard_') for k in e)
    assert e['national_topbar'].winfo_ismapped()
    targets=[p for p,o in e['territory_owner'].items() if o!=e['PLAYER'] and o<=e['ACTIVE_AI_COUNT'] and e['province_explored'](p)]
    assert targets
    # Choose a true interior point, avoiding marker-centre/coast approximations.
    from shapely.geometry import Polygon
    from shapely import union_all
    geo=json.loads(e['MAP_FILE'].with_name('province_polygons.json').read_text(encoding='utf-8'))
    p=targets[0];q=union_all([Polygon(r) for r in geo['polygons'][p]]).representative_point();owner=e['territory_owner'][p]
    assert e['territory_at_map_point'](q.x,q.y)==p
    e.update(MAP_ZOOM=3.,MAP_PAN_X=e['canvas'].winfo_width()/2-q.x*3,MAP_PAN_Y=e['canvas'].winfo_height()/2-q.y*3)
    bridge.publish();pump(.5)
    from renderer_next import bridge as bridge_module
    original_dispatch=bridge_module.dispatch_action
    def dispatch(env,event):report.setdefault('native_pointer_packets',[]).append(event);return original_dispatch(env,event)
    bridge_module.dispatch_action=dispatch
    calls=[];original=e['open_territory_diplomacy']
    def capture(province):calls.append(province);return original(province)
    e['open_territory_diplomacy']=capture
    api=ctypes.WinDLL('user32',use_last_error=True)
    api.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM];api.SendMessageW.restype=wintypes.LPARAM
    api.GetClientRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    api.GetWindow.argtypes=[wintypes.HWND,wintypes.UINT];api.GetWindow.restype=wintypes.HWND
    handle=api.GetWindow(bridge.native_handle,5) or bridge.native_handle
    rect=wintypes.RECT();assert api.GetClientRect(handle,ctypes.byref(rect))
    point=((rect.bottom//2)&0xffff)<<16|((rect.right//2)&0xffff)
    try:
        api.keybd_event(0x10,0,0,0);pump(.05)
        api.SendMessageW(handle,0x204,0x0006,point);pump(.12)
        api.keybd_event(0x10,0,2,0);pump(.05)
        api.SendMessageW(handle,0x205,0,point)
        wait(lambda:bool(calls));assert calls[-1]==p
    finally:api.keybd_event(0x10,0,2,0);e['open_territory_diplomacy']=original;bridge_module.dispatch_action=original_dispatch
    popup=next(w for w in root.winfo_children() if getattr(w,'target_owner',None)==owner)
    assert popup.target_owner==owner
    popup.owner_flag_button.event_generate('<Shift-Button-3>',x=3,y=3);root.update()
    assert e['management_notebook'].tab(e['management_notebook'].select(),'text')=='Diplomacy'
    assert e['diplomacy_target_var'].get()==e['PLAYER_NAMES'][owner]
    details=e['DIPLOMACY_DETAILS'];assert details.buttons
    details.buttons[0].event_generate('<Shift-Button-3>',x=3,y=3);root.update()
    assert e['diplomacy_target_var'].get()==e['PLAYER_NAMES'][details.buttons[0].country]
    from core.war_builder import open_builder
    window=open_builder(e,owner);root.update()
    flag=next(w for w in widgets(window) if getattr(w,'country',None)==owner)
    flag.event_generate('<Shift-Button-3>',x=3,y=3);root.update()
    assert root.grab_current() is None
    assert e['diplomacy_target_var'].get()==e['PLAYER_NAMES'][owner]
    window.destroy();popup.destroy()
    report.update(native_shift_right_click_early_shift_release=True,menu_flag_diplomacy_checked=True,war_menu_grab_released=True,dashboard_removed=True,simulation_days_advanced=0)
