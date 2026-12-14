extends SceneTree
## Japan terrain integration. Run with -- --smoke [--shots --qa-output=ABSOLUTE_DIRECTORY].
## Only the optional clean captures use full visibility in a disposable local map.
const Native = preload("res://ui/native_campaign.gd")
const REGION := "res://data/scenarios/japan_1400/"
const SIZE := Vector2i(1600, 900)
const BIWA := Vector2(1215, 1598)
const HONSHU := Vector2(1510, 1510)
var world_map
var out_dir := ""
var errors := 0
var checks := 0

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if "--smoke" not in args:
		printerr("Expected --smoke.")
		quit(2)
		return
	if "--shots" in args:
		for arg in args:
			if arg.begins_with("--qa-output="):
				out_dir = arg.trim_prefix("--qa-output=")
		if out_dir.is_empty() or DisplayServer.get_name() == "headless" or DirAccess.make_dir_recursive_absolute(out_dir) != OK:
			printerr("--shots needs a graphical renderer and a writable --qa-output directory.")
			quit(2)
			return
	_verify.call_deferred()

func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		printerr("FAIL ", label)

func _place(point: Vector2, z: float) -> void:
	world_map._fitted = false
	world_map.zoom = z
	world_map.offset = world_map.size * 0.5 - point * z
	world_map._apply_camera()

func _capture(label: String) -> void:
	# Wait for mountain streaming while keeping live waves and weather.
	for i in 45:
		await process_frame
		if i >= 5 and world_map.mountains._pending.is_empty():
			break
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	_check(image != null and image.get_size() == SIZE, label + " viewport")
	if image != null:
		_check(image.save_png(out_dir.path_join(label + ".png")) == OK, "Save " + label)

func _shots() -> void:
	# Political is an actual paused Ashikaga campaign with normal fog, armies and names.
	_place(BIWA, 3.2)
	await _capture("Political")
	# Hide the interface and expose scenery only in this test map. No native commands.
	var sight := {}
	for id: String in world_map.data.province_ids:
		sight[id] = 2
	world_map.apply_state({"visibility": sight})
	world_map.set_display_options({"show_country_names":false, "show_armies":false,
		"show_capitals":true, "show_borders":false, "show_locations":true})
	world_map.political_layer.hide()
	world_map.fog_layer.hide()
	world_map.highlight_layer.hide()
	for view in [["Honshu", HONSHU, 1.8375], ["Biwa", BIWA, 3.2], ["Kyoto", BIWA, 6.4],
			["Close", BIWA, 12.8], ["Fuji", Vector2(1724, 1556), 2.65]]:
		_place(view[1], view[2])
		await _capture(view[0])
	world_map.fit_map()
	await _capture("Japan")

func _verify() -> void:
	root.content_scale_size = SIZE
	root.size = SIZE
	world_map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(world_map)
	await process_frame
	world_map.show_preview = false
	if not world_map.load_scenario(REGION + "map.json", REGION + "polygons.json"):
		printerr("Could not load Japan.")
		quit(2)
		return
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(REGION + "map.json")
	rules.country = "JASH"
	rules.seed = 235
	var scene := Native.invoke("start", rules)
	if not scene.get("ok", false):
		printerr(scene.get("message", "Could not start Japan."))
		quit(2)
		return
	world_map.apply_state(scene)
	world_map.set_map_mode("Political")
	world_map.set_closeup(true)
	var capital: String = scene.countries.JASH.capital
	var site: Array = Native.read_json(REGION + "settlement_sites.json")[capital]
	var anchor := Vector2(site[2], site[3])
	var sight: Dictionary = world_map.data.visibility.duplicate()
	world_map.fit_map()
	var fitted_zoom: float = world_map.zoom
	var cursor: Vector2 = world_map.world_to_screen(anchor)
	_check(world_map.get_province_at_screen(cursor) == capital, "Capital site on fitted map")
	world_map.set_selected_province(capital)
	for z: float in [1.8375, 3.2, 6.4, 12.8, 24.0, 3.2, 1.8375]:
		world_map.zoom_at(cursor, z / world_map.zoom)
		_check(is_equal_approx(world_map.zoom, z), "Zoom %s" % z)
		_check(world_map.screen_to_world(cursor).distance_to(anchor) < 0.01, "Cursor anchor %s" % z)
		_check(world_map.get_province_at_screen(cursor) == capital, "Capital pick %s" % z)
		if z == 24.0:
			_check(is_equal_approx(world_map.political_layer.modulate.a, 1.0), "Maximum zoom restores tint")
	var position_before: Vector2 = world_map.offset
	var alpha: float = world_map.political_layer.modulate.a
	_check(alpha > 0.0 and alpha < 1.0, "Distant political tint")
	world_map.set_map_mode("Population")
	_check(is_equal_approx(world_map.political_layer.modulate.a, 1.0), "Analytical map is opaque")
	_check(not world_map.countryside.visible and not world_map.atmosphere_layer.visible, "Analytical map clears scenery")
	world_map.set_map_mode("Political")
	_check(is_equal_approx(world_map.political_layer.modulate.a, alpha), "Map mode restores tint")
	world_map.set_closeup(false)
	_check(is_equal_approx(world_map.political_layer.modulate.a, 1.0), "Classic map restores tint")
	world_map.set_closeup(true)
	_check(is_equal_approx(world_map.political_layer.modulate.a, alpha), "Detail restores tint")
	_check(world_map.offset == position_before and is_equal_approx(world_map.zoom, 1.8375), "Stationary camera")
	_check(world_map.get_province_at_screen(cursor) == capital and world_map.selected_province == capital, "Selection retained")
	_check(world_map.data.visibility == sight, "Fog retained")
	world_map.set_selected_province("")
	world_map.zoom_at(cursor, 0.01)
	_check(is_equal_approx(world_map.zoom, fitted_zoom), "Zoom floor unchanged")
	if not out_dir.is_empty():
		await _shots()
	print("Japan atlas: ", checks, " checks, ", errors, " errors")
	quit(1 if errors else 0)
