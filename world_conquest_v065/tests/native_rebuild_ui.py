"""Opt-in actual editor and embedded GL selection checks for the current rebuild."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def sample(map_id):
 audit=json.loads((ROOT/f'validation_current/rebuild_v231_{map_id}.json').read_text(encoding='utf-8'));groups={}
 for p,label in audit['states'].items():
  if '@' in label:groups.setdefault(label.split('@')[0],[]).append(p)
 return [sorted(ids)[len(ids)//2] for ids in groups.values()]

def exercise(env,root,bridge,report):
 map_id=report['map'];turn=env['turn_number'];original=env['developer_visibility_var'].get()
 try:
  env['developer_visibility_var'].set(True);env['toggle_developer_visibility']();root.update()
  checked=[]
  for p in sample(map_id):
   env['inspected_territory']=p;env['update_location_sidebar']();bridge.publish();revision=bridge.scene.revision;deadline=time.perf_counter()+40
   while bridge.applied_revision<revision:
    assert not bridge.closed and time.perf_counter()<deadline;root.update();time.sleep(.01)
   assert bridge.scene.inspected==p,p
   assert env['location_details_label'].terrain_art.environment==(env['territory_terrain'](p),env['territory_vegetation'](p))
   checked.append(p)
  from core.movement import entry_permission
  audit=json.loads((ROOT/f'validation_current/rebuild_v231_{map_id}.json').read_text(encoding='utf-8'))
  state=env['_movement_state']()
  for entry in audit.get('new_impassable',[]):assert not entry_permission(state,entry['province'],env['PLAYER'])
  assert env['turn_number']==turn
  report.update(rebuilt_provinces_inspected=checked,barrier_entry_rejected=True,simulation_days_advanced=0)
 finally:
  env['developer_visibility_var'].set(original);env['toggle_developer_visibility']()

def editor(map_id):
 import tkinter as tk
 from core.world_editor_ui import MapEditor
 root=tk.Tk();errors=[];root.report_callback_exception=lambda *e:errors.append(str(e));modes={}
 try:
  ui=MapEditor(root,ROOT/f'maps/{map_id}/wc_world_map.txt');root.update()
  for p in sample(map_id):ui.select(p);root.update();assert p in ui.document.rows
  for mode in ('Political','Terrain','Areas','Markets','Provinces'):
   ui.mode.set(mode);ui.refresh_mode();root.update();modes[mode]=len(ui.items)
  assert not errors,errors
 finally:root.destroy()
 out=dict(passed=True,map=map_id,native_windows=True,modes=modes,errors=errors,data_saved=False,manual_gameplay=False)
 (ROOT/f'validation_current/native_editor_v231_{map_id}.json').write_text(json.dumps(out,indent=2),encoding='utf-8');print(out)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--map',default='world_1400');a=p.parse_args();editor(a.map)
