"""Opt-in real embedded game and editor probes for the rebuilt provinces."""
import json,time,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def exercise(env,root,bridge,report):
    audit=json.loads((ROOT/'validation_current/southward_v216.json').read_text(encoding='utf-8-sig'));ids=audit['new_ids']
    assert len(env['TERRITORIES'])==audit['world_total']
    known=[];hidden=[]
    for p in ids:
        assert p in env['TERRITORIES'];env['inspected_territory']=p;env['update_location_sidebar']()
        bridge.publish();revision=bridge.scene.revision;deadline=time.perf_counter()+40
        while bridge.applied_revision<revision:
            assert not bridge.closed and time.perf_counter()<deadline
            root.update();time.sleep(.01)
        expected=p if bridge.scene.visibility[p]>0 else None
        assert bridge.scene.inspected==expected,(p,bridge.scene.visibility[p],bridge.scene.inspected)
        (known if expected else hidden).append(p)
    blocked=[b['id'] for b in audit['barriers']['added']]+audit['desert_impassable']
    state=env['_movement_state']()
    for p in blocked:
        assert not env['NEIGHBORS'][p] and not env['entry_permission'](state,p,env['PLAYER']),p
    report.update(southward_new_province_requests=ids,known_inspections=known,ti_inspections_suppressed=hidden,impassable_entry_denied=blocked,live_geometry_count=audit['world_total'],simulation_days_advanced=0)

def editor():
    import tkinter as tk
    from core.world_editor_ui import MapEditor
    root=tk.Tk();errors=[];root.report_callback_exception=lambda *e:errors.append(str(e));modes={}
    try:
        ui=MapEditor(root,ROOT/'maps/world_1400/wc_world_map.txt');root.update()
        audit=json.loads((ROOT/'validation_current/southward_v216.json').read_text(encoding='utf-8-sig'))
        for p in audit['new_ids']:ui.select(p);root.update();assert p in ui.document.rows
        for mode in ('Political','Terrain','Areas','Markets','Provinces'):
            ui.mode.set(mode);ui.refresh_mode();root.update();modes[mode]=len(ui.items)
        assert not errors
    finally:root.destroy()
    result=dict(passed=True,native_windows=True,modes=modes,errors=errors,data_saved=False,manual_gameplay=False)
    (ROOT/'validation_current/native_editor_v216.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':editor()
