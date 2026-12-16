extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func _initialize() -> void:
 create_timer(55).timeout.connect(func():printerr("GUI watchdog expired");quit(1))
 run.call_deferred()
func check(ok: bool, message: String) -> void:
 checks+=1
 if not ok:failures+=1;printerr("FAIL ",message)
func settle() -> void:
 for i in 16:await process_frame
func capture(name: String) -> void:
 if DisplayServer.get_name()=="headless":return
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/ui_v255/"+name+".png")
func run() -> void:
 DirAccess.make_dir_recursive_absolute("res://reports/ui_v255")
 var marker:=FileAccess.open("res://reports/ui_v255/.gdignore",FileAccess.WRITE);marker.close()
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._show_setup();await settle()
 app.setup_window.hide()
 var entry: Dictionary={"id":"japan_1400","map":"res://data/scenarios/japan_1400/map.json","polygons":"res://data/scenarios/japan_1400/polygons.json","ready":true}
 var payload: Dictionary=app.rule_data.duplicate();payload.map_json=FileAccess.get_file_as_string(entry.map);payload.country="JASH";payload.seed=255
 payload.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
 var response:=Native.invoke("start",payload);check(response.get("ok",false),"Start service-enabled Japan")
 if not response.get("ok",false):printerr(response);quit(1);return
 check(preload("res://ui/flag_art.gd").texture("res://assets/flags/countries/JNIT.svg")!=null and preload("res://ui/flag_art.gd").texture("res://assets/flags/countries/JKUS.svg")!=null,"Both starting origins have loadable original crest assets")
 check(app._open_map(entry,response),"Open actual shared UI");app._pause_clock();await settle()
 for popup: Window in app.get_viewport().get_embedded_subwindows():popup.hide()
 app._open_nation_management("Military");await settle()
 var ronins=app._nation_panel.find_child("Ronins",true,false)
 check(ronins!=null,"Military has Ronins subtab")
 if ronins!=null:
  ronins.get_parent().current_tab=ronins.get_index();await settle()
  check(ronins.get_child_count()>=4,"Company cards are populated")
  await capture("ronin_market")
 var before:=Native.invoke("ronins")
 check(before.get("companies",[]).size()==2,"Opening ronin companies visible")
 if ronins!=null:
  var paid: Button=null
  for node in ronins.find_children("*","Button",true,false):
   if node.text.begins_with("Hire:"):paid=node;break
  check(paid!=null,"Paid ronin hire has an actual action button")
  if paid!=null:
   check(paid.get_theme_color("font_color","TooltipLabel")==Color.WHITE,"Ronin tooltip text is white")
   paid.pressed.emit();await settle()
   var market:=Native.invoke("ronins");var employed:=false
   for row: Dictionary in market.get("companies",[]):employed=employed or row.get("employer","")=="JASH"
   check(employed,"Hire button invokes validated native service contract")
   var mustered:=false
   for army: Dictionary in app.state.get("armies",[]):
    if str(army.get("name","")).ends_with("retainers") and army.get("owner")=="JASH":mustered=army.get("province")==app.state.countries.JASH.capital and army.get("status")=="stationed"
   check(mustered,"Hired company appears stationed at capital in actual UI state")
 app._nation_panel.show_section("Country");await settle()
 var country=app._nation_panel.bodies.Country.get_child(0)
 check(country.find_child("HouseholdActions",true,false)==null,"Duplicate Household actions subtab removed")
 var imperial=country.find_child("ImperialCourt",true,false)
 check(imperial!=null,"Country has Imperial Court")
 if imperial!=null:
  country.current_tab=imperial.get_parent().get_index();await settle();await capture("imperial_court")
 country.current_tab=0;await settle()
 var ruler: Label=country.household_labels.ruler
 check(ruler.get_meta("character_id","")=="yoshimochi","Ruler label retains person identity")
 var click:=InputEventMouseButton.new();click.button_index=MOUSE_BUTTON_RIGHT;click.pressed=true
 ruler.gui_input.emit(click);await settle()
 var card=app.get_node_or_null("CharacterCard")
 check(card!=null,"Right-click opens character card")
 if card!=null:
  check(card.get_meta("person_id","")=="yoshimochi","Card displays selected tracked character")
  await capture("character_card")
 preload("res://ui/character_card.gd").open(app,"yoshimitsu");await settle()
 var count:=0
 for child in app.get_children():
  if child is Window and child.name=="CharacterCard":count+=1
 check(count==1,"Replacing character leaves one card window")
 card=app.get_node_or_null("CharacterCard")
 if card!=null:card.hide()
 country.current_tab=country.get_node("Decisions").get_index();await settle()
 var captions: Array=[]
 for button in country.get_node("Decisions").find_children("*","Button",true,false):captions.append(button.text)
 check("Form Japan" in captions and not "Form Russia" in captions,"Japan formation replaces Russia in actual Decisions UI")
 var government_button:=false
 for caption: String in captions:government_button=government_button or caption.begins_with("Establish ")
 check(not government_button,"Government-form decision buttons removed")
 await capture("decisions")
 app._nation_dialog.hide();await settle()
 var cap: String=app.state.countries.JASH.capital
 app._select_province(cap);app._province_inspector._tabs.current_tab=app._province_inspector.page_body("Details").get_parent().get_index();await settle()
 check(app._province_inspector.find_child("ActiveModifiers",true,false)!=null and app._province_inspector.find_child("ActiveModifiers",true,false).is_visible_in_tree(),"Province Details has visible modifier icons")
 await capture("province_modifiers")
 var strip=country.find_child("ActiveModifiers",true,false)
 check(strip!=null,"Household has national modifier icons")
 check(Native.invoke("imperial_court").get("emperor","")!="","Court tracks its emperor")
 print("PASS ",checks-failures,"/",checks," service UI assertions; failures=",failures)
 app._pause_clock();app.queue_free();await process_frame
 quit(1 if failures else 0)
