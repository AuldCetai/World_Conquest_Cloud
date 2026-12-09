extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
func _initialize() -> void: call_deferred("measure")

func measure() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "world_1400")[0]
	if not app.start_campaign(scenario, "SWED"): quit(1); return
	var map = app.world_map
	var cap: String = app.state.countries.SWED.capital
	var result := {"scope": "Isolated native World panning frames near Sweden; includes frame scheduling/vsync, not GPU-only or whole-game acceptance", "samples": {}, "layout": map.get_debug_stats()}
	for mode: String in ["Political", "Areas"]:
		app._choose_map_mode(mode)
		for level: float in [1.0, 4.0, 16.0]:
			map.focus_province(cap, level)
			var camera: Vector2 = map.offset
			var times: Array = []
			for sample in range(40):
				map.offset = camera + Vector2(float(sample % 10) * 2.0, float(sample % 5))
				var started := Time.get_ticks_usec()
				map._apply_camera()
				await RenderingServer.frame_post_draw
				if sample >= 10: times.append(float(Time.get_ticks_usec() - started) / 1000.0)
			times.sort()
			result.samples[mode + "_" + str(level)] = {"n": times.size(), "median_ms": times[times.size()/2], "p95_ms": times[ceili(times.size() * .95)-1]}
	var file := FileAccess.open("res://reports/v241_zoom_frames.json", FileAccess.WRITE)
	file.store_string(JSON.stringify(result, "\t"))
	print(JSON.stringify(result))
	quit()
