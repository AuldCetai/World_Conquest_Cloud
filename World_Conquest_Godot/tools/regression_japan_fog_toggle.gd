extends SceneTree
## Run with --script res://tools/regression_japan_fog_toggle.gd -- --smoke
## Saves and restores use the native JSON in memory, never player files.
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0
var output := ""

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):
			output = arg.trim_prefix("--qa-output=")
			DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, message: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", message)
	return ok

func settle() -> void:
	for i in 8: await process_frame

func capture(filename: String) -> void:
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(filename + ".png")) == OK, "Save " + filename)

func click(button: Button) -> void:
	check(button.is_visible_in_tree() and root.get_visible_rect().encloses(button.get_global_rect()), str(button.name) + " on screen")
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		event.position = button.get_global_rect().get_center()
		root.push_input(event, true)
	await settle()

func check_view(app, fog: bool, label: String) -> void:
	var sight: Dictionary = app.state.visibility
	var revealed: bool = app.state.developer.get("reveal_map", false)
	check(app._fog_button.button_pressed == fog and revealed != fog, label + " button matches simulation")
	check(app.world_map.data.visibility == sight, label + " map matches snapshot")
	check(sight.size() == app.world_map.data.province_ids.size() and sight.values().all(func(v): return v == 2) != fog, label + " province visibility")
	var sea := 0
	var hidden_sea := 0
	for id in sight:
		if app.world_map.data.is_water(id):
			sea += 1
			if sight[id] != 2: hidden_sea += 1
	check(sea > 0 and (hidden_sea > 0) == fog, label + " sea visibility")
	check(not app.state.developer.get("reveal_information", false), label + " hidden information remains independent")
	for army in app.state.armies:
		if not army.friendly and (sight[army.province] != 2 or army.known_strength or army.has("men") or army.has("regiments")):
			check(false, label + " unknown strengths and distant armies protected")
			break
	check(app.state.settlement_buildings.keys().all(func(id): return sight[id] == 2), label + " only visible buildings")
	check(app.world_map.harbor_layer.levels.keys().all(func(id): return sight[id] == 2), label + " only visible port sprites")

func restore(app, rules: Dictionary, raw: String, fog: bool, label: String) -> void:
	var payload := rules.duplicate()
	payload.save_json = raw
	payload.default_reveal_map = true
	var state := Native.invoke("load", payload)
	if not check(state.get("ok", false), label + " restore " + str(state.get("message", ""))): return
	app._render_state(state)
	await settle()
	check_view(app, fog, label)

func run() -> void:
	root.set_flag(Window.FLAG_NO_FOCUS, true)
	root.content_scale_size = Vector2i(1280, 720)
	root.size = root.content_scale_size
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup()
	await settle()
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	for i in 18:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event", {"option": 0}))
		await settle()
	app._pause_clock()
	app._clear_selection()
	var map = app.world_map
	map.focus_province(app.state.countries.JASH.capital, 1.15)
	await settle()
	var view := [map.zoom, map.offset]
	check_view(app, false, "Japan default")
	var initial := Native.invoke("snapshot")
	check(initial.known.size() == initial.visibility.size() and initial.visible.size() == initial.visibility.size(), "Every opening location known and in sight")
	check(initial.armies.any(func(a): return a.friendly and a.known_strength), "Known friendly strength")
	check(initial.armies.any(func(a): return not a.friendly and not a.known_strength), "Foreign army contacts without strength disclosure")
	var by_pack := {}
	var expected := {}
	for id: String in initial.settlement_buildings:
		var level := int(initial.settlement_buildings[id].get("Harbor", 0))
		if level <= 0: continue
		var pack: String = map.data.provinces[id].get("region_pack", "japan")
		by_pack[pack] = by_pack.get(pack,0)+1
		expected[id] = level
	var opening_ports := expected.size()
	# Keep the original opening balance checks, including the regional packs.
	var counts := {"japan":94}
	for region: Dictionary in map.data.modules:
		match region.id:
			"ryukyu": counts.ryukyu = 18
			"korea": counts.korea = 51
			"ming": counts.ming = 61
	check(by_pack == counts, "Opening harbors by region")
	check(map.harbor_layer.levels == expected, "All opening ports match visible locations and levels")
	check(app._borders_only_button.get_global_rect().end.x <= app._fog_button.get_global_rect().position.x and app._fog_button.get_global_rect().end.x <= app._music_bar.get_global_rect().position.x, "Fog fits between borders and music")
	await capture("JapanRevealed")
	await click(app._fog_button)
	check_view(app, true, "Fog enabled")
	var hidden := Native.invoke("snapshot")
	check(hidden.visible.size() < initial.visible.size() and hidden.known.size() >= hidden.visible.size(), "Normal observer sight restored")
	check(hidden.armies.size() < initial.armies.size(), "Distant armies removed")
	check(map.harbor_layer.levels.size() < opening_ports, "Distant ports removed")
	check(view == [map.zoom, map.offset], "Camera retained")
	await capture("JapanFog")
	var fog_save := Native.invoke_raw("save")
	await click(app._borders_only_button)
	check(map.borders_only and app.state.visibility == hidden.visibility, "Borders preserve fog")
	var day: int = app.state.day
	await app.advance(1)
	await settle()
	check(app.state.day == day + 1 and map.borders_only, "Day advanced with borders only")
	check_view(app, true, "Following day")
	await click(app._fog_button)
	check(map.borders_only and not map.political_layer.visible, "Disabling fog keeps borders only")
	check_view(app, false, "Fog disabled")
	var clear_save := Native.invoke_raw("save")
	await click(app._borders_only_button)
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(app.scenario_menu.get_item_metadata(app.scenario_menu.selected).map)
	rules.japan_events_json = FileAccess.get_file_as_string(app.JP_EVENTS_PATH)
	rules.country = "JASH"
	rules.seed = 235
	await restore(app, rules, fog_save, true, "Saved fog overrides clear default")
	await restore(app, rules, clear_save, false, "Saved full view")
	# Generate a legacy save without a reveal option using the raw native
	# entry point. Preserve exact integer and floating point tokens.
	var legacy := Native.invoke("start", rules)
	if check(legacy.get("ok", false) and not legacy.get("developer", {}).has("reveal_map"), "Legacy Japan has no reveal override"):
		await restore(app, rules, Native.invoke_raw("save"), false, "Legacy Japan adopts clear default")
	var other := Native.rules()
	other.map_json = FileAccess.get_file_as_string("res://data/scenarios/north_america/map.json")
	other.country = "AZTE"
	other.seed = 235
	var baseline := Native.invoke("start", other)
	other.default_reveal_map = true
	var unchanged := Native.invoke("start", other)
	if check(baseline.get("ok", false) and unchanged.get("ok", false), "North America starts"):
		check(unchanged.visibility == baseline.visibility and not unchanged.developer.get("reveal_map", false), "Japan default leaves North America untouched")
	print("Japan fog toggle checks=", checks, " failures=", failures)
	quit(1 if failures else 0)
