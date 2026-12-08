"""Automated native Tk mode switching; no manual gameplay verification."""
import sys,json,time,tkinter as tk,hashlib,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.world_editor_ui import MapEditor
from core.editor_map_modes import province_colors
parser=argparse.ArgumentParser();parser.add_argument("--release",default="v198");parser.add_argument("--map",choices=("world_1400","north_america","japan_1400"));args=parser.parse_args()
results=[]
for mid in ((args.map,) if args.map else ('world_1400','north_america','japan_1400')):
    path=ROOT/'maps'/mid/'wc_world_map.txt';before=hashlib.sha256(path.read_bytes()).hexdigest()
    root=tk.Tk();errors=[];root.report_callback_exception=lambda *e:errors.append(str(e))
    editor=MapEditor(root,path);root.update();ids=dict(editor.items);modes={}
    for mode in ('Terrain','Vegetation','Markets','Areas','Political'):
        start=time.perf_counter();editor.mode.set(mode);editor.refresh_mode();root.update()
        expected=province_colors(editor.document,mode)
        assert all(editor.canvas.itemcget(i,'fill')==expected[p] for i,p in editor.items.items())
        assert ids==editor.items
        modes[mode]=round((time.perf_counter()-start)*1000,2)
    import copy,tempfile
    names=[p for p,r in editor.document.rows.items() if r[1] not in ('Sea Zone','Ocean')][:2]
    editor.select(names[0]);editor.selection=set(names);old=copy.deepcopy(editor.document.catalogs)
    editor.quick_culture.set('Native UI test culture');editor.apply_quick_culture();root.update()
    profiles=editor.document.catalogs['historical_demographics_1400.json']['maps'][mid]
    assert all(profiles[p]['cultures']=={'Native UI test culture':100.} for p in names)
    assert all(profiles[p]['religions']==old['historical_demographics_1400.json']['maps'][mid][p]['religions'] for p in names)
    editor.undo();root.update();assert editor.document.catalogs==old
    assert not errors,errors
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before
    results.append(dict(map=mid,mode_switch_ms=modes,retained_province_items=len(ids),source_unchanged=True,bulk_culture_and_undo_checked=True,callback_errors=errors))
    root.destroy()
(ROOT/f'validation_current/native_editor_modes_{args.release}.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
