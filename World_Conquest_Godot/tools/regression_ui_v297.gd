extends "res://tools/regression_frontier.gd"
var app: Control
func screenshot(file: String) -> void:
 await RenderingServer.frame_post_draw
 check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func close_dialogs() -> void:
 for child: Node in app.get_children():
  if child is AcceptDialog and child!=app.setup_window:child.hide();child.queue_free()
 await settle()
func run() -> void:
 root.set_disable_input(true);root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
 app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._show_setup(app.scenarios[0].map);await settle()
 var ironman=app.setup_window.find_child("IronmanSelector",true,false)
 check(ironman!=null,"Ironman checkbox in nation selection")
 if ironman!=null:ironman.button_pressed=true
 check(app.campaign_options.get("ironman",false),"Checkbox updates pending campaign rule")
 app._choose_setup_tag("JASH");await settle()
 check(app._setup_identity.text.contains("Starter idea: Stewards"),"Starter idea shown in main menu")
 var content=preload("res://ui/nation_content.gd")
 var generic:Dictionary={"tag":"test","capital":"x","primary_culture":"Unknown"}
 var uncovered:Dictionary={"provinces":{"x":{"region":"Uncovered"}}}
 check(content.features(uncovered,generic).is_empty(),"Shared starter idea is not labelled unique national content")
 check(content.marker(uncovered,generic).contains("Random"),"Unsupported region retains Random fallback marker")
 app.setup_window.hide()
 var directory:="C:/Riski/.tools/v297_saves_"+str(Time.get_ticks_usec());app._files.folder=directory
 check(app.start_campaign(app.scenarios[0],"JASH"),"Ironman campaign starts")
 app._pause_clock();app._resume_after_event=false
 check(app._ironman() and app._game_actions.is_item_disabled(8) and app._game_actions.is_item_disabled(3),"Developer/editor entries disabled")
 var raw:=Native.invoke_raw("save")
 check(app._files.write(directory.path_join("extra.wcport"),raw)==OK,"Manual save redirects to Ironman slot")
 check(app._files.autosave(raw)==OK,"Autosave overwrites Ironman slot")
 var count:=0
 for file: String in DirAccess.get_files_at(directory):
  if file.ends_with(".wcport"):count+=1
 check(count==1 and not FileAccess.file_exists(directory.path_join("extra.wcport")),"Exactly one campaign save exists")
 app._open_nation_management("Finance");await settle()
 var finance=app._nation_panel.find_child("FinanceTabs",true,false)
 check(finance!=null and finance.get_child_count()==3,"Finance has Budget, Trade Routes and Loans")
 if finance!=null:
  check(finance.get_tab_title(1)=="Trade Routes" and finance.get_tab_title(2)=="Loans","Finance subtab names")
  finance.current_tab=1;await settle()
  check(finance.find_child("TradeLedger",true,false)!=null,"Existing live trade ledger preserved")
  await screenshot("v297_finance")
 await close_dialogs()
 var capital:=str(app.state.countries[app.state.player_tag].capital)
 app._select_province(capital);await settle()
 var inspector=app._province_inspector
 check(inspector._population_jump.tooltip_text.contains("Elite:"),"Population button includes Elite census")
 check(not inspector._population_jump.tooltip_text.contains("Nomads:"),"Zero Nomads omitted")
 check(not inspector._fields.population.is_visible_in_tree(),"Duplicate Society population row hidden")
 inspector._tabs.current_tab=2;await settle()
 check(inspector._employment.text.contains("Elite:") and inspector._employment.text.contains("Urban:") and inspector._employment.text.contains("Rural:"),"Employment / total jobs shown for all settled classes")
 await screenshot("v297_population")
 inspector._tabs.current_tab=3;await settle()
 var focus=inspector.find_child("DevelopmentFocus",true,false)
 check(focus!=null and focus.get_child_count()==3,"Three development focus tiles")
 if focus!=null:
  check(focus.get_child(0).button_pressed and focus.get_child(0).tooltip_text.contains("per month"),"Active focus and growth projection")
  focus.get_child(1).pressed.emit();await settle()
  check(Native.invoke("inspect",{"province":capital}).province.development_focus=="Commerce","Focus tile changes actual province focus")
 inspector._tabs.current_tab=4;app._render_inspection(capital);await settle()
 check(not app.recruitment_text.visible,"Recruitment soldier/open-slot text removed")
 check(not app._province_roster._orders.visible,"Duplicate National Queue button removed")
 var own:Dictionary={}
 for a:Dictionary in app.state.armies:
  if a.owner==app.state.player_tag:own=a;break
 app._select_army(str(own.id),false);await settle()
 var impress=app._army_inspector.find_child("ImpressPeasants",true,false)
 check(impress!=null and impress.icon!=null and impress.visible,"Impress peasants icon restored")
 app._open_nation_management("Military");await settle()
 var supply=app._nation_panel.find_child("Army Supplies",true,false)
 check(supply!=null,"Military Army Supplies subtab")
 if supply!=null:
  supply.get_parent().current_tab=supply.get_index();await settle();await screenshot("v297_supplies")
 await close_dialogs()
 app._open_nation_management("Country");await settle()
 var ideas=app._nation_panel.find_child("National Ideas",true,false)
 check(ideas!=null,"Country National Ideas subtab")
 if ideas!=null:
  ideas.get_parent().current_tab=ideas.get_index();await settle()
  var fixture:=Native.invoke("national_ideas");fixture.model.offers=[]
  for i in [0,4,8]:fixture.model.offers.append(fixture.catalog.ideas[i].id)
  for child in ideas.get_children():ideas.remove_child(child);child.queue_free()
  ideas.show_data(fixture);await settle()
  var painted:=0
  for node in ideas.find_children("*","TextureRect",true,false):
   if node.texture!=null:painted+=1
  check(painted==3,"Three illustrated idea cards render (isolated offer fixture)")
  await screenshot("v297_idea_cards")
 await close_dialogs()
 var goal:=""
 for id:String in app.map_catalog.provinces:
  if app.map_catalog.provinces[id].get("owner","")=="JHOS":goal=id;break
 var war:=Native.invoke("declare_war",{"country":"JHOS","casus_belli":"no_cb","goal":["province",goal]})
 check(war.get("ok",false),"War fixture starts through normal declaration")
 app._render_state(Native.invoke("snapshot"))
 app._open_peace("JHOS");await settle()
 var peace=app._peace_dialog.find_child("PeaceOfferBuilder",true,false) if is_instance_valid(app._peace_dialog) else null
 check(peace!=null,"Peace editor opens")
 if peace!=null:
  var sections:=0
  for button: Button in peace.find_children("*","Button",true,false):
   if button.toggle_mode:sections+=1
  check(sections>=10,"Peace demands organized into collapsible lists")
  await screenshot("v297_peace")
 await close_dialogs()
 var save_json:=Native.invoke_raw("save");var payload:=Native.rules();payload.map_json=FileAccess.get_file_as_string(app.current_scenario.map);payload.save_json=save_json
 check(Native.invoke("load",payload).get("ok",false),"New native models save/load in expanded live campaign")
 # Visual adapter comparison only: restore the authored resource, then the new deposit.
 var visual:Dictionary=app.state.duplicate(true)
 visual.visibility["JPN-000266"]=2
 var after:Dictionary=visual.resource_overrides.duplicate()
 visual.resource_overrides={}
 app.world_map.apply_state(visual);app._choose_map_mode("Trade goods");app.world_map.focus_province("JPN-000266",12.0);await settle()
 check(app.world_map.data.provinces["JPN-000266"].resource!="saltpeter","Resource adapter restores authored good when override is absent")
 await screenshot("v297_saltpeter_before")
 visual.resource_overrides=after;app.world_map.apply_state(visual);await settle()
 check(app.world_map.data.provinces["JPN-000266"].resource=="saltpeter","Resource adapter reapplies Saltpeter without reloading geometry")
 var correct_marker:=false
 for record:Dictionary in app.world_map.overlay_layer.goods_records:
  if record.province=="JPN-000266":correct_marker=record.good=="saltpeter"
 check(correct_marker,"Trade goods marker cache follows resource override")
 await screenshot("v297_saltpeter_after")
 print("v297 GUI ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
