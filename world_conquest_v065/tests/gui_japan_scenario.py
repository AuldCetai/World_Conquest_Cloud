"""Native complete-application Japan, province diplomacy and regional-market smoke."""
import json,sys,tempfile,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
def main():
 import tkinter as tk
 from tkinter import ttk,messagebox,filedialog,simpledialog
 from PIL import ImageGrab,ImageChops
 game=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py';env={'__file__':str(game),'__name__':'__main__'};errors=[];result={};original_loop=tk.Misc.mainloop
 temp=tempfile.TemporaryDirectory();save=Path(temp.name)/'japan.wcgame';old={}
 for module,name,value in ((messagebox,'showinfo',lambda *a,**k:None),(messagebox,'showerror',lambda *a,**k:errors.append(str(a))),(messagebox,'showwarning',lambda *a,**k:errors.append(str(a))),(messagebox,'askyesno',lambda *a,**k:True),(simpledialog,'askstring',lambda *a,**k:'Conquest'),(filedialog,'asksaveasfilename',lambda **k:str(save)),(filedialog,'askopenfilename',lambda **k:str(save))):old[(module,name)]=getattr(module,name);setattr(module,name,value)
 def widgets(p):
  for w in p.winfo_children():yield w;yield from widgets(w)
 def drive():
  root=env['root'];folder=game.parent/'validation_current'
  try:
   env['MAP_ZOOM_LEVELS']=(.25,.5,1.)
   def bounded():env['MAP_ZOOM']=.25;env['MAP_PAN_X']=0;env['MAP_PAN_Y']=0;env['draw_map']()
   env['_start_at_player_capital']=bounded
   def events():
    for w in root.winfo_children():
     if isinstance(w,tk.Toplevel) and w.title() in ('World Event','National Event'):
      button=next((b for b in widgets(w) if isinstance(b,tk.Button)),None)
      if button:button.invoke()
    root.after(100,events)
   root.after(100,events)
   name=env['MAP_DEFINITIONS']['japan_1400']['name'];combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'));combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
   country_combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and any(str(v).startswith('JHOS') for v in w.cget('values')));country_combo.set(next(v for v in country_combo.cget('values') if str(v).startswith('JHOS')));country_combo.event_generate('<<ComboboxSelected>>');root.update()
   next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke();root.update();root.after(350,root.quit);original_loop(root)
   env['set_game_speed']('Paused');assert not errors,errors;assert env['MAP_FILE'].parent.name=='japan_1400';assert sum(v[2] not in ('Sea Zone','Ocean') for v in env['TERRITORIES'].values())==800 and len(env['COUNTRY_TAGS'])==34 and env['START_YEAR']==1400
   findings,diagnostic_errors,diagnostic_warnings=env['build_validation_report']()
   result['program_diagnostic']=dict(errors=diagnostic_errors,warnings=diagnostic_warnings,findings=findings)
   assert diagnostic_errors==0,findings
   assert next(f for f in findings if f[1]=='Country tag data')[2].endswith('wc_japan_clans_1400.json')
   assert {c['tag'] for c in env['COUNTRY_TAGS']}=={c['tag'] for c in env['JAPAN_COUNTRY_TAGS']}
   assert env['management_opener'].image.width()==100;assert len(env['ARMY_REGISTRY'].stationed)==34
   # Fog of War never exposes remote armies through markers or details.
   assert env['INTELLIGENCE'].known==set(env['TERRITORIES'])
   remote=next(a for a in env['ARMY_REGISTRY'].records.values() if a.owner!=env['PLAYER'] and a.province not in env['INTELLIGENCE'].visible)
   assert not env['army_is_visible'](remote.army_id);assert not env['canvas'].find_withtag('army_id_'+remote.army_id);assert env['open_army_details'](remote.army_id) is None
   base=tuple(env['canvas'].find_withtag('province_raster'));fulls=env['_MAP_RENDER_STATS']['full_redraws']
   env['set_relation'](env['PLAYER'],remote.owner,'alliance');env['_draw_map_impl']();root.update();assert env['army_is_visible'](remote.army_id)
   assert tuple(env['canvas'].find_withtag('province_raster'))==base;assert env['_MAP_RENDER_STATS']['full_redraws']==fulls
   env['set_relation'](env['PLAYER'],remote.owner,'neutral');env['_draw_map_impl']();root.update();assert not env['army_is_visible'](remote.army_id)
   env['SUBJECTS'][remote.owner]=env['PLAYER'];env['_draw_map_impl']();root.update();assert env['army_is_visible'](remote.army_id);env['SUBJECTS'].clear();env['_draw_map_impl']();root.update()
   assert env['canvas'].find_withtag('fog_of_war');assert not env['canvas'].find_withtag('market_marker');result['fog_hidden_armies_alliance_subject_and_retained_ids']=True
   env['map_mode_var'].set('Regions');env['_draw_map_impl']();root.update();assert env['canvas'].find_withtag('province_polygon_fill');assert not env['canvas'].find_withtag('market_marker');ImageGrab.grab(window=root.winfo_id()).save(folder/'japan_regions.png')
   env['map_mode_var'].set('Political');env['_draw_map_impl']();root.update()
   # Relations fills use diplomatic categories across complete land provinces.
   own=env['PLAYER'];ally,enemy=[p for p in env['AI_PLAYERS'] if p!=own][:2]
   env['set_relation'](own,ally,'alliance');env['set_relation'](own,enemy,'war')
   env['map_mode_var'].set('Relations');env['_draw_map_impl']();root.update()
   fills=env['canvas'].find_withtag('province_polygon_fill');assert fills
   for province in env['TERRITORIES']:
    items=env['canvas'].find_withtag('province_fill_'+province)
    if env['TERRITORIES'][province][2]=='Sea Zone':assert not items
    for item in items:assert env['canvas'].itemcget(item,'fill')==env['territory_map_color'](province,'Relations')
   for owner,role in ((own,'self'),(ally,'alliance'),(enemy,'war')):
    capital=env['country_capital'](owner)[1];items=env['canvas'].find_withtag('province_fill_'+capital);assert items;assert env['canvas'].itemcget(items[0],'fill')==env['RELATION_MAP_COLORS'][role]
   assert env['canvas'].find_withtag('country_border');ImageGrab.grab(window=root.winfo_id()).save(folder/'relations_visibility.png');result['relations_land_fills_and_palette']=True
   env['set_relation'](own,ally,'neutral');env['set_relation'](own,enemy,'neutral');env['map_mode_var'].set('Political');env['_draw_map_impl']();root.update()
   # The management target variable has never been created. Click a different
   # owner from the first AI entry and invoke its actual Declare war callback.
   assert env['diplomacy_target_var'] is None
   province=next(p for p in env['TERRITORIES'] if 1<env['territory_owner'][p]<=env['ACTIVE_AI_COUNT']);target=env['territory_owner'][province]
   env['open_territory_diplomacy'](province);window=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and hasattr(w,'target_owner'));assert window.target_owner==target
   next(w for w in widgets(window) if isinstance(w,tk.Button) and w.cget('text')=='Declare war').invoke();root.update()
   assert env['at_war'](env['PLAYER'],target);assert not env['at_war'](env['PLAYER'],1);assert env['selected_diplomacy_target']() is None
   result['clicked_province_war_target_before_management']=env['PLAYER_NAMES'][target]
   env['set_relation'](env['PLAYER'],target,'neutral')
   capital=env['country_capital'](env['PLAYER'])[1];env['territory_economy'][capital]['buildings'].append('Market');env['inspected_territory']=capital;assert env['designate_market_centre'](capital)[0]
   env['open_trade_exchange']();root.update();env['management_notebook'].select(1);root.update();assert 'Tag: JHOS' in env['government_country_summary'].cget('text');assert 'Tag:' not in env['location_details_label'].get('1.0','end');env['management_notebook'].select(2);root.update();finance=env['management_notebook'].nametowidget(env['management_notebook'].tabs()[2]);market=finance.market_frame;engine=env['MARKET_ENGINE'];local=env['selected_market'](env['PLAYER']);owned=engine.owned(env['PLAYER'],True);assert len(owned)>1,owned
   destination=next(m['id'] for m in owned if m['id']!=local);engine.markets[local]['stock']['food']=10;engine.project(env['player_resources']);market.refresh_market();good=market.offer_variables['good'];quantity=market.offer_variables['quantity'];destvar=market.offer_variables['destination']
   target_label=next(v for w in widgets(market) if isinstance(w,ttk.Combobox) for v in w.cget('values') if destination in v);destvar.set(target_label);good.set('food');quantity.set('2');before=env['player_resources'][str(env['PLAYER'])]['food'];destination_before=engine.markets[destination]['stock']['food']
   next(w for w in widgets(market) if isinstance(w,tk.Button) and w.cget('text')=='Ship selected goods').invoke();root.update()
   assert engine.markets[destination]['stock']['food']==destination_before+2;assert env['player_resources'][str(env['PLAYER'])]['food']==before
   ImageGrab.grab(window=env['management_window'].winfo_id()).save(folder/'japan_markets.png');env['management_window'].withdraw()
   env['map_mode_var'].set('Markets');env['_draw_map_impl']();root.update();assert env['canvas'].find_withtag('market_marker');assert env['canvas'].find_withtag('country_border');assert not any(env['canvas'].type(i)=='text' and env['canvas'].itemcget(i,'text') in ('NORTH AMERICA','EUROPE','AUSTRALIA') for i in env['canvas'].find_all());ImageGrab.grab(window=root.winfo_id()).save(folder/'japan_scenario.png')
   env['save_game']();assert not errors,errors;payload=json.loads(save.read_text(encoding='utf-8'));before=engine.to_payload();assert payload['regional_markets']==before
   env['load_game']();root.update();assert not errors,errors
   after=env['MARKET_ENGINE'].to_payload()
   if after!=before:
    result['market_changes']={k:{'before':before['markets'].get(k),'after':after['markets'].get(k)} for k in set(before['markets'])|set(after['markets']) if before['markets'].get(k)!=after['markets'].get(k)}
    result['other_changes']={k:[before.get(k),after.get(k)] for k in before if k!='markets' and before.get(k)!=after.get(k)}
   assert after==before
   assert env['PLAYER_COUNTRY_TAG']=='JHOS';assert len(env['COUNTRY_TAGS'])==34
   capitals={env['country_capital'](p)[1] for p in range(env['ACTIVE_AI_COUNT']+1)}
   env['map_mode_var'].set('Political');env['_draw_map_impl']();root.update()
   focus=next(p for p in env['TERRITORIES'] if p not in capitals and env['territory_owner'][p]!=env['PLAYER'])
   old_owner=env['territory_owner'][focus];old_controller=env['territory_controller'][focus];base_ids=tuple(env['canvas'].find_withtag('province_raster'));redraws=env['_MAP_RENDER_STATS']['full_redraws']
   env['territory_owner'][focus]=env['PLAYER'];env['territory_controller'][focus]=env['PLAYER'];env['_draw_map_impl']();root.update()
   assert env['_MAP_RENDER_STATS']['full_redraws']==redraws
   assert tuple(env['canvas'].find_withtag('province_raster'))==base_ids
   import ctypes
   ctypes.windll.dwmapi.DwmFlush();partial=ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB')
   env['_MAP_GLOBAL_RENDER_KEY']=None;env['_draw_map_impl']();root.update();ctypes.windll.dwmapi.DwmFlush();full=ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB')
   partial.save(folder/'japan_incremental.png');full.save(folder/'japan_full_reference.png');difference=ImageChops.difference(partial,full);result['pixel_difference_box']=difference.getbbox();difference.save(folder/'japan_difference.png')
   assert difference.getbbox() is None
   result['japan_incremental_full_pixels_equal']=True;result['japan_base_items_retained']=True
   env['territory_owner'][focus]=old_owner;env['territory_controller'][focus]=old_controller
   env['map_mode_var'].set('Markets');env['_draw_map_impl']();root.update();assert env['canvas'].find_withtag('market_marker')
   colors={env['territory_map_color'](p,'Markets') for p in env['TERRITORIES']};assert len(colors)>1
   base_ids=tuple(env['canvas'].find_withtag('province_raster'));redraws=env['_MAP_RENDER_STATS']['full_redraws']
   env['territory_owner'][focus]=env['PLAYER'];env['territory_controller'][focus]=env['PLAYER'];env['_draw_map_impl']();root.update()
   assert env['_MAP_RENDER_STATS']['full_redraws']==redraws;assert tuple(env['canvas'].find_withtag('province_raster'))==base_ids
   ctypes.windll.dwmapi.DwmFlush();partial=ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB')
   env['_MAP_GLOBAL_RENDER_KEY']=None;env['_draw_map_impl']();root.update();ctypes.windll.dwmapi.DwmFlush();full=ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB')
   assert ImageChops.difference(partial,full).getbbox() is None
   partial.save(folder/'japan_market_mode.png');result['markets_incremental_full_pixels_equal']=True
   redraws=env['_MAP_RENDER_STATS']['full_redraws'];ids=tuple(env['canvas'].find_withtag('province_raster'));engine=env['ensure_market_state']();local=env['selected_market'](env['PLAYER'])
   ok,k=env['post_market_offer'](env['PLAYER'],'food',1,2,local);assert ok,k;env['_draw_map_impl']();root.update();assert tuple(env['canvas'].find_withtag('province_raster'))==ids;assert env['_MAP_RENDER_STATS']['full_redraws']==redraws;assert engine.cancel_offer(k,env['PLAYER'])
   result['listing_changes_retain_map_items']=True
   env['territory_owner'][focus]=old_owner;env['territory_controller'][focus]=old_controller
   # Actual hover widgets read the current inspected province and budget.
   env['inspected_territory']=capital;env['location_workspace'].select(env['location_buildings_tab']);env['update_ui']();root.update()
   for kind,button in env['development_buttons'].items():
    button.event_generate('<Enter>');root.update()
    labels=[w.cget('text') for w in widgets(root) if isinstance(w,tk.Label) and 'Projected 12 months' in str(w.cget('text'))]
    assert labels,(kind,'missing projected development tooltip');button.event_generate('<Leave>');root.update()
   result['development_projection_hover']=True
   loser=next(p for p in env['AI_PLAYERS'] if p!=env['PLAYER']);victor=env['PLAYER'];cap=env['country_capital'](loser)[1]
   env['set_relation'](victor,loser,'war');env['territory_controller'][cap]=victor
   for army in env['ARMY_REGISTRY'].records.values():
    if army.owner==loser:
     for regiment in army.regiments:regiment['men']=0
     env['ARMY_REGISTRY']._retire(army)
   env['ARMY_REGISTRY'].project(env['TERRITORIES'],env['armies'],env['army_composition'],env['territory_controller'])
   start=env['turn_number'];env['process_ai_peace']();env['turn_number']=start+2;env['process_ai_peace']();assert not env['PEACE_AI'].unconditional(victor,loser)
   env['turn_number']=start+3;env['process_ai_peace']();root.update();assert env['PEACE_AI'].unconditional(victor,loser);assert env['_game_speed_name']=='Paused'
   builder=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and hasattr(w,'province_lists'))
   builder.province_lists[loser].selection_set(0,'end');assert builder.preview_offer()['accepted'];root.update();ImageGrab.grab(window=builder.winfo_id()).save(folder/'unconditional_surrender.png');assert builder.confirm_offer();root.update();assert env['territory_owner'][cap]==victor;assert env['treaty_record'](victor,loser)['truce_until']==env['turn_number']+730;result['player_surrender_paused_builder']=True
   # Controlled contact exercises the actual battle-log/statistics adapter.
   registry=env['ARMY_REGISTRY'];own=next(a for a in registry.records.values() if a.owner==victor and a.status=='stationed');enemy=next(p for p in env['AI_PLAYERS'] if p!=victor and p!=loser and env['alive'](p))
   env['set_relation'](victor,enemy,'war');registry._new(enemy,{'infantry':3},'visiting',province=own.province)
   registry.project(env['TERRITORIES'],env['armies'],env['army_composition'],env['territory_controller']);env['turn_number']+=1;env['process_pending_movement_orders']();env['refresh_statistics_view']();root.update()
   battle=env['COMBAT_ENGINE'].battles[own.province];assert battle['history'];text=env['log_box'].get('1.0','end');assert 'D10=' in text and 'total battle losses' in text;assert 'regiments_lost' in env['stats_tree'].cget('columns')
   before=env['COMBAT_ENGINE'].to_payload();env['save_game']();env['load_game']();root.update();assert not errors,errors;assert env['COMBAT_ENGINE'].to_payload()==before;result['battle_log_statistics_and_roundtrip']=True
   result.update(japan_setup=True,clans=34,provinces=800,starting_armies=34,clan_flag=True,separate_domestic_markets=len(owned),explicit_domestic_shipment=True,centre_designation=True,market_markers=True,current_save_roundtrip=True,errors=errors,scope='Actual full Tk program with800-district Japan setup and bounded0.25 camera and three cache zooms; automated interaction, not manual campaign balance verification.')
  except Exception:errors.append(traceback.format_exc());result['errors']=errors
  finally:
   (folder/'japan_gui_results.json').write_text(json.dumps(result,indent=2));root.destroy()
 env['_validation_mainloop']=drive
 try:exec(compile(game.read_text(encoding='utf-8').replace('root.mainloop()','_validation_mainloop()'),str(game),'exec'),env)
 finally:
  for (module,name),value in old.items():setattr(module,name,value)
  temp.cleanup()
 print(json.dumps(result,indent=2))
 if errors:raise SystemExit(1)
if __name__=='__main__':main()
