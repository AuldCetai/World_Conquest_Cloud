extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool,message: String)->void:
 checks+=1
 if not ok: failures+=1;printerr("FAIL ",message)
 else: print("PASS ",message)
func frames(n: int=8)->void:
 for i in n: await process_frame
func _initialize()->void:
 root.gui_embed_subwindows=true
 root.size=Vector2i(1600,900);root.content_scale_size=root.size
 run.call_deferred()
func shot(file: String)->void:
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/"+file)
func run()->void:
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
 var entry: Dictionary={}
 for item: Dictionary in app.scenarios:
  if item.id=="japan_1400":entry=item
 check(app.start_campaign(entry,"JMNG"),"Expanded campaign starts")
 app._pause_clock();app._resume_after_event=false
 for i in 30:
  await process_frame
  if app.state.get("events",[]).is_empty():break
  if is_instance_valid(app.event_dialog):
   var kind: String=app.state.events[0].get("type","")
   app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
 app._pause_clock()
 var capital: String=app.state.countries.JMNG.capital
 app._select_province(capital);await frames()
 var inspector=app._province_inspector
 inspector._tabs.current_tab=inspector.page_body("Society").get_parent().get_index();await frames()
 check(not inspector._fields.has("urban") and not inspector._fields.has("rural"),"Conflicting settlement census removed from heading")
 var demographics: Dictionary=inspector._last_view.province.demographics
 for key: String in demographics.social_groups:
  var label: Label=inspector._social_rows[key].value
  check(label.text.contains(" | ") and label.text.ends_with("%.1f%%"%float(demographics.social_groups[key])),"Social census counts and pie share agree for "+key)
 check(inspector._charts.social_groups.slices.size()>0,"Social pie remains visible")
 inspector.page_body("Society").get_parent().scroll_vertical=1000;await frames()
 await shot("v283_society_gui.png")
 var input:=Native.rules();input.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign.json")
 input.province="JPN-000632";input.days=1;input.seed=283
 input.sides=[{"units":{"infantry":14,"artillery":2}},{"units":{"infantry":14,"artillery":2},"technologies":["JP_MIL_04","JP_MIL_06"]}]
 var report:=Native.invoke("battle_simulate",input);check(report.get("ok",false),"Shared resolver supplies unequal-width deployment: "+str(report.get("message","")))
 if report.get("ok",false):
  report.units=report.battle.unit_snapshot
  var body: VBoxContainer=app._dialog("Daily battle")
  var battle=preload("res://ui/battle_panel.gd").new();body.add_child(battle);battle.configure(app,input.province,report);battle.set_process(false)
  var original_player: String=app.state.player_tag
  app.state.player_tag="LEFT";battle.board.update_report(app,report);app.state.player_tag=original_player
  app.PopupLayout.show_body(body);await frames()
  check(battle.board.engagement.visible and battle.board.engagement._frontage==11,"Own battle replay accommodates the wider frontage")
  check(battle.board.frontage==11,"Battle screen uses highest frontage")
  check(report.battle.sides[0].front.size()==9 and report.battle.sides[1].front.size()==11,"Narrower side keeps its own frontage")
  check(battle.times.visible and battle.caption.visible,"Daily time icons and caption visible")
  check(battle.landscape_path.contains(str(report.battle.time_of_day).to_lower()),"Painting matches actual daily time draw")
  check(battle.board.hit_boxes.size()>=32,"All deployed regiments retain visual and tooltip cells")
  var bounded:=true
  for hit: Dictionary in battle.board.hit_boxes:
   var rect: Rect2=hit.rect
   if rect.position.x<0 or rect.end.x>battle.board.size.x+1:bounded=false
  check(bounded,"Wider frontage cells stay inside board")
  await shot("v283_battle_gui.png")
  body.get_meta("dialog").queue_free();await frames()
 app._open_mandate();await frames()
 var court=app.get_node_or_null("MandateWindow")
 check(court!=null,"Mandate court opens")
 if court!=null:
  var panel=court.find_child("MandateTitleBanner",true,false)
  check(panel!=null,"Mandate title has centered banner")
  if panel!=null:check(panel.get_child(0).get_theme_color("font_color")==Color.WHITE,"Mandate title uses readable white text")
  var reform=court.find_child("MandateReform1",true,false)
  check(reform!=null and not reform.text.begins_with("1."),"Reform names have no numbering")
  check(court.find_child("ReformConnection2",true,false)!=null,"Reform chain connected visually")
  await shot("v283_mandate_gui.png")
  court.queue_free();await frames()
 var completion: VBoxContainer=app._dialog("Completed reform styling")
 var reform_preview=preload("res://ui/mandate_reforms.gd").new();completion.add_child(reform_preview)
 var mandate: Dictionary=app.state.mandate.duplicate(true);mandate.reforms=2
 reform_preview.configure(app,mandate,completion.get_meta("dialog"),false)
 app.PopupLayout.show_body(completion);await frames()
 var completed=reform_preview.find_child("MandateReform1",true,false)
 check(completed.disabled and completed.tooltip_text.begins_with("Completed.") and completed.has_theme_stylebox_override("disabled"),"Completed reforms have distinct markers, border and active-effect tooltip")
 completion.get_meta("dialog").queue_free();await frames()
 var body: VBoxContainer=app._dialog("Battle history")
 var history=preload("res://ui/war_summary.gd").new();body.add_child(history)
 history.configure(app,{"battle_history":[{"province":capital,"start_day":1,"end_day":7,"attacker_losses":120,"defender_losses":340,"attacker_breakdown":{"JMNG":100,"JASH":20},"defender_breakdown":{"JJOSE":340},"attacker_won":true,"warscore_change":2.2}]})
 app.PopupLayout.show_body(body);await frames()
 var row=history.find_child("BattleHistoryRow",true,false)
 check(row!=null,"War log displays completed battle row")
 if row!=null:
  check(row.get_child(1).tooltip_text.contains("100") and row.get_child(1).tooltip_text.contains("20"),"Attacker tooltip breaks casualties down by tag")
  check(row.get_child(4).get_theme_color("font_color")==Color("#6fd18a"),"Attacker victory warscore shown in green")
 var loser_report: Dictionary={"battle_history":[{"province":capital,"attacker_losses":300,"defender_losses":100,"attacker_won":false,"warscore_change":-2.0}]}
 var second=preload("res://ui/war_summary.gd").new();body.add_child(second);second.configure(app,loser_report)
 var defender_row=second.find_child("BattleHistoryRow",true,false)
 check(defender_row.get_child(4).get_theme_color("font_color")==Color("#f2796e"),"Defender victory warscore shown in red")
 await shot("v283_history_gui.png")
 print("v283 GUI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
