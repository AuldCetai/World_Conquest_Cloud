extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
func _initialize() -> void: call_deferred("measure")

func measure() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "world_1400")[0]
	if not app.start_campaign(scenario, "SWED"): quit(1); return
	for i in range(5): await process_frame
	var map = app.world_map
	map.focus_province(str(app.state.countries.SWED.capital), 4)
	var camera: Vector2 = map.offset
	var result := {"scope": "Isolated native World4x pan frames; includes vsync and scheduling. Same expanded map, minimap off/on. Not turn/GPU-only/GT510 acceptance.", "samples": {},
		"minimap_geometry_ms":app.minimap.geometry_build_ms, "minimap_first_build_ms":app.minimap.first_build_ms, "minimap_texture_bytes":app.minimap.texture_bytes}
	for phase: String in ["off", "on", "off_repeat", "on_repeat", "fullscreen_on"]:
		app.minimap.visible = not phase.begins_with("off")
		if phase == "fullscreen_on":
			root.mode = Window.MODE_FULLSCREEN
			for i in range(15): await process_frame
		var times: Array = []
		var builds: int = app.minimap.raster_builds
		for sample in range(50):
			map.offset = camera + Vector2(float(sample % 10)*2, float(sample % 5))
			var started := Time.get_ticks_usec()
			map._apply_camera()
			await RenderingServer.frame_post_draw
			if sample >= 10: times.append(float(Time.get_ticks_usec()-started)/1000)
		times.sort()
		result.samples[phase] = {"n":times.size(), "median_ms":times[times.size()/2], "p95_ms":times[ceili(times.size()*.95)-1],
			"raster_rebuilds":app.minimap.raster_builds-builds, "map_logical_size":map.size, "window_pixels":root.size}
	FileAccess.open("res://reports/v242_minimap_frames.json",FileAccess.WRITE).store_string(JSON.stringify(result,"\t"))
	print(JSON.stringify(result))
	quit()
