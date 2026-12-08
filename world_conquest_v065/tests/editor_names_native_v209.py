"""Small native editor smoke: geographic search, ID selection, rename and Undo."""
import json
import sys
import tkinter as tk
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_editor_memberships import MembershipTests
from core import world_editor_ui as ui
def main():
    fixture=MembershipTests();fixture.setUp();root=None
    try:
        fixture.d.set_display_name('C','River District')
        path=fixture.d.export_configuration(Path(fixture.tmp.name)/'named')
        root=tk.Tk();editor=ui.MapEditor(root,path);root.update()
        editor.search.set('River District');root.update()
        assert editor.list_ids==['C'] and editor.list.get(0)=='River District [C]'
        editor.list.selection_set(0);editor.pick_list(None);assert editor.selected=='C'
        ask=ui.simpledialog.askstring;ui.simpledialog.askstring=lambda *a,**kw:'River Valley'
        try:editor.rename_display()
        finally:ui.simpledialog.askstring=ask
        assert editor.document.display_name('C')=='River Valley' and 'C' in editor.document.rows
        editor.undo();assert editor.document.display_name('C')=='River District'
        result=dict(passed=True,native_tk=True,scope='Five-province fixture; display-name search, underlying ID selection, rename and Undo. No full-map graphical performance claim.')
        (ROOT/'validation_current/editor_names_v209.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
    finally:
        if root:root.destroy()
        fixture.doCleanups()
if __name__=='__main__':main()
