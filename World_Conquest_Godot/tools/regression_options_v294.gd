extends "res://tools/regression_frontier.gd"
var app: Control
func shot(file: String) -> void:
 await RenderingServer.frame_post_draw
 check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func run() -> void:
 root.gui_embed_subwindows=true
 root.content_scale_size=Vector2i(1420,900);root.size=root.content_scale_size
 app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 var entry: Dictionary=app.scenarios[0]
 app._show_setup(entry.map);await settle()
 var events: OptionButton=app.setup_window.find_child("WorldEventsSelector",true,false)
 var forms: OptionButton=app.setup_window.find_child("FormablesSelector",true,false)
 check(events!=null and forms!=null,"Both setup dropdowns present")
 if events==null or forms==null:quit(1);return
 check(events.item_count==2 and forms.item_count==3,"Exact requested choices")
 check(events.get_item_text(0)=="Historical" and forms.get_item_text(0)=="Historical Only","English option labels")
 check(events.selected==1 and forms.selected==1,"Random/Plausible defaults preserve prior behavior")
 events.select(0);events.item_selected.emit(0)
 forms.select(2);forms.item_selected.emit(2)
 check(app.campaign_options=={"world_events":"historical","formables":"all"},"Menu choices stored")
 await shot("v294_setup")
 app._open_nation_picker();await settle()
 var picker=app._nation_picker_dialog.find_child("NationPicker",true,false)
 var atlas_events: OptionButton=picker.find_child("WorldEventsSelector",true,false)
 var atlas_forms: OptionButton=picker.find_child("FormablesSelector",true,false)
 check(atlas_events.selected==0 and atlas_forms.selected==2,"Atlas uses same pending options")
 atlas_forms.select(0);atlas_forms.item_selected.emit(0)
 check(forms.selected==0 and app.campaign_options.formables=="historical","Atlas change synchronizes main selector")
 atlas_forms.select(1);atlas_forms.item_selected.emit(1)
 await shot("v294_nation_selector")
 app._close_nation_picker();await settle()
 check(app.start_campaign(entry,"JASH"),"Starts campaign with chosen settings")
 app._pause_clock();app._resume_after_event=false
 for i in 30:
  await process_frame
  if app.state.get("events",[]).is_empty():break
  if is_instance_valid(app.event_dialog):
   var kind: String=app.state.events[0].get("type","")
   app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
 app._pause_clock();await settle()
 var saved: Dictionary=Native.invoke("save")
 check(saved.state.campaign_options=={"world_events":"historical","formables":"plausible"},"Real start persists selected options")
 var policy: Dictionary=Native.invoke("actors").decisions
 check(policy.form_japan.visible,"Plausible Japan remains visible with geographical gate")
 check(not policy.form_luggnagg.visible,"Fantasy hidden in Plausible")
 # Disposable UI fixture: relax only the land fraction in the loaded rule
 # payload. The native test checks the real territory/title prerequisites.
 # No authored geography or ownership is changed for a display test.
 var payload: Dictionary=Native.rules()
 var governance: Dictionary=Native.read_json("res://data/content/country_governance.json")
 governance.decisions.form_japan.min_land_fraction=0
 payload.country_rules_json=JSON.stringify(governance)
 payload.map_json=FileAccess.get_file_as_string(entry.map);payload.save_json=Native.invoke_raw("save")
 var loaded: Dictionary=Native.invoke("load",payload)
 print("UI fixture load: ",loaded.get("message","ok"))
 check(loaded.get("ok",false),"Load compatible setup/options")
 if not loaded.get("ok",false):quit(1);return
 app._render_state(loaded);await settle()
 await app._act("decision",{"decision":"form_japan"});await settle()
 check(app.state.countries.JASH.short_name=="Japan","Formation refreshes nation name immediately")
 var color: Color=app.world_map.data.country_color("JASH")
 check(color==Color("#b82737"),"Formable color overrides baked political palette")
 check(app.world_map.data.countries.JASH.get("formed_color","")=="#b82737","Renderer receives formed identity")
 await shot("v294_formed_japan")
 var frame: Dictionary=Native.invoke("advance",{"days":1,"compact_snapshot":true})
 check(frame.countries.JASH.get("formed_color","")=="#b82737","Compact day snapshots retain formed color")
 check(Native.invoke("save").state.countries.JASH.formed_nation=="JAPN","Save preserves formed tag identity")
 print("v294 GUI ",checks," checks; ",failures," failures")
 app.queue_free();await settle();quit(1 if failures else 0)
