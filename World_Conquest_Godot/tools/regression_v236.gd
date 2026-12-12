extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const Layout = preload("res://ui/popup_layout.gd")
var checks := 0
var failures: Array = []

func _initialize() -> void:
	call_deferred("verify")

func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func verify() -> void:
	check(Native.invoke("ping").get("port_revision", 0) >= 236, "compatible v236-or-newer DLL is loaded")
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	if not app.has_method("start_campaign"):
		check(false, "main scene script loads")
		quit(1)
		return
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	check(app.start_campaign(scenario, "JASH"), "Japan campaign starts")
	await process_frame
	await process_frame
	var map = app.world_map
	map.zoom_at(map.size / 2.0, 1000.0)
	check(is_equal_approx(map.zoom, 24.0), "Japan wheel zoom clamps to 24x")
	var cap: String = app.state.countries.JASH.capital
	map.focus_province(cap, 12.0)
	check(is_equal_approx(map.zoom, 12.0), "focus accepts 12x within the current zoom range")
	var overlay = map.overlay_layer
	check(not overlay.country_centers.is_empty() and map.show_country_names, "country labels restored by default")
	var country_builds: int = overlay.country_label_builds
	app._choose_map_mode("Areas")
	check(overlay.label_mode == "Areas" and app.mapmode_menu.get_item_text(app.mapmode_menu.selected) == "Areas", "Area mode and bottom selector stay in sync")
	check(app.mapmode_menu.get_parent().name == "BottomBar" and app.mapmode_menu.get_index() == 0, "selector is first in the bottom bar")
	var own: Dictionary = app.state.armies.filter(func(a): return a.owner == "JASH")[0]
	map.army_selected.emit(str(own.id))
	check(app.selected_army == str(own.id), "army selection survives inspecting its home province")
	check(app._province_inspector._army_details.text.contains("morale"), "own regiment details appear in shared inspector")
	map.province_selected.emit(cap)
	check(app.selected_army.is_empty() and not app._province_inspector._army_details.visible, "province selection clears army and details")
	# A visible foreign army on our capital exercises native observation and UI,
	# independent of changing historical neighbours or random tactical orders.
	var saved_text := Native.invoke_raw("save")
	var saved: Dictionary = JSON.parse_string(saved_text)
	var enemy_id := ""
	for id: String in saved.state.military.armies:
		if saved.state.military.armies[id].owner != "JASH" and saved.state.military.armies[id].status == "stationed":
			enemy_id = id
			break
	# Preserve integer JSON types: Godot JSON.parse/stringify converts economic
	# clocks to floats, intentionally rejected by the native save validator.
	var pattern := RegEx.new()
	pattern.compile('"' + enemy_id + '":\\{.*?"province":"([^"]+)"')
	var matched := pattern.search(saved_text)
	check(matched != null, "foreign army fixture located in raw save")
	saved_text = saved_text.substr(0, matched.get_start(1)) + cap + saved_text.substr(matched.get_end(1))
	var payload := Native.rules()
	payload.save_json = saved_text
	payload.map_json = FileAccess.get_file_as_string(scenario.map)
	var loaded := Native.invoke("load", payload)
	if not loaded.get("ok", false): printerr("Fixture load: ", loaded)
	check(loaded.get("ok", false), "fixture round trip")
	app._render_state(loaded)
	map.army_selected.emit(enemy_id)
	check(app.selected_army == enemy_id and app._player_army(enemy_id).is_empty(), "foreign army selectable without control")
	check(app._province_inspector._army_details.text.contains("Troops: Unknown"), "foreign details conceal strength")
	map.apply_state({"territory_controller": {cap: "JUES"}})
	check(map.data.countries.JASH.capital == cap, "control-only snapshot leaves capital marker in place")
	var vision: Dictionary = map.data.visibility.duplicate()
	var id: String = vision.keys()[0]
	vision[id] = 1 if int(vision[id]) == 2 else 2
	map.apply_state({"visibility": vision})
	map.offset += Vector2(32, 24)
	map._apply_camera()
	check(overlay.country_label_builds == country_builds, "visibility/control/camera leave country layout unchanged")
	map.apply_state({"territory_owner": {cap: "JUES"}})
	check(overlay.country_label_builds == country_builds + 1, "ownership change rebuilds country layout")
	# Restore the genuine campaign before capturing optional visual evidence.
	app._render_state(Native.invoke("snapshot"))
	app._choose_map_mode("Political")
	var short_body = app._dialog("Short regression popup")
	app._label(short_body, "A short campaign notice.")
	Layout.show_body(short_body)
	await process_frame
	await process_frame
	var short_dialog: AcceptDialog = short_body.get_meta("dialog")
	var available: Vector2 = app.get_window().get_visible_rect().size
	print("Short popup: ", short_dialog.size, "; viewport ", available)
	check(absf(float(short_dialog.size.y) - available.y / 3.0) <= 8.0, "short popup uses one third viewport height")
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v236_short_popup.png")
	short_dialog.hide()
	short_dialog.queue_free()
	var long_body = app._dialog("Long regression popup")
	for index in range(60):
		app._label(long_body, "Option %d with explanatory text" % index)
	Layout.show_body(long_body)
	await process_frame
	await process_frame
	var long_dialog: AcceptDialog = long_body.get_meta("dialog")
	print("Long popup: ", long_dialog.size)
	check(long_dialog.size.y > available.y / 3.0 and long_dialog.size.y < available.y, "long popup grows within the viewport")
	check(long_body.get_parent() is ScrollContainer, "overflowing options remain scrollable")
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v236_long_popup.png")
	long_dialog.hide()
	long_dialog.queue_free()
	await process_frame
	# Exercise resize after freed popups to catch dangling callbacks.
	app.get_window().size_changed.emit()
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v236_campaign.png")
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused Godot UI checks; ", failures)
	quit(0 if failures.is_empty() else 1)
