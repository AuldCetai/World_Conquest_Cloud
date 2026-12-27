extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool,message: String)->void:
 checks+=1
 if ok:print("PASS ",message)
 else:failures+=1;printerr("FAIL ",message)
func frames(n: int=8)->void:
 for i in n:await process_frame
func shot(file: String)->void:
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/"+file)
func _initialize()->void:
 root.gui_embed_subwindows=true
 root.size=Vector2i(1400,900);root.content_scale_size=root.size
 run.call_deferred()
func run()->void:
 check(Native.invoke("ping").get("port_revision")==286,"Production native revision 286")
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
 var entry: Dictionary={}
 for item: Dictionary in app.scenarios:
  if item.id=="japan_1400":entry=item
 check(app.start_campaign(entry,"XSAK"),"New Sakha campaign starts through actual UI")
 if failures:quit(1);return
 app._pause_clock();app._resume_after_event=false
 for i in 30:
  await process_frame
  if app.state.get("events",[]).is_empty():break
  if is_instance_valid(app.event_dialog):
   var kind: String=app.state.events[0].get("type","")
   app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
 app._pause_clock()
 var map=app.world_map
 var source: Dictionary=Native.read_json(entry.map)
 check(source.administrative_setup_revision==286,"Revised Regions/Areas chart loaded")
 check(map.data.province_ids.size()==8043,"Location count unchanged")
 var original:=Native.invoke_raw("save")
 check(original.contains('"administrative_setup_revision":286'),"Native save retains administrative revision")
 var payload: Dictionary=Native.rules()
 payload.map_json=FileAccess.get_file_as_string(entry.map);payload.map_path=entry.map
 payload.save_json=original.replace('"administrative_setup_revision":286','"administrative_setup_revision":285')
 var denied: Dictionary=Native.invoke("load",payload)
 check(not denied.get("ok",true) and "Regions/Areas" in str(denied.get("message","")),"Earlier administrative save rejected with new-campaign explanation")
 check(Native.invoke_raw("save")==original,"Rejected restore does not alter current campaign")
 payload.save_json=original
 check(Native.invoke("load",payload).get("ok",false),"Current revision save restores")
 var cap: String=app.state.countries.XSAK.capital
 var home: String=source.provinces[cap].region
 check(home!="Siberia & Steppe","Capital starts in subdivided Siberian region")
 var query: Dictionary=Native.invoke("inspect",{"province":cap})
 check(query.get("ok",false),"Native province inspection remains available")
 var raw:=Native.invoke_raw("save")
 var saved: Dictionary=JSON.parse_string(raw).state
 check(saved.provinces[cap].region==home,"Native simulation and map share region")
 check(saved.provinces[cap].area==source.provinces[cap].area,"Native simulation and map share area")
 check(not saved.get("developer",{}).get("reveal_map",false),"Fog/TI not disabled by administrative rebuild")
 await app._act("developer_option",{"option":"reveal_map","enabled":true})
 map.set_weather_enabled(false)
 map.focus_position(Vector2(-1250,-2800),.55)
 await frames(30)
 # Layout is intentionally lazy: warm the first Areas visit, then measure
 # repeated mode switches rather than mistaking initialization for replay.
 map.set_map_mode("Areas");await frames()
 var label_deadline:=Time.get_ticks_msec()+120000
 while Time.get_ticks_msec()<label_deadline:
  if map.overlay_layer._static_label_budget==null and map.overlay_layer.static_labels.builds>0:break
  await process_frame
 check(map.overlay_layer.static_labels.builds==1 and map.overlay_layer._static_label_budget==null,"Deferred static label initialization completed")
 var builds: int=map.overlay_layer.static_labels.builds
 var areas: int=source.areas.size()
 check(areas==1991,"All 1991 area records available")
 for mode: String in ["Regions","Areas","Vegetation","Areas"]:
  map.set_map_mode(mode);await frames(15)
  check(map.political_layer.mode==mode,mode+" mapmode selected")
  if mode=="Areas":
   var p: Dictionary=source.provinces[cap]
   check(map.political_layer._color_for_mode(cap).is_equal_approx(Color(source.areas[p.area].color)),"Areas uses authoritative muted catalog color")
  if mode=="Vegetation":
   var key: String=""
   for candidate: String in Native.read_json("res://reports/v286_administrative_changes.json").tundra:
    if not map.data.provinces[candidate].get("impassable",false):key=candidate;break
   check(map.data.provinces[key].vegetation=="Tundra","Northern Tundra classification reaches renderer")
   check(map.political_layer._color_for_mode(key).is_equal_approx(Color("#b3c5c6")),"Vegetation renders Tundra palette")
  await shot("v286_"+mode.to_lower()+"_gui.png")
 check(map.overlay_layer.static_labels.builds==builds,"Mapmode switches reuse static label layout")
 var metrics={"scope":"Isolated paused UI/mapmode checks, not a turn-time or GT510 benchmark", "locations":map.data.province_ids.size(),"areas":areas,"label_builds":builds,"label_build_usec":map.overlay_layer.static_labels.build_usec,"texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),"draw_calls":Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)}
 var file:=FileAccess.open("res://reports/v286_ui_metrics.json",FileAccess.WRITE);file.store_string(JSON.stringify(metrics,"  "))
 print("v286 GUI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
