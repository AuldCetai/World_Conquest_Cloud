extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
func _initialize() -> void: call_deferred("measure")
func measure() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app); await process_frame
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "world_1400")[0]
	if not app.start_campaign(scenario, "SWED"): quit(1); return
	var map = app.world_map
	var labels = map.overlay_layer.static_labels
	var province_records: Array = labels.provinces
	var area_records: Array = labels.areas
	var cap: String = app.state.countries.SWED.capital
	var result := {"scope": "Paired native World pan frames near Sweden; identical geometry, mode, camera and minimap; immutable text records temporarily hidden for off phases. Includes frame scheduling/vsync, not GPU-only, turn or GT510 acceptance.", "samples": {}, "static_label_ms":labels.build_usec/1000., "static_label_builds":labels.builds}
	for mode: String in ["Political", "Areas", "Provinces"]:
		app._choose_map_mode(mode)
		for level: float in [1.0, 4.0, 16.0]:
			map.focus_province(cap, level)
			var camera: Vector2 = map.offset
			for phase: String in ["off", "on", "off_repeat", "on_repeat"]:
				labels.provinces = [] if phase.begins_with("off") else province_records
				labels.areas = [] if phase.begins_with("off") else area_records
				var times: Array = []
				for sample in range(40):
					map.offset = camera + Vector2(float(sample % 10)*2, float(sample % 5))
					var started := Time.get_ticks_usec()
					map._apply_camera()
					await RenderingServer.frame_post_draw
					if sample >= 10: times.append(float(Time.get_ticks_usec()-started)/1000.)
				times.sort()
				result.samples[mode+"_"+str(level)+"_"+phase] = {"n":times.size(), "median_ms":times[times.size()/2], "p95_ms":times[ceili(times.size()*.95)-1]}
	labels.provinces = province_records; labels.areas = area_records
	result.static_label_builds_after = labels.builds
	FileAccess.open("res://reports/v243_zoom_frames.json",FileAccess.WRITE).store_string(JSON.stringify(result,"\t"))
	print(JSON.stringify(result)); quit()
