"""Opt-in native retained-map selection and editor checks; no turns or saves."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

MAP=sys.argv[sys.argv.index('--map')+1] if '--map' in sys.argv else 'world_1400'

def sample():
    audit=json.loads((ROOT/f'validation_current/east_v228_{MAP}.json').read_text(encoding='utf-8'))
    groups={}
    for p,label in audit['states'].items():groups.setdefault(label,[]).append(p)
    return [ids[round(i*(len(ids)-1)/3)] for ids in (sorted(v) for v in groups.values()) for i in range(4)]

def exercise(env,root,bridge,report):
    global MAP
    MAP=report['map']
    known=[];hidden=[]
    for p in sample():
        env['inspected_territory']=p;env['update_location_sidebar']();bridge.publish()
        revision=bridge.scene.revision;deadline=time.perf_counter()+40
        while bridge.applied_revision<revision:
            assert not bridge.closed and time.perf_counter()<deadline
            root.update();time.sleep(.01)
        expected=p if bridge.scene.visibility[p]>0 else None
        assert bridge.scene.inspected==expected
        (known if expected else hidden).append(p)
    from core.peace_nations import candidates
    from core.movement import entry_permission
    goryeo=env['COUNTRY_INDEX_BY_TAG']['GORY'];korea=env['COUNTRY_INDEX_BY_TAG']['KORE'];assert not env['owned_by'](goryeo)
    args=env['_peace_arguments']();dormant,_=candidates(korea,args['owners'],args['cores']);assert len(dormant[goryeo])==8
    state=env['_movement_state']();assert all(not entry_permission(state,p,env['PLAYER']) for p in ('WLD-001376','WLD-001377'))
    report['goryeo_core_peace_eligible']=True;report['impassable_entry_rejected']=True
    report.update(national_front_inspections=known,ti_inspections_suppressed=hidden,simulation_days_advanced=0)

def editor():
    import tkinter as tk
    from core.world_editor_ui import MapEditor
    root=tk.Tk();errors=[];root.report_callback_exception=lambda *e:errors.append(str(e));modes={}
    try:
        ui=MapEditor(root,ROOT/f'maps/{MAP}/wc_world_map.txt');root.update()
        for p in sample():ui.select(p);root.update();assert p in ui.document.rows
        for mode in ('Political','Terrain','Areas','Markets','Provinces'):
            ui.mode.set(mode);ui.refresh_mode();root.update();modes[mode]=len(ui.items)
        assert not errors
    finally:root.destroy()
    out=dict(passed=True,native_windows=True,modes=modes,errors=errors,data_saved=False,manual_gameplay=False)
    (ROOT/f'validation_current/native_editor_v228_{MAP}.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(out)
if __name__=='__main__':editor()
