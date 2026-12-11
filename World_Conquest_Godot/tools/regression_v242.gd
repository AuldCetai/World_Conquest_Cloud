extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures: Array = []
var app: Control

func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value: failures.append(message); printerr("FAIL ", message)

func capture(name: String) -> void:
	if "--capture" not in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v242_" + ("world_" if "--world" in OS.get_cmdline_user_args() else "japan_") + name + ".png")

func settle() -> void:
	for i in range(4): await process_frame

func verify() -> void:
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	if not app.has_method("start_campaign") or not is_instance_valid(app.timer): check(false, "main script loads"); quit(1); return
	check(ProjectSettings.get_setting("display/window/stretch/aspect") == "expand", "fullscreen expands aspect ratio instead of letterboxing")
	check(not app.sidebar.visible, "sidebar initially hidden without selection")
	var scenario_id := "world_1400" if "--world" in OS.get_cmdline_user_args() else "japan_1400"
	var tag := "SWED" if scenario_id == "world_1400" else "JASH"
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == scenario_id)[0]
	check(app.start_campaign(scenario, tag), "campaign starts")
	await settle()
	var map = app.world_map
	var mini = app.minimap
	var cap: String = app.state.countries[tag].capital
	check(app.sidebar.visible, "starting capital selection shows sidebar")
	check(map.size.x >= app.map_stage.size.x - 15, "map extends underneath sidebar across stage width")
	check(app.sidebar.get_rect().end.y < mini.position.y, "sidebar leaves minimap space")
	check(app.war_banner_bar.get_parent() is MarginContainer and app.war_banner_bar.get_parent().get_theme_constant("margin_right") >= mini.size.x, "war banners reserve room to wrap beside minimap")
	check(mini.get_rect().end.x <= app.map_stage.size.x and mini.get_rect().end.y <= app.map_stage.size.y, "minimap fits bottom right")
	check(mini.raster_builds > 0 and mini.texture_bytes <= 384*192*4, "bounded minimap texture generated")
	var builds: int = mini.raster_builds
	var geometry: int = mini.geometry_builds
	var old_camera: Rect2 = mini.camera_rect()
	map.offset += Vector2(200, 80); map._apply_camera()
	await settle()
	check(mini.raster_builds == builds and mini.geometry_builds == geometry, "panning reuses raster and geometry")
	check(mini.camera_rect() != old_camera, "minimap camera rectangle follows panning")
	var old_zoom: float = map.zoom
	var old_selection: String = app.selected_province
	var target: Vector2 = mini.overview_rect().position + mini.overview_rect().size * Vector2(.35,.55)
	var map_clicks := [0]
	map.province_selected.connect(func(_id): map_clicks[0] += 1)
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT; event.pressed = pressed
		event.position = mini.get_global_transform_with_canvas() * target
		root.push_input(event, true)
	await settle()
	check(map_clicks[0] == 0, "minimap pointer input does not click through to provinces")
	var expected: Vector2 = map.data.map_size * Vector2(.35,.55)
	check(map.screen_to_world(map.size/2).distance_to(expected) < .02, "minimap click recentres main camera")
	check(map.zoom == old_zoom and app.selected_province == old_selection, "minimap navigation preserves zoom and selection")
	app._clear_selection()
	await settle()
	var width: float = map.size.x
	check(not app.sidebar.visible and app.selected_province.is_empty() and app.selected_army.is_empty(), "clear selection hides sidebar and army selection")
	await capture("no_selection")
	app._select_province(cap)
	await settle()
	check(app.sidebar.visible and map.size.x == width, "selection shows overlay without resizing map")
	var army: Dictionary = app.state.armies.filter(func(a): return a.owner == tag)[0]
	app._select_army(army.id)
	check(app.sidebar.visible and app.selected_army == army.id, "army selection shows shared sidebar")
	# Unknown provinces must not contribute paths to the minimap image.
	var vision: Dictionary = map.data.visibility.duplicate()
	var invisible: Dictionary = {}
	for id: String in map.data.province_ids: invisible[id] = 0
	map.apply_state({"visibility": invisible})
	map.presentation_changed.emit()
	map.presentation_changed.emit()
	await settle()
	var image: Image = mini._texture.get_image()
	check(image.get_pixel(image.get_width()/2, image.get_height()/2).get_luminance() < .1, "all-TI minimap stays dark")
	check(mini.raster_builds == builds + 1 and mini.geometry_builds == geometry, "visibility refresh coalesces and reuses geometry")
	map.apply_state({"visibility": vision})
	await settle()
	var last_raster: int = mini.raster_builds
	var prior_owner: String = map.data.owner(cap)
	var other := "KONG" if scenario_id == "world_1400" else "JHOS"
	map.apply_state({"territory_owner": {cap: other}})
	await settle()
	check(mini.raster_builds == last_raster + 1 and mini.geometry_builds == geometry, "observed ownership changes refresh colours without rebuilding geometry")
	map.apply_state({"territory_owner": {cap: prior_owner}})
	await settle()
	map.focus_province(cap, 2)
	await capture("windowed")
	if "--capture" in OS.get_cmdline_user_args():
		var original_mode := root.mode
		root.mode = Window.MODE_FULLSCREEN
		for i in range(20): await process_frame
		var viewport := root.get_visible_rect().size
		check(app.size.distance_to(viewport) < 2, "fullscreen root fills expanded viewport")
		check(map.size.x > viewport.x * .97, "fullscreen map fills width behind overlays")
		check(app.sidebar.get_rect().end.y < mini.position.y, "fullscreen sidebar does not overlap minimap")
		await capture("fullscreen")
		app._clear_selection(); await settle(); await capture("fullscreen_no_selection")
		root.mode = original_mode
	print("Minimap stats: ", {"geometry_builds":mini.geometry_builds, "raster_builds":mini.raster_builds, "last_build_ms":mini.last_build_ms, "geometry_ms":mini.geometry_build_ms, "first_build_ms":mini.first_build_ms, "texture_bytes":mini.texture_bytes})
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused v242 layout/minimap checks; ", failures)
	quit(0 if failures.is_empty() else 1)
