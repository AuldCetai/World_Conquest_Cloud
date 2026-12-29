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
 check(int(Native.invoke("ping").get("port_revision", -1)) in [285,286,287],"Supported production revision for v285 controls")
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
 app._show_setup();await frames()
 app._open_nation_picker();await frames(15)
 var picker=app._nation_picker_dialog.find_child("NationPicker",true,false)
 check(picker!=null and picker.texture!=null and picker.picks!=null,"Atlas opens from actual nation-selector menu")
 check(not picker.preview_notice.visible,"Unavailable atlas warning absent")
 check(picker.region_selector is OptionButton and picker.region_selector.item_count>3,"Region focus controls share one dropdown")
 check(picker.find_children("Focus_*","Button",true,false).is_empty(),"Individual region buttons removed")
 for mode: String in ["political","terrain","religious","trade"]:
  picker._mode(mode);await frames(2)
  check(picker.texture!=null and not picker.preview_notice.visible,"Atlas mode available: "+mode)
 var japan:=1
 for i in picker.region_selector.item_count:
  if picker.region_selector.get_item_text(i)=="Japan":japan=i;break
 picker.region_selector.select(japan);picker.region_selector.item_selected.emit(japan);await frames()
 check(picker.zoom>1,"Region dropdown focuses Japan")
 check(picker.select_nation("JASH"),"Current nation remains selectable through atlas")
 picker._mode("political");await frames()
 await shot("v285_nation_atlas_gui.png")
 app._close_nation_picker();app.setup_window.hide();app.setup_window.queue_free();app.setup_window=null;await frames()
 var entry: Dictionary={}
 for item: Dictionary in app.scenarios:
  if item.id=="japan_1400":entry=item
 check(app.start_campaign(entry,"JASH"),"Campaign starts after atlas inspection")
 app._pause_clock();app._resume_after_event=false
 for i in 30:
  await process_frame
  if app.state.get("events",[]).is_empty():break
  if is_instance_valid(app.event_dialog):
   var kind: String=app.state.events[0].get("type","")
   app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
 app._pause_clock()
 var capital: String=app.state.countries.JASH.capital
 var body: VBoxContainer=app._dialog("War log")
 var panel=preload("res://ui/war_summary.gd").new();body.add_child(panel)
 panel.configure(app,{"declaration":{"cb":"Conquest","attacker":"JASH","defender":"JMNG"},"battle_history":[{"province":capital,"start_day":1,"end_day":7,"attacker_tag":"JASH","defender_tag":"JMNG","attacker_losses":120,"defender_losses":340,"attacker_breakdown":{"JASH":100,"JJOS":20},"defender_breakdown":{"JMNG":340},"attacker_won":true,"warscore_change":2.2},{"province":capital,"start_day":9,"end_day":9,"attacker_losses":30,"defender_losses":10,"attacker_breakdown":{"JJOS":30},"defender_breakdown":{"JMNG":10},"attacker_won":false,"warscore_change":-1.}]})
 app.PopupLayout.show_body(body);await frames()
 var rows: Array=[]
 for child: Node in panel.get_children():
  if str(child.name).begins_with("BattleHistoryRow"):rows.append(child)
 check(rows.size()==2,"Every battle occupies a separate line")
 if rows.size()!=2:quit(1);return
 var header=panel.get_node("BattleHistoryHeader")
 for row: HBoxContainer in rows:
  check(row.get_child_count()==8,"Battle row has requested eight columns")
  check(row.get_child(2) is Button and row.get_child(6) is Button,"Attacker and defender flags present")
  for i in 8:check(absf(row.get_child(i).get_global_rect().position.x-header.get_child(i).get_global_rect().position.x)<1.1,"Battle column aligned: "+str(i))
 check(rows[1].get_node("Duration").text=="7" and rows[0].get_node("Duration").text=="1","Inclusive calendar duration handles multi-day and one-day battles")
 check(rows[1].get_node("AttackerLosses").tooltip_text.contains("100") and rows[1].get_node("AttackerLosses").tooltip_text.contains("20"),"Attacker tooltip includes all participating losses")
 check(rows[1].get_node("DefenderFlag").tooltip_text.contains("340"),"Defender flag tooltip includes casualty breakdown")
 check(rows[0].get_node("AttackerFlag").icon!=null,"Older histories derive side flag from casualty participants")
 check(rows[1].get_node("Warscore").get_theme_color("font_color")==Color("#6fd18a") and rows[0].get_node("Warscore").get_theme_color("font_color")==Color("#f2796e"),"Warscore retains green attacker/red defender victory colours")
 await shot("v285_war_log_gui.png")
 body.get_meta("dialog").queue_free();await frames()
 var event:=AcceptDialog.new();app.add_child(event)
 preload("res://ui/japan_event_panel.gd").populate(app,event,{"type":"jp_choice","title":"A gathering storm","heading":"World Event","category":"historical","description":"The realm faces uncertain times. Decide which objective your household will pursue as the balance of power changes.","options":[{"label":"Strengthen the realm","enabled":true,"effects":[{"text_en":"Gain 5 prestige","tone":"positive"}]},{"label":"Prepare the levies","enabled":true,"effects":[{"text_en":"Gain 200 manpower","tone":"positive"}]}]})
 await frames(15)
 var art: TextureRect=event.find_child("EventArt",true,false)
 var objective: VBoxContainer=event.find_child("EventObjective",true,false)
 check(art!=null and objective!=null and objective.get_global_rect().position.y>=art.get_global_rect().end.y,"Event objective below wide image")
 check(art.size.x>art.size.y*2.,"Event artwork is wide")
 var left:=art.get_global_rect().position.x
 var right:=float(event.size.x)-art.get_global_rect().end.x
 check(absf(left-right)<2.,"Image has equal left and right window insets")
 check(event.find_child("Postpone",true,false)==null,"Event top exit button removed")
 check(event.find_child("EventClock",true,false)==null,"Event speed bar removed")
 check(event.find_child("EventOrnament",true,false)!=null,"World event has decorative border")
 check(event.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"Event tooltips remain white")
 check(event.find_child("Choice0",true,false)!=null and event.find_child("Choice1",true,false)!=null,"Both event choices remain available")
 check(event.size.x<=root.size.x and event.size.y<=root.size.y,"Event stays within viewport")
 await shot("v285_event_gui.png")
 event.queue_free();await frames()
 print("v285 GUI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
