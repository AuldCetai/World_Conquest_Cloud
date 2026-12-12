extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const MapData = preload("res://map/map_data.gd")
const Overlay = preload("res://map/overlay_layer.gd")
var checks := 0
var failures: Array = []
var app: Control

func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func capture(name: String) -> void:
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v240_" + name + ".png")

func close_nation() -> void:
	if is_instance_valid(app._nation_dialog): app._nation_dialog.confirmed.emit()
	await process_frame

func verify() -> void:
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	if not app.has_method("start_campaign"):
		check(false, "main script loads"); quit(1); return
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	check(app.start_campaign(scenario, "JASH"), "campaign starts")
	await process_frame
	await process_frame
	var map = app.world_map
	var overlay = map.overlay_layer
	check(map.minimum_zoom == 1 and map.maximum_zoom == 24, "Japan zooms up to 24x")
	map.zoom_at(map.size / 2, 100000)
	check(map.zoom == 24, "wheel upper clamp")
	map.zoom_at(map.size / 2, .000001)
	check(is_equal_approx(map.zoom, map._zoom_floor()), "wheel lower clamp")
	var cap: String = app.state.countries.JASH.capital
	map.focus_province(cap, 50)
	check(map.zoom == 24, "focus upper clamp")
	map.fit_map()
	check(map.zoom >= map._zoom_floor(), "fit respects lower limit")
	check(not app._campaign_tabs.tabs_visible and app._campaign_tabs.get_tab_count() == 1, "separate location button and outer recruitment/log tabs removed")
	var panel = app._province_inspector
	check(panel._tabs.get_tab_count() == 5 and panel.page_body("Recruitment").is_ancestor_of(app.army_menu), "Recruitment is a province detail tab")
	var widths := 0.0
	for index in range(5): widths += panel._tabs.get_tab_bar().get_tab_rect(index).size.x
	check(widths <= panel._tabs.get_tab_bar().size.x, "five province tabs fit")
	check(not app.toolbar.get_children().any(func(node): return node is Button and node.text in ["Society", "Finance", "Military", "Technology"]), "management buttons removed from main toolbar")
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT; click.pressed = true
	app.country_flag.gui_input.emit(click)
	await process_frame
	check(is_instance_valid(app._nation_dialog) and app._nation_dialog.visible, "flag opens Nation Management")
	check(app._nation_panel.get_tab_count() == 6, "management has six requested pages")
	app._advancing = true
	app._open_nation_management("Military")
	check(app._nation_panel.bodies.Military.get_child_count() == 0, "uncached management page waits for background day")
	app._open_nation_management("Finance")
	app._advancing = false
	app.day_advanced.emit()
	await process_frame
	check(app._nation_panel.bodies.Military.get_child_count() == 0 and app._nation_panel.bodies.Finance.get_child_count() > 0, "only the latest requested page populates after background day")
	var dialog_id: int = app._nation_dialog.get_instance_id()
	for section: String in ["Society", "Finance", "Military", "Technology", "Diplomacy", "Estates"]:
		app._open_nation_management(section)
		await process_frame
		check(app._nation_panel.bodies[section].get_child_count() > 0 and app._nation_dialog.get_instance_id() == dialog_id, section + " is populated in the same window")
	app._open_finance()
	(app._finance_menu._sliders.taxation as HSlider).value = 62
	app._finance_menu.flush_pending_budget_changes()
	check(app.state.countries.JASH.budget.taxation == 62, "embedded Finance still commits budget")
	await capture("nation_finance")
	app._diplomacy("JHOS")
	await process_frame
	check(app._nation_panel.target == "JHOS" and app._nation_panel.current_tab == 4, "diplomacy routes to target in Nation Management")
	var target_flag: Button = app._nation_panel.bodies.Diplomacy.find_child("Flag_JHOS", true, false)
	var right := InputEventMouseButton.new()
	right.button_index = MOUSE_BUTTON_RIGHT; right.pressed = true; right.shift_pressed = true
	target_flag.gui_input.emit(right)
	await process_frame
	check(app._nation_dialog.get_instance_id() == dialog_id and app._nation_panel.target == "JHOS", "menu flag Shift-right-click uses same management diplomacy")
	await capture("diplomacy")
	await close_nation()
	var enemy_province := ""
	for id: String in app.state.territory_owner:
		if app.state.territory_owner[id] == "JHOS": enemy_province = id; break
	map.focus_province(enemy_province, 4)
	await process_frame
	var own: Dictionary = app.state.armies.filter(func(army): return army.owner == "JASH")[0]
	app._select_army(str(own.id))
	var previous: Dictionary = own.duplicate(true)
	# Shift is latched at press: releasing it before the mouse must still work.
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_RIGHT; event.pressed = down
		event.shift_pressed = down
		event.position = map.world_to_screen(map.data.centers[enemy_province])
		map._gui_input(event)
	await process_frame
	check(is_instance_valid(app._nation_dialog) and app._nation_panel.target == "JHOS", "map Shift-right-click opens owner diplomacy even with army selected")
	check(app.state.armies.filter(func(army): return army.id == own.id)[0] == previous, "diplomacy gesture does not issue movement")
	await close_nation()
	app._select_province(cap)
	var menu_has_logs := false
	for index in app._game_actions.item_count:
		if app._game_actions.get_item_text(index) == "Logs": menu_has_logs = true
	check(menu_has_logs and not is_instance_valid(app.journal), "Logs are menu-only and created on demand")
	app._open_logs()
	check(app.journal.text == "\n".join(PackedStringArray(app.state.log)), "menu log contains campaign history")
	app._logs_dialog.confirmed.emit()
	await process_frame
	app._render_state(Native.invoke("snapshot"))
	check(not is_instance_valid(app.journal), "closed log does not leave an invalid refresh target")
	print("PASS " if failures.is_empty() else "FAIL ", checks, " retained UI navigation checks; ", failures)
	quit(0 if failures.is_empty() else 1)
