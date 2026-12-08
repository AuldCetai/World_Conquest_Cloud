"""Native editor mode switches; no map data saved or modified."""
import json,sys,tkinter as tk
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.world_editor_ui import MapEditor
def main():
    root=tk.Tk();errors=[];root.report_callback_exception=lambda *a:errors.append(str(a));modes={}
    try:
        editor=MapEditor(root,ROOT/'maps/world_1400/wc_world_map.txt');root.update()
        for mode in ('Provinces','Areas','Political'):
            editor.mode.set(mode);editor.refresh_mode();root.update()
            count=len(editor.geographic_text)
            assert count==(len(editor.document.rows) if mode=='Provinces' else len(editor.document.catalogs['areas.json']['maps']['world_1400']['areas']) if mode=='Areas' else 0)
            editor.zoom_by(1.2);editor.fit_view();root.update();modes[mode]=count
        assert not errors
    finally:root.destroy()
    report=dict(release='v212',native_windows=True,map='world_1400',modes=modes,errors=errors,data_saved=False,manual_visual_acceptance=False)
    (ROOT/'validation_current/native_editor_geographic_v212.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
