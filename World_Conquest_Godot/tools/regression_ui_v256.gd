extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Locale=preload("res://ui/localization.gd")
var checks:=0
var failures:=0
func _initialize() -> void:
 create_timer(160).timeout.connect(func():printerr("GUI watchdog expired");quit(1))
 run.call_deferred()
func check(ok: bool, message: String) -> void:
 checks+=1
 if not ok:failures+=1;printerr("FAIL ",message)
func settle() -> void:
 for i in 20:await process_frame
func capture(name: String) -> void:
 if DisplayServer.get_name()=="headless":return
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/ui_v256/"+name+".png")
func run() -> void:
 DirAccess.make_dir_recursive_absolute("res://reports/ui_v256")
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._preferences._path="res://reports/ui_v256/preferences_test.cfg"
 app._preferences.apply(app,{"language":"en"},false);await settle()
 check(Locale.language=="en","English is primary/default language")
 Locale.set_language("hu");check(Locale.text("res://assets/ui/terrain/Plains-None.png")=="res://assets/ui/terrain/Plains-None.png","Localization preserves displayed asset paths");Locale.set_language("en")
 var effect_hint:=preload("res://ui/event_effects.gd").tooltip({"effect":{"treasury":25},"chance":{"good_chance_percent":30,"good_effect":{"stability":5},"other_effect":{"stability":-2}}})
 check("+25.00" in effect_hint and "30%" in effect_hint and "-2.00" in effect_hint,"Generic event tooltips include effects and both chance branches")
 check(app.scenarios.size()==(3 if "--regional" in OS.get_cmdline_user_args() else 1),"Branch map-selection policy retained")
 app._open_options();await settle()
 check(app._options.controls.has("language"),"Main-menu options exposes language selector")
 app._options.controls.language.select(1);app._options.controls.language.item_selected.emit(1)
 check(app._options.draft.language=="hu","Hungarian option uses stable locale code")
 app._preferences.apply(app,app._options.draft,false);await settle()
 check(app._title.buttons.NewCampaign.text=="Krónika indítása","Existing title controls translate in place")
 check(app._options.controls.language.get_item_text(1)=="Magyar","Hungarian language is labelled in its own language")
 await capture("hungarian_options")
 app._options._back();await settle()
 app._preferences.apply(app,{"language":"en"},false);await settle()
 check(app._title.buttons.NewCampaign.text=="Begin Chronicle","Switching back restores English without reopening scene")
 var prefs=preload("res://ui/game_preferences.gd").new();prefs.restore("res://reports/ui_v256/prefs.cfg");prefs.values.language="hu";check(prefs.save()==OK,"Locale preference persists to isolated file")
 var loaded=preload("res://ui/game_preferences.gd").new();loaded.restore("res://reports/ui_v256/prefs.cfg");check(loaded.values.language=="hu" and loaded.normalize({"language":"invalid"}).language=="en","Saved locale restores and invalid locale falls back to English")
 app._show_setup();await settle();app.setup_window.hide()
 var maps: Array=["japan_1400"]
 if "--regional" in OS.get_cmdline_user_args():maps=["world_1400","north_america"]
 for map: String in maps:
  var entry: Dictionary={"id":map,"map":"res://data/scenarios/"+map+"/map.json","polygons":"res://data/scenarios/"+map+"/polygons.json","ready":true}
  var raw:=Native.read_json(entry.map);var tag:="JASH";var maximum:=0;var holdings: Dictionary={}
  if map!="japan_1400":
   for province: Dictionary in raw.provinces.values():
    if province.get("habitable",false) and not province.get("water",false) and province.get("owner","Neutral")!="Neutral":holdings[province.owner]=int(holdings.get(province.owner,0))+1
   for id: String in holdings:
    if int(holdings[id])>maximum:tag=id;maximum=int(holdings[id])
  var payload: Dictionary=app.rule_data.duplicate();payload.map_json=FileAccess.get_file_as_string(entry.map);payload.country=tag;payload.seed=256
  payload.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
  var response:=Native.invoke("start",payload);check(response.get("ok",false),"Start actual "+map)
  if not response.get("ok",false):printerr(response);quit(1);return
  check(app._open_map(entry,response),"Open actual map/UI "+map);app._pause_clock();await settle()
  for popup: Window in app.get_viewport().get_embedded_subwindows():popup.hide()
  app._open_nation_management("Country");await settle()
  var country=app._nation_panel.bodies.Country.get_child(0)
  check(country.find_child("ActiveModifiers",true,false)!=null,"National modifier frame available "+map)
  if map!="japan_1400":check(country.get_node_or_null("ImperialCourt")==null,"Japanese imperial court not injected into "+map)
  var persons:=Native.invoke("persons");var ruler: String=persons.household.ruler
  preload("res://ui/character_card.gd").open(app,ruler);await settle()
  var card=app.get_node_or_null("CharacterCard");check(card!=null,"Tracked character card opens "+map)
  var columns=card.find_child("CharacterColumns",true,false)
  check(columns.get_child_count()==4 and columns.get_child(1).name=="Retainers" and columns.get_child(2).name=="Traits","Profile,retainers,traits,modifiers have independent columns "+map)
  var strip=columns.get_child(3).find_child("ActiveModifiers",true,false)
  check(strip is PanelContainer and strip.get_theme_stylebox("panel").border_width_left>0,"Character modifiers are a labelled bordered panel "+map)
  check(card.size.x<=root.size.x and card.size.y<=root.size.y,"Character window stays within viewport "+map)
  await capture(map+"_card_en")
  app._preferences.apply(app,{"language":"hu"},false);await settle()
  check(columns.get_child(1).get_child(0).get_child(0).text=="Kísérők","Open character card translates without changing node IDs "+map)
  check(app._nation_panel.get_tab_title(0)=="Ország","Nation tabs translated "+map)
  await capture(map+"_card_hu")
  app._preferences.apply(app,{"language":"en"},false);await settle()
  check(columns.get_child(1).get_child(0).get_child(0).text=="Retainers","Card language round-trip restores English "+map)
  card.hide();app._nation_dialog.hide();await settle()
  var cap: String=app.state.countries[tag].capital;app._select_province(cap);await settle()
  var province_modifiers=app._province_inspector.find_child("ActiveModifiers",true,false)
  check(province_modifiers is PanelContainer,"Province Details modifier frame connected "+map)
  app._preferences.apply(app,{"language":"hu"},false);await settle()
  var terrain:=-1
  for i in app.mapmode_menu.item_count:
   if app.mapmode_menu.get_item_metadata(i)=="Terrain":terrain=i
  check(terrain>=0,"Mapmode stable metadata available "+map)
  if terrain>=0:
   app.mapmode_menu.item_selected.emit(terrain);await settle()
   check(app.current_map_mode=="Terrain","Translated selector sends English mapmode key "+map)
  app._preferences.apply(app,{"language":"en"},false);await settle()
  await capture(map+"_province_modifiers")
 check(app._realm_text.text("[url=JASH]JASH[/url]").begins_with("[url=JASH]"),"Language presentation preserves BBCode action IDs")
 print("PASS ",checks-failures,"/",checks," v256 UI assertions; failures=",failures)
 app._pause_clock();app.queue_free();await process_frame;quit(1 if failures else 0)
