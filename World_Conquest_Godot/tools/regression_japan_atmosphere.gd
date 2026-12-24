extends SceneTree
## Samples the live shader on known map pixels, then captures a campaign overview.
var failed: Array[String] = []
var output_dir := "user://atmosphere_qa"

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output_dir = arg.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	run.call_deferred()

func check(ok: bool, description: String) -> void:
	if not ok:
		failed.append(description)
		printerr("FAIL ", description)

func capture(view: Viewport) -> Image:
	await process_frame
	await RenderingServer.frame_post_draw
	return view.get_texture().get_image()

func compare(a: Image, b: Image, land: Image, center: Vector2, zoom: float, is_land: bool) -> Array:
	var sampled := 0
	var changed := 0
	for y in range(6,a.get_height()-6,3):
		for x in range(6,a.get_width()-6,3):
			var world := center + (Vector2(x,y)-Vector2(a.get_size())*.5)/zoom
			var uv := world/Vector2(3000,2400)
			if not Rect2(Vector2.ZERO,Vector2.ONE).has_point(uv): continue
			var mask := land.get_pixelv(Vector2i(uv*Vector2(land.get_size()))).r
			if (is_land and mask < .99) or (not is_land and mask > .01): continue
			sampled += 1
			if a.get_pixel(x,y) != b.get_pixel(x,y): changed += 1
	return [sampled,changed]

func run() -> void:
	if DisplayServer.get_name() == "headless":
		printerr("Requires an OpenGL viewport.")
		quit(2)
		return
	root.content_scale_size = Vector2i(1360,840)
	root.size = root.content_scale_size
	var app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var entry: Dictionary = app.scenarios.filter(func(row): return row.id == "japan_1400")[0]
	check(app.start_campaign(entry, "JASH"), "Japanese campaign starts")
	var map = app.world_map
	app._pause_clock()
	app._clear_selection()
	app.minimap.hide()
	var effect: Node2D = map.atmosphere_layer
	check(effect.visible and effect.material != null, "normal political map enables atmosphere")
	check(effect.get_index() < map.fog_layer.get_index(), "fog is above atmosphere")
	app._choose_map_mode("Trade goods")
	check(not effect.visible, "thematic map hides atmosphere")
	app._choose_map_mode("Political")

	var viewport := SubViewport.new()
	viewport.size = Vector2i(640,420)
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(viewport)
	var scene := Node2D.new()
	viewport.add_child(scene)
	var probe: Node2D = load("res://map/japan_atmosphere.gd").new()
	scene.add_child(probe)
	probe.configure(map.data)
	var mask := Image.load_from_file(ProjectSettings.globalize_path("res://Assets/terrain/japan_1400_land_coverage.png"))
	var results := {}
	var configurations := [
		["sea", Vector2(2200,1830), 8.0, false],
		["close_sea", Vector2(2200,1830), 16.0, false],
		["near_land", Vector2(1180,1600), 16.0, true],
		["distant_sky", Vector2(1390,1480), .72, true]
	]
	for config: Array in configurations:
		var center: Vector2 = config[1]
		var zoom := float(config[2])
		scene.position = Vector2(viewport.size)*.5-center*zoom
		scene.scale = Vector2.ONE*zoom
		probe.set_zoom(zoom)
		var a := await capture(viewport)
		await create_timer(1.7).timeout
		var b := await capture(viewport)
		var diff := compare(a,b,mask,center,zoom,config[3])
		results[config[0]] = diff
		if config[0] == "distant_sky":
			check(diff[1] < diff[0] * .55, "drifting clouds leave most land pixels clear")
		if config[0] == "close_sea":
			check(b.save_png(output_dir.path_join("Japan-wave-detail.png")) == OK, "close water sample saves")
		check(diff[0] > 900, str(config[0]) + " has sufficient samples")
		check(diff[1] == 0 if config[0] == "near_land" else diff[1] > 35,
				str(config[0]) + " animation/zoom gate " + str(diff))
	viewport.queue_free()

	# Open-map overview fixture for inspecting the sky and coast across Japan.
	var overview: Dictionary = app.state.duplicate(true)
	var vis: Dictionary = overview.visibility.duplicate()
	for pid in map.data.province_ids: vis[pid] = 2
	overview.visibility = vis
	map.apply_state(overview)
	map.set_display_options({"show_armies":false, "show_country_names":false, "show_locations":false, "show_capitals":false})
	map.fit_map()
	var fitted_zoom: float = map.zoom
	map.zoom_in()
	map.zoom_out()
	check(is_equal_approx(fitted_zoom, map.zoom) and map.zoom < 1., "full archipelago overview is reachable by normal zoom controls")
	await process_frame
	var overview_image := await capture(root)
	var rect := Rect2i(Vector2i(map.global_position + map.offset), Vector2i(map.data.map_size*map.zoom))
	check(overview_image.get_region(rect).save_png(output_dir.path_join("Japan-egbolt.png")) == OK, "campaign overview saves")
	print("Atmosphere pixels [sampled, changed] ", results)
	print("PASS sea, cloud, close zoom and thematic checks" if failed.is_empty() else str(failed))
	app.free()
	quit(0 if failed.is_empty() else 1)
