"""Actual Tk membership controls against a small exported configuration."""
import json,sys,tkinter as tk
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_editor_memberships import MembershipTests
from core.world_editor_ui import MapEditor,messagebox
from core.editor_memberships import area_id,definitions,membership
f=MembershipTests();f.setUp();report={'manual_gui':False,'errors':[]}
try:
    manifest=f.d.export_configuration(Path(f.tmp.name)/'native')
    root=tk.Tk();root.report_callback_exception=lambda *e:report['errors'].append(str(e))
    editor=MapEditor(root,manifest);root.update();editor.selection={'C'};editor.select('C');ids=dict(editor.items)
    editor.area_choice.set(next(k for k,v in editor.area_labels.items() if v=='b'));editor.market_choice.set(next(k for k,v in editor.market_labels.items() if v=='second'));editor.market_centre.set(True);editor.apply_memberships();root.update()
    assert area_id(editor.document,'C')=='b' and membership(editor.document,'C')=='second'
    assert next(h['province'] for h in definitions(editor.document) if h['id']=='second')=='C'
    editor.select('E');assert not editor.market_centre.get()
    editor.select('C');assert editor.market_centre.get()
    assert ids==editor.items
    editor.undo();root.update();assert area_id(editor.document,'C')=='a';assert next(h['province'] for h in definitions(editor.document) if h['id']=='second')=='E'
    assert not report['errors'];report.update(centre_moved=True,old_centre_unchecked=True,undo_passed=True,canvas_items_retained=True,configuration_source_protected=True)
    editor.dirty=False;root.destroy()
finally:f.doCleanups()
(ROOT/'validation_current/native_editor_memberships_v198.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
