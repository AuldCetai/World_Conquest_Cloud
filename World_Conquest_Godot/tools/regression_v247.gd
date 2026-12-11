extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var checks:=0
var failures: Array=[]
func _initialize() -> void: call_deferred("verify")
func check(value: bool,message: String) -> void:
	checks+=1
	if not value: failures.append(message);printerr("FAIL ",message)
func settle() -> void:
	for i in 8: await process_frame
func buttons(node: Node,title: String) -> Array:
	var result: Array=[]
	if node is Button and node.text==title:result.append(node)
	for child: Node in node.get_children():result.append_array(buttons(child,title))
	return result
func capture(title: String) -> void:
	if "--capture" not in OS.get_cmdline_user_args():return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v247_"+title+".png")
func verify() -> void:
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(Native.invoke("ping").port_revision==247,"v247 native DLL")
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	check(app.state.get("player_tag")=="JASH","Japan setup starts actual campaign")
	for i in 5:
		if app.state.get("events",[]).is_empty():break
		app._event_answer(0);await settle()
	app._open_nation_management("Country");await settle()
	var tabs: TabContainer=app._nation_panel.bodies.Country.get_child(0)
	check(tabs.get_child_count()==5,"Country has Household Values Laws Court Dynasties")
	tabs.current_tab=3;await settle()
	var roster: Tree=app.find_child("CourtRoster",true,false)
	check(roster!=null and roster.get_root().get_child_count()>=4,"Court shows actual household and advisors")
	var first: TreeItem=roster.get_root().get_first_child()
	check(first.get_text(6)=="Hidden","default mortality hidden")
	check(not first.get_text(1).is_empty() and int(first.get_text(2)) in range(7),"age and ADM displayed")
	check(roster.get_theme_color("font_color","TooltipLabel")==Color.WHITE,"Court tooltip remains white")
	var identity: int=first.get_instance_id()
	var court=roster.get_parent();court.refresh();await settle()
	check(roster.get_root().get_first_child().get_instance_id()==identity,"Court refresh retains row identity")
	await app.advance(1);await settle()
	check(roster.get_root().get_first_child().get_instance_id()==identity and court.stamp.begins_with(str(app.state.day)),"day advance updates visible Court without replacing rows")
	check(app._classic_theme().get_color("font_color","TooltipLabel")==Color.WHITE and preload("res://ui/campaign_style.gd").parchment_theme().get_color("font_color","TooltipLabel")==Color.WHITE,"both supported tooltip themes remain white")
	await capture("japan_court")
	var prior: int=Native.invoke("persons").persons.size()
	buttons(tabs,"Hire advisor")[0].pressed.emit();await settle()
	check(Native.invoke("persons").persons.size()==prior+1,"Hire advisor button creates native person")
	app._open_developer();await settle()
	var toggle: CheckButton=app.find_child("show_person_chances",true,false)
	check(toggle!=null,"separate mortality developer toggle exists")
	toggle.button_pressed=true;await settle()
	check(app.state.developer.show_person_chances,"mortality toggle updates campaign")
	app._nation_panel.show_section("Country");await settle()
	tabs=app._nation_panel.bodies.Country.get_child(0);tabs.current_tab=3;await settle()
	roster=app.find_child("CourtRoster",true,false)
	check(roster.get_root().get_first_child().get_text(6).ends_with("%"),"enabled mortality percentage displayed")
	var info: CheckButton=app.find_child("reveal_information",true,false);info.button_pressed=true;await settle()
	check(app.state.developer.reveal_information and not app.state.developer.get("reveal_map",false),"information toggle is independent of fog reveal")
	for dialog: Node in root.get_children():
		if dialog is Window and dialog!=root:dialog.hide()
	var payload:=Native.rules();payload.map_json=FileAccess.get_file_as_string("res://data/scenarios/world_1400/map.json");payload.save_json=FileAccess.get_file_as_string("res://reports/v247_people_fixture.wcport")
	var loaded:=Native.invoke("load",payload)
	check(loaded.get("ok",false),"World person fixture loads from exact save JSON")
	if not loaded.get("ok",false):printerr(loaded);quit(1);return
	app._nation_dialog.queue_free();await settle()
	app._load_saved("res://reports/v247_people_fixture.wcport");await settle()
	app._open_nation_management("Country");await settle()
	tabs=app._nation_panel.bodies.Country.get_child(0);tabs.current_tab=4;await settle()
	buttons(tabs,"Open dynasty")[0].pressed.emit();await settle()
	var graph: Control=app.find_child("FamilyGraph",true,false)
	check(graph!=null and graph.boxes.size()>=5,"separate Lancaster dynasty window contains family cards")
	var parent:=false;var spouse:=false
	for edge: Dictionary in graph.edges:
		parent=parent or edge.kind=="parent";spouse=spouse or edge.kind=="spouse"
	check(parent and spouse,"family window draws ancestry and marriage links")
	check(graph.persons.has("philippa_lancaster") and graph.persons.has("henry_iv"),"cross-country Lancaster family shared")
	check(graph.get_theme_color("font_color","TooltipLabel")==Color.WHITE,"family tooltips white")
	await capture("lancaster_family")
	print("PASS " if failures.is_empty() else "FAIL ",checks," focused v247 native UI checks; ",failures)
	quit(0 if failures.is_empty() else 1)
