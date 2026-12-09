extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
func _initialize() -> void: call_deferred("measure")

func measure() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == ("world_1400" if "--world" in OS.get_cmdline_user_args() else "japan_1400"))[0]
	if not app.start_campaign(scenario, "SWED" if scenario.id == "world_1400" else "JASH"):
		quit(1)
		return
	var overlay = app.world_map.overlay_layer
	var original: Dictionary = overlay.country_centers.duplicate(true)
	app.world_map.focus_province(str(app.state.countries[app.state.player_tag].capital), 4.0)
	var camera: Vector2 = app.world_map.offset
	var result := {"scope": "Isolated labels-on/off panning frame latency; includes frame scheduling and vsync, not GPU-only timing", "samples": {}}
	for mode: String in ["labels_off", "labels_on", "labels_off_repeat", "labels_on_repeat"]:
		overlay.country_centers = original.duplicate(true)
		if not mode.begins_with("labels_on"): overlay.country_centers.clear()
		var times: Array = []
		for i in range(50):
			app.world_map.offset = camera + Vector2(float(i % 12) * 2.0, float(i % 5))
			var started := Time.get_ticks_usec()
			app.world_map._apply_camera()
			await RenderingServer.frame_post_draw
			if i >= 10: times.append(float(Time.get_ticks_usec() - started) / 1000.0)
		times.sort()
		result.samples[mode] = {"n": times.size(), "median_ms": times[times.size() / 2], "p95_ms": times[ceili(times.size() * .95) - 1]}
	var file := FileAccess.open("res://reports/v241_overlay_frames.json", FileAccess.WRITE)
	file.store_string(JSON.stringify(result, "\t"))
	print(JSON.stringify(result))
	quit()
