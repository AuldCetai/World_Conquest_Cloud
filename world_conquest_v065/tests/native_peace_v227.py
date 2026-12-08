"""Actual game peace builder: dormant Finland revival and targeted core return."""
import time
from pathlib import Path
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parents[1]
def exercise(e,root,bridge,report):
 from core.peace_deals import empty_offer,preview,plan_settlement
 from core.peace_nations import candidates
 sw=e['COUNTRY_INDEX_BY_TAG']['SWED'];fi=e['COUNTRY_INDEX_BY_TAG']['FINL'];enemy=next(p for p in range(e['ACTIVE_AI_COUNT']+1) if p!=sw and e['owned_by'](p))
 e['set_relation'](sw,enemy,'war')
 args=e['_peace_arguments']();dormant,_=candidates(sw,args['owners'],args['cores']);assert fi in dormant and not e['owned_by'](fi)
 # Use the actual UI with the player on the receiving side of liberation.
 from core.peace_builder import open_builder
 commits=[];window=open_builder(root,sw,enemy,e['PLAYER_NAMES'],args['owners'],args['controllers'],e['location_display_name'],lambda o:preview(o,score=100,force_accept=True,**e['_peace_arguments']()),lambda o:commits.append(o),'Native core peace verification',cores=args['cores'],core_peace=args['core_peace'])
 root.update();window.liberation_bundles[sw].set(True);r=window.preview_offer();assert r['nation_plans'][sw]['cost']==80 and fi in r['nation_plans'][sw]['liberated'];window.term_notebooks[sw].select(2);root.update()
 from tkinter import ttk
 def descendants(w):
  for child in w.winfo_children():yield child;yield from descendants(child)
 buttons=[w for w in descendants(window) if isinstance(w,ttk.Button) and w.cget('text')=='Confirm settlement'];assert len(buttons)==1 and buttons[0].winfo_rooty()+buttons[0].winfo_height()<=window.winfo_rooty()+window.winfo_height()
 ImageGrab.grab(window=window.winfo_id()).save(ROOT/'validation_current/peace_nations_v227.png');assert window.confirm_offer() and len(commits)==1
 e['settle_peace_offer'](commits[0],unconditional=True,refresh=False)
 assert e['owned_by'](fi);assert e['country_capital'](fi)[1] in e['owned_by'](fi)
 assert e['treaty_record'](sw,fi)['truce_until']==e['turn_number']+730
 # A Finnish core deliberately retained/recaptured by Sweden is returned to the
 # now-living Finnish target using the actual runtime settlement entry point.
 p=next(iter(e['owned_by'](fi)));e['territory_owner'][p]=sw;e['territory_controller'][p]=sw
 # Keep Finland alive if its release had only one eligible province.
 assert e['owned_by'](fi)
 e['treaty_record'](sw,enemy)['truce_until']=0
 e['set_relation'](sw,enemy,'war');o=empty_offer(enemy,sw);o['concessions'][str(sw)]['return_cores']=[fi]
 r=preview(o,score=100,**e['_peace_arguments']());assert r['costs'][sw]['nations']==50
 e['settle_peace_offer'](o,unconditional=True,refresh=False);assert e['territory_owner'][p]==fi
 e['ensure_intelligence']();bridge.publish();root.update()
 report.update(simulation_mutated=True,core_peace_native=True,finland_liberated=True,return_cores_native=True,liberated_capital_valid=True,fixed_truce=True)
