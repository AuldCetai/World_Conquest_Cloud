extends "res://tools/regression_frontier.gd"
var app: Control
func shot(file: String) -> void:
 await RenderingServer.frame_post_draw
 check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func run() -> void:
 root.set_disable_input(true)
 root.gui_embed_subwindows=true;root.content_scale_size=Vector2i(1420,900);root.size=root.content_scale_size
 var book:=Native.read_json("res://data/events/japan_timeline.json")
 check(book.events.size()==21,"21 entries in authored catalogue")
 var all_art:=true
 for e: Dictionary in book.events:
  var texture=load(str(e.art)) as Texture2D
  all_art=all_art and texture!=null and texture.get_width()>=1024 and texture.get_height()>=680
 check(all_art,"21 unique event paintings imported")
 app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._open_options();await settle();app._options._select(2);await settle()
 var button=app._options.find_child("HistoricalTimelineButton",true,false)
 check(button!=null,"Timeline is available in settings Gameplay")
 if button!=null:button.pressed.emit()
 await settle()
 var dialog=app.get_node_or_null("HistoricalTimelineWindow")
 check(dialog!=null and dialog.visible,"Timeline opens before a campaign")
 if dialog!=null:
  check(dialog.find_child("CurrentDateMarker",true,false)!=null,"Visible current-date marker")
  check(dialog.find_child("end_1603",true,false)!=null,"Timeline includes24March1603")
  dialog.queue_free()
 await settle();app._options._back();await settle()
 var entry: Dictionary=app.scenarios[0]
 app.campaign_options={"world_events":"historical","formables":"plausible"}
 check(app.start_campaign(entry,"JASH"),"Historical campaign starts")
 app._pause_clock();app._resume_after_event=false
 app._pending_button.hide()
 app._defer_next_event()
 for i in 12:
  await settle()
  if is_instance_valid(app.event_dialog) and app.state.events.size()>0 and app.state.events[0].get("timeline_id","")=="nanboku_aftermath":break
  if not is_instance_valid(app.event_dialog):
   app._reopen_event()
   continue
  if is_instance_valid(app.event_dialog):
   var kind: String=app.state.events[0].get("type","")
   app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
 await settle()
 var opened=is_instance_valid(app.event_dialog) and app.event_dialog.find_child("TimelineEventArt",true,false)!=null
 if not opened:print("Pending event fixture: ",app.state.events," current dialog:",app.event_dialog)
 check(opened,"Actual opening event uses its dedicated new painting")
 if opened:
  check(app.event_dialog.find_child("WorldEventPainting",true,false)!=null,"World Event keeps decorated frame")
  check(app.event_dialog.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"White event tooltips")
  await shot("v295_opening_event")
 var saved: Dictionary=Native.invoke("save")
 check(saved.state.japan_history.records.nanboku_aftermath.status=="occurred","Opening receipt stored")
 check(app.state.events[0].description.find("Ashikaga Yoshimitsu")==-1,"No obsolete hardcoded historical ruler")
 if is_instance_valid(app.event_dialog):app._event_answer(-1)
 await settle()
 app._open_historical_timeline();await settle()
 dialog=app.get_node_or_null("HistoricalTimelineWindow")
 check(dialog!=null,"In-campaign Timeline opens")
 if dialog!=null:
  check(dialog.find_child("nanboku_aftermath",true,false)!=null,"Timeline shows opening entry")
  check(dialog.find_child("TimelineCurrentDate",true,false).text.contains("1400-01-01"),"Current date shown correctly")
  var bounds:=root.get_stretch_transform()*Rect2(Vector2(dialog.position),Vector2(dialog.size))
  check(Rect2(Vector2.ZERO,Vector2(root.size)).encloses(bounds),"Timeline fits screen")
  await shot("v295_timeline")
  dialog.queue_free()
 await settle()
 var payload:=Native.rules();payload.map_json=FileAccess.get_file_as_string(entry.map);payload.save_json=Native.invoke_raw("save")
 var loaded:=Native.invoke("load",payload)
 check(loaded.get("ok",false),"Historical save loads with event receipts")
 print("v295 GUI ",checks," checks; ",failures," failures")
 app.queue_free();await settle();quit(1 if failures else 0)
