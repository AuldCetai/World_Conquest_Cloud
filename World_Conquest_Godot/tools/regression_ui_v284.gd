extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool,message: String)->void:
 checks+=1
 if not ok:failures+=1;printerr("FAIL ",message)
 else:print("PASS ",message)
func frames(n: int=8)->void:
 for i in n:await process_frame
func _initialize()->void:
 root.gui_embed_subwindows=true
 root.size=Vector2i(1600,900);root.content_scale_size=root.size
 run.call_deferred()
func buttons(node: Node)->Array[Button]:
 var found: Array[Button]=[]
 for child: Node in node.get_children():
  if child is Button:found.append(child)
  found.append_array(buttons(child))
 return found
func run()->void:
 check(Native.invoke("ping").get("port_revision")==284,"Production native revision 284")
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
 var entry: Dictionary={}
 for item: Dictionary in app.scenarios:
  if item.id=="japan_1400":entry=item
 check(app.start_campaign(entry,"JASH"),"Japanese clan campaign starts")
 app._pause_clock();app._resume_after_event=false
 for i in 30:
  await process_frame
  if app.state.get("events",[]).is_empty():break
  if is_instance_valid(app.event_dialog):
   var kind: String=app.state.events[0].get("type","")
   app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
 app._pause_clock()
 var actors:=Native.invoke("actors")
 check(actors.decisions.form_japan.visible,"Japanese capital retains disabled Form Japan decision")
 check(not actors.decisions.form_ryukyu.visible and not actors.decisions.form_philippines.visible,"Other region formations hidden in native view")
 var body: VBoxContainer=app._dialog("Regional decisions")
 var decisions=preload("res://ui/decisions_panel.gd").new();body.add_child(decisions);decisions.configure(app)
 app.PopupLayout.show_body(body);await frames()
 var titles: Array[String]=[]
 for button: Button in buttons(decisions):titles.append(button.text)
 check(titles.has(str(actors.decisions.form_japan.name)),"Visible decisions are rendered")
 check(not titles.has(str(actors.decisions.form_ryukyu.name)) and not titles.has(str(actors.decisions.form_philippines.name)),"Out-of-region decisions have no rows")
 var context: String=decisions._context()
 var capital: String=app.state.countries.JASH.capital
 app.state.countries.JASH.capital="other-capital"
 check(decisions._context()!=context,"Paused same-day capital relocation invalidates decision context")
 app.state.countries.JASH.capital=capital
 body.get_meta("dialog").queue_free();await frames()
 body=app._dialog("Government reforms")
 var reforms=preload("res://ui/government_panel.gd").new();body.add_child(reforms);reforms.configure(app)
 app.PopupLayout.show_body(body);await frames()
 var clan: Button=reforms.find_child("japanese_clans",true,false)
 check(clan!=null and clan.disabled and clan.text.contains("unchangeable"),"Enacted Japanese clans visibly unchangeable")
 check(clan.tooltip_text.to_lower().contains("cannot be replaced"),"Immutable reform tooltip explains direct replacement rule")
 var options: Dictionary=Native.invoke("reform_options").get("options",{})
 for id: String in options:
  if int(options[id].tier)==1:
   check(str(options[id].reason).contains("unchangeable"),"Tier-one alternative blocked: "+id)
 check(not str(actors.decisions.government_council_republic.reason).contains("unchangeable"),"Government form changes remain possible with normal requirements")
 body.get_meta("dialog").queue_free();await frames()
 app._open_imperial_court();await frames()
 var imperial=app.get_node("ImperialCourtWindow").get_node("ImperialCourt")
 var data:=Native.invoke("imperial_court")
 var leader: Button=imperial.find_child("ShogunPerson",true,false)
 check(leader.text==str(data.shogun_name) and leader.get_meta("character_id")==str(data.shogun_person),"Shogun shows linked current person, not nation")
 leader.pressed.emit();await frames()
 check(app.get_node_or_null("CharacterCard")!=null,"Clicking shogun opens character card")
 if app.get_node_or_null("CharacterCard")!=null:app.get_node("CharacterCard").queue_free()
 await frames()

 var banner=imperial.find_child("ShogunateBanner",true,false)
 var flag: Button=banner.find_child("ShogunateHolderFlag",true,false)
 check(flag!=null and flag.icon!=null and flag.tooltip_text.contains("Right-click: diplomacy"),"Title holder banner has interactive flag")
 for action: String in ["Audience","Petition","DeposeEmperor"]:
  var button: Button=imperial.find_child(action,true,false)
  check(button.size.y<=58 and not button.text.contains("gold") and not button.text.contains("prestige"),"Compact court action hides inline costs: "+action)
 check(imperial.get("claimant_label")==null,"Leading claimant section removed")
 var monthly: Label=imperial.find_child("MonthlyCourtSupport",true,false)
 check(monthly.tooltip_text.contains("Monthly support"),"Current court support tooltip wired")
 monthly.update_sources(0.1,{"Gain":0.3,"Loss":-0.2,"Zero":0.})
 var tip: PanelContainer=monthly._make_custom_tooltip("");root.add_child(tip)
 var lines: VBoxContainer=tip.get_child(0)
 check(lines.get_child_count()==3,"Court support tooltip omits inactive sources")
 check(lines.get_child(0).get_theme_color("font_color")==Color.WHITE,"Court tooltip heading white")
 check(lines.get_child(1).get_theme_color("font_color")==Color("#79d88b") and lines.get_child(2).get_theme_color("font_color")==Color("#ef8888"),"Court support gains green, losses red")
 tip.queue_free();imperial.refresh();await frames()
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/v284_imperial_court_gui.png")
 imperial.dialog.hide();await frames()
 app._open_mandate();await frames()
 var court=app.get_node_or_null("MandateWindow")
 check(court!=null,"Mandate court opens with current projection")
 var score: Label=court.find_child("MandateScore",true,false)
 check(score!=null and score.mouse_filter==Control.MOUSE_FILTER_STOP,"Mandate score accepts tooltip hover")
 var projection: Dictionary=Native.invoke("mandate_status").mandate
 check(not projection.breakdown.is_empty(),"Current factors available before first monthly settlement")
 for key: String in projection.breakdown:
  check(score.tooltip_text.contains(key+": "+("%+.2f"%float(projection.breakdown[key]))),"Signed tooltip component: "+key)
 check(score.tooltip_text.contains("per month") and score.tooltip_text.contains("Great Wall"),"Tooltip explains current monthly growth and wall penalties")
 check(score.get_theme_color("font_color")==Color.WHITE,"Mandate score remains white")
 check(app.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"Tooltip text uses white theme colour")
 var panel=score.get_parent()
 var negative: Dictionary=projection.duplicate(true);negative.monthly_gain=-0.25
 panel._update_score(negative)
 check(score.tooltip_text.contains("shrinks by -0.25"),"Negative monthly change described clearly")
 panel._request_refresh();await frames()
 check(score.text.contains("%+.2f"%float(projection.monthly_gain)),"Hover refresh restores current live conditions")
 root.warp_mouse(Vector2i(score.get_global_rect().get_center()));await create_timer(1.0).timeout
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/v284_mandate_tooltip_gui.png")
 var saved:=Native.invoke_raw("save")
 var load_args:=Native.rules();load_args.save_json=saved
 load_args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json")
 load_args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json"
 var restored:=Native.invoke("load",load_args)
 check(restored.get("ok",false),"Existing save format round-trips with clan reform and new derived bonus")
 var clan_country: Dictionary=Native.invoke("country").get("country",{})
 check(clan_country.get("reforms",{}).get("1")=="japanese_clans" and is_equal_approx(float(clan_country.get("law_peasant_levy_cost_multiplier",1)),0.95),"Saved monarchy retains reform, participation and levy discount")
 print("v284 GUI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
