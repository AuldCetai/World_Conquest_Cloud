extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures: Array = []
var app: Control
func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value: failures.append(message); printerr("FAIL ", message)
func settle() -> void:
	for i in range(5): await process_frame
func capture(name: String) -> void:
	if "--capture" not in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v244_" + ("world_" if "--world" in OS.get_cmdline_user_args() else "japan_") + name + ".png")
func buttons(node: Node, title: String) -> Array:
	var rows: Array = []
	if node is Button and node.text == title: rows.append(node)
	for child: Node in node.get_children(): rows.append_array(buttons(child, title))
	return rows
func verify() -> void:
	app = load("res://ui/Main.tscn").instantiate(); root.add_child(app); await settle()
	if not app.has_method("start_campaign"): check(false, "main parses"); quit(1); return
	check(Native.invoke("ping").port_revision >= 244, "new native library loaded")
	check(not app.toolbar.visible and app.toolbar.get_parent() == app, "old top bar removed from layout")
	check(app.date_label.get_parent() == app.speed.get_parent(), "date moved beside game speed")
	check(is_instance_valid(app.prestige_label) and is_instance_valid(app.infamy_label), "new HUD resources exist")
	check(app._world_preload == null and app.world_map.data == null, "setup does not eagerly load a live map")
	app._show_setup(); await settle()
	check(buttons(app.setup_window, "Other nations").size() == 1, "Other nations opens setup picker")
	check(app.country_menu.item_count > 0 and app.country_menu.item_count <= 8, "recommended nations have a compact shortlist")
	var scenario_id := "world_1400" if "--world" in OS.get_cmdline_user_args() else "japan_1400"
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id == scenario_id:
			app.scenario_menu.select(i); app._setup_map_selected(i)
	var entry: Dictionary = app.scenario_menu.get_item_metadata(app.scenario_menu.selected)
	var tag := "SWED" if scenario_id == "world_1400" else "JASH"
	app._choose_setup_tag(tag)
	buttons(app.setup_window, "Other nations")[0].pressed.emit(); await settle()
	var picker: Control = app.find_child("NationSelectionMap",true,false).get_parent()
	var body: VBoxContainer = picker.get_parent()
	check(picker.picks != null and picker.texture != null and picker.map != null, "pregenerated image and CPU picking raster load")
	check(picker.texture.get_width() <= 1280 and picker.texture.get_height() <= 720, "preview image stays within its fixed budget")
	var capital: String = app._setup_catalog.countries[tag].capital
	var p: Dictionary = app._setup_catalog.provinces[capital]
	var uv := Vector2(float(p.x) / app._setup_catalog.width, float(p.y) / app._setup_catalog.height)
	check(picker.choose_at(picker.map_rect().position + uv * picker.map_rect().size) == tag, "clicking capital on the baked map selects its owning nation")
	for mode: String in ["political", "terrain", "religious", "trade"]:
		picker._mode(mode); await settle()
		check(picker.texture != null and picker.selected == tag, mode + " preview preserves selection")
	check(app.world_map.data == null and app._world_preload == null, "preview mode changes never instantiate the campaign map")
	await capture("nation_picker")
	picker.nation_chosen.emit(tag); await settle()
	check(app.state.get("player_tag", "") == tag and not app.setup_window.visible, "nation picker confirmation closes setup and starts selected campaign"); await settle()
	app.world_map.focus_province(str(app.state.countries[tag].capital), 4)
	check(app.prestige_label.text.contains("Prestige") and app.infamy_label.text.contains("Infamy"), "HUD displays current resource values")
	check(app.date_label.get_rect().end.x <= app.speed.position.x + 2, "date sits immediately before speed controls")
	check(app.speed.global_position.x + app.speed.size.x <= app.size.x + 1, "expanded HUD fits window width")
	check(app.world_map.global_position.y < 85, "removed bar increases map height")
	var inspector = app._province_inspector
	for chart: Control in inspector._charts.values(): check(chart.custom_minimum_size == Vector2(111,111), "sidebar pie reduced by approximately15%")
	inspector._tabs.current_tab = 2; await settle(); await capture("hud_society")
	app._open_nation_management("Estates"); await settle()
	var estates: Control = app._nation_panel.bodies.Estates.get_child(0)
	check(estates is VBoxContainer and estates.find_child("EstateGrid",true,false).columns == 2, "one merged Estates page with two columns")
	check(estates.cards.size() >= 5 and estates.cards.keys()[0] == "estates:crown", "Crown first and basic estates remain available")
	check(buttons(estates,"Call diet").size()==1, "Call diet control")
	var crown: Control = estates.cards["estates:crown"]
	check(not crown.get_child(0).tooltip_text.is_empty(), "estate flavor is attached as a tooltip")
	check(buttons(crown,"Gift").size()==1 and buttons(crown,"Audit").size()==1 and buttons(crown,"Levy").size()==1, "each estate has interactions")
	await capture("estates")
	buttons(estates,"Call diet")[0].pressed.emit(); await settle()
	check(app.state.countries[tag].get("last_diet",-1)==app.state.day, "diet UI applies real native action")
	app._nation_panel.show_section("Society"); await settle()
	var society: TabContainer = app._nation_panel.bodies.Society.get_child(0)
	society.current_tab = 1; await settle()
	var unity: Label = society.find_child("ReligiousUnity",true,false)
	check(unity != null and unity.text.contains("National religion") and unity.text.contains("Heretic tolerance"), "religion page reports faith, unity, authority and tolerances")
	check(buttons(society,"Toleration edict").size()==1, "religious policy control")
	await capture("religion")
	app._nation_dialog.queue_free(); await settle()
	var info: Dictionary = Native.invoke("inspect", {"province":app.selected_province})
	check(info.province.has("weather") and info.province.has("climate") and info.province.has("season"), "inspection receives actual monthly environment")
	app._province_inspector._update_environment_icons(info.province)
	check(inspector._environment_icons.weather.tooltip_text.contains("Production"), "weather tooltip shows actual gameplay effects")
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused v244 UI checks; ", failures)
	quit(0 if failures.is_empty() else 1)
