"""Focused native peace editor regression, separate from complete-game smoke."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from PIL import ImageGrab
from core.peace_builder import open_builder
from core.peace_deals import preview,plan_settlement
root=tk.Tk();root.geometry('200x100+20+20');results={};commits=[]
args=dict(owners={'Paris':1,'Calais':2,'Rouen':2},controllers={'Paris':1,'Calais':1,'Rouen':1},treasury={'1':100,'2':100},stocks={'1':{'food':10},'2':{'food':10}},economy={},capitals={1:'Paris',2:'Calais'},at_war=lambda a,b:a!=b,score=70,exhaustion={})
def window():return open_builder(root,1,2,['Neutral','France','England'],args['owners'],args['controllers'],str,lambda offer:preview(offer,**args),lambda offer:commits.append(plan_settlement(offer,**args)),'War score +70; bilateral peace preview.')
try:
 win=window();root.update();win.offer_variables[2]['gold'].set('5');win.offer_variables[2]['goods']['food'].set('2');win.province_lists[2].selection_set(0)
 assert win.preview_offer()['accepted'];root.update();assert not commits
 folder=Path(__file__).resolve().parents[1]/'validation_current';ImageGrab.grab(window=win.winfo_id()).save(folder/'peace_builder_preview.png')
 win.offer_variables[2]['gold'].set('6');assert not win.confirm_offer();assert not commits
 assert win.confirm_offer();assert len(commits)==1 and commits[0]['owners']['Calais']==1 and commits[0]['owners']['Rouen']==2
 win=window();win.offer_variables[1]['gold'].set('101');assert win.preview_offer() is None;win.destroy();assert len(commits)==1
 results=dict(native_preview=True,changed_terms_require_review=True,confirm=True,invalid_rejected=True,cancel_read_only=True,errors=[])
finally:root.destroy()
(folder/'peace_builder_gui_results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results))
