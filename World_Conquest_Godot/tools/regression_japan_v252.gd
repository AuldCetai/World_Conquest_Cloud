extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func _initialize() -> void: run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok: failures+=1;printerr("FAIL ",message)
func settle() -> void:
	for i in 12: await process_frame
func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/japan_v252/"+name+".png")
func run() -> void:
	DirAccess.make_dir_recursive_absolute("res://reports/japan_v252")
	root.size=Vector2i(1540,990)
	var simulator=preload("res://ui/battle_simulator.gd").new();root.add_child(simulator);await settle()
	simulator.simulate();await settle()
	check(simulator.last_result.get("ok",false),"Standalone simulator UI runs real combat")
	check(simulator.last_result.get("model","")=="japan_phases","Current native battle model")
	await capture("battle_simulator")
	check(not Native.invoke("snapshot").get("ok",false),"Standalone test never creates a campaign")
	simulator.queue_free();await settle()
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(app.scenarios.size()==1 and app.scenarios[0].id=="japan_1400","Only Japan playable")
	app._show_setup();await settle()
	check(not app.scenario_menu.visible,"No map selector in setup")
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 18:
		if app.state.events.is_empty():break
		if is_instance_valid(app.event_dialog):app._event_answer(0)
		else:app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	app._pause_clock()
	check(app.state.get("id","")=="japan_1400","Japan campaign starts")
	check(Native.invoke("ping").get("port_revision",0)==252,"v252 DLL")
	var capital: String=app.state.countries.JASH.capital
	app._select_province(capital)
	app._province_inspector._tabs.current_tab=1;await settle()
	check(app._province_inspector._preview.visible,"Province art visible on Buildings")
	for icon: Control in app._province_inspector._environment_icons.values():check(icon.is_visible_in_tree(),"Environment icon visible on Buildings")
	var market=app.find_child("Build_Market",true,false)
	check(market!=null,"Building tiles retained")
	check(not app.find_child("Build_Gunsmith",true,false).visible,"Actual technology-locked Gunsmith hidden")
	check(not app.find_child("Build_Harbor",true,false).visible,"Actual inland Harbor hidden")
	var resources=preload("res://ui/building_button.gd").new();root.add_child(resources)
	resources.update_availability({"eligible":true,"can_build":false,"availability":"resources"},true)
	check(resources.visible and resources.disabled and resources._resource_shortage,"Resource shortage gets red overlay")
	resources.update_availability({"eligible":false,"can_build":false,"availability":"technology"},true)
	check(not resources.visible,"Technology-locked tile hidden")
	resources.queue_free()
	app._filter_buildings("trade");check(not app.find_child("Build_Farm",true,false).visible,"Category and eligibility filters compose")
	app._filter_buildings("all")
	check(not app._mine_sites._show.visible or not app._mine_sites._show.disabled,"No unavailable Show mine button")
	check(app._road_builder.visible and app._road_builder.buttons.size()==2,"Sidebar road grade controls")
	check(app._road_builder.buttons[0].icon!=null,"Road icon rendered")
	check("cannot be removed" in app._road_builder.heading.tooltip_text,"Road effects/removal rule tooltip")
	app._map_context(capital,false,capital);await settle()
	check(not is_instance_valid(app._road_menu),"Road click does not open purchase popup")
	app._choose_map_mode("Roads");await settle()
	check(app.world_map.political_layer.mode=="Roads","Roads mapmode")
	await capture("roads_sidebar")
	var academy=app.find_child("Build_Academy",true,false)
	check(academy.visible and academy.disabled and academy._resource_shortage,"Actual unaffordable Academy is red and disabled")
	app._province_inspector.page_body("Buildings").get_parent().scroll_vertical=500
	await capture("buildings_resource_shortage")
	app._choose_map_mode("Provinces");app.world_map.focus_province(capital,8.0);await settle()
	# Exact same new scene/camera with original v250 alpha for a controlled comparison.
	for id: String in app.world_map.political_layer.province_meshes:
		var item: MeshInstance2D=app.world_map.political_layer.province_meshes[id]
		item.modulate.a=.11 if app.world_map.data.owner(id)=="Neutral" else .38
	await capture("provinces_before")
	app.world_map.political_layer.refresh();await settle();await capture("provinces_after")
	check(is_equal_approx(app.world_map.political_layer.province_meshes[capital].modulate.a,.72),"Stronger province ownership tint")
	app._open_nation_management("Country");await settle()
	var dimensions: Vector2i=app._nation_dialog.size
	var country=app._nation_panel.bodies.Country.get_child(0)
	check(country.is_tab_hidden(1),"Values tab hidden")
	for section: String in ["Society","Finance","Military","Technology","Diplomacy","Estates","Country"]:
		app._open_nation_management(section);await settle()
		check(app._nation_dialog.size==dimensions,"Stable Nation Management size: "+section)
	var society=app._nation_panel.bodies.Society.get_child(0)
	check(society.get_tab_count()==1 and society.get_tab_title(0)=="Religions","Cultures subtab removed")
	await capture("nation_management")
	app.queue_free();await settle()
	var editor=load("res://editor/MapEditor.tscn").instantiate();root.add_child(editor);await settle()
	check(editor.open_scenario("res://data/scenarios/japan_1400/map.json","res://data/scenarios/japan_1400/polygons.json"),"Editor opens Japan")
	editor.select_province(capital);await settle()
	var original: Dictionary=editor.document.provinces[capital].duplicate(true)
	var before: Dictionary=editor.starting_population(original)
	check(before.urban==editor.population_fields.urban.value,"Editor starting urban counter")
	check(editor.apply_changes(capital,{"urban":1234,"rural":24000,"road_upgrade":1}).is_empty(),"Editor edits population/roads")
	check(editor.document.provinces[capital].urban==1234,"Population edits retained")
	editor.undo();check(editor.document.provinces[capital]==original,"Population undo restores authored state")
	editor.redo();check(editor.document.provinces[capital].rural==24000,"Population redo")
	check(not editor.apply_changes(capital,{"urban":-1}).is_empty(),"Reject negative population")
	check(not editor.apply_changes(capital,{"road_upgrade":3}).is_empty(),"Reject invalid road grade")
	check(editor.get_configuration().provinces[capital].urban==1234,"Population serialized into private configuration")
	editor.find_child("InspectorTabs",true,false).current_tab=1;await settle()
	await capture("editor_population")
	editor.queue_free();await settle()
	print("JAPAN V252 UI ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
