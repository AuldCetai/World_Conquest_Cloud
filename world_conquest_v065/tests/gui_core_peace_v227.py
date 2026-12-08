"""Native core-term controls and700px footer/cost visibility, no GL workload."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import tkinter as tk
from tkinter import ttk
from PIL import ImageGrab
from core.peace_builder import open_builder
from core.peace_deals import preview,plan_settlement
root=tk.Tk();root.geometry('200x100+20+20');commits=[]
args=dict(owners={'Stockholm':0,'Turku':0,'Helsinki':0,'Enemy':1,'Existing':3},controllers={'Stockholm':0,'Turku':0,'Helsinki':0,'Enemy':1,'Existing':3},treasury={'0':100,'1':100},stocks={'0':{},'1':{}},economy={},capitals={},at_war=lambda a,b:a!=b,score=100,exhaustion={},cores={'Turku':[2],'Helsinki':[2],'Enemy':[3]},core_peace=dict(liberation_cost=80,return_cost=50,all_bundle=True))
try:
 win=open_builder(root,0,1,['Sweden','Enemy','Finland','Existing nation'],args['owners'],args['controllers'],str,lambda o:preview(o,**args),lambda o:commits.append(plan_settlement(o,**args)),'Native peace core-term verification',cores=args['cores'],core_peace=args['core_peace'])
 win.liberation_bundles[0].set(True);win.term_notebooks[0].select(2);r=win.preview_offer();assert r['nation_plans'][0]['cost']==80 and r['nation_plans'][0]['liberated']==[2]
 root.update()
 def all_widgets(w):
  for c in w.winfo_children():yield c;yield from all_widgets(c)
 button=next(w for w in all_widgets(win) if isinstance(w,ttk.Button) and w.cget('text')=='Confirm settlement');assert button.winfo_rooty()+button.winfo_height()<=win.winfo_rooty()+win.winfo_height()
 texts=[w for w in all_widgets(win) if isinstance(w,tk.Text)];assert len(texts)==2 and all(w.winfo_height()>=60 for w in texts),[w.winfo_height() for w in texts]
 ImageGrab.grab(window=win.winfo_id()).save(ROOT/'validation_current/peace_core_controls_v227.png')
 win.liberation_bundles[0].set(False);win.nation_lists[1]['return_cores'].selection_set(0);assert win.preview_offer()['costs'][1]['nations']==50;assert win.confirm_offer();assert commits[0]['owners']['Enemy']==3
 result=dict(passed=True,native_tk=True,liberation_cost=80,return_cost=50,footer_visible=True,cost_text_visible=True,errors=[])
 (ROOT/'validation_current/peace_core_controls_v227.json').write_text(json.dumps(result,indent=2));print(result)
finally:root.destroy()
