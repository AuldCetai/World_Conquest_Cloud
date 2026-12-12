extends SceneTree
## Real map/native regression. The tier matrix is a presentation fixture; actual
## queued construction/completion/deconstruction uses normal campaign commands.
## Run GL for the screenshot; --headless also covers geometry and retained state.
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures: Array[String] = []
var app
var output_dir := "user://building_objects_qa"
var reports: Array[Dictionary] = []


func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--qa-output="):
			output_dir = argument.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	run.call_deferred()


func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)


func settle() -> void:
	for frame in 3:
		await process_frame
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw


func native_json(value: Variant) -> Variant:
	if value is float:
		var number := float(value)
		return int(number) if is_finite(number) and number == floorf(number) and absf(number) < 9007199254740992.0 else number
	if value is Dictionary:
		var result := {}
		for key: Variant in value:
			result[key] = native_json(value[key])
		return result
	if value is Array:
		var result: Array = []
		for item: Variant in value:
			result.append(native_json(item))
		return result
	return value


func restore(world: Dictionary, entry: Dictionary) -> bool:
	var serializable: Dictionary = native_json(world)
	serializable.people.rng_state = 247123
	serializable.world_systems.rng = 244
	serializable.events.rng = 235
	var request: Dictionary = app.rule_data.duplicate(true)
	request.map_json = FileAccess.get_file_as_string(entry.map)
	request.save_json = JSON.stringify({"format": "world-conquest-godot-1", "state": serializable})
	var response := Native.invoke("load", request)
	check(response.get("ok", false), "native fixture restores: " + str(response.get("message", "")))
	if response.get("ok", false):
		app._render_state(response)
		await settle()
	return response.get("ok", false)


func corners(object: Dictionary) -> PackedVector2Array:
	var result := PackedVector2Array()
	for corner: Vector2 in [Vector2(-.5,-.5), Vector2(.5,-.5), Vector2(.5,.5), Vector2(-.5,.5)]:
		result.append(object.point + (corner * float(object.width)).rotated(float(object.angle)))
	return result


func polygon_area(points: PackedVector2Array) -> float:
	var total := 0.0
	for index in points.size():
		total += points[index].cross(points[(index + 1) % points.size()])
	return absf(total) * .5


func validate_plots(map, id: String, records: Array, context: String) -> void:
	var contained := true
	var overlap := false
	var polygons: Array[PackedVector2Array] = []
	for record: Dictionary in records:
		var quad := corners(record)
		for point: Vector2 in quad:
			if not point.is_finite() or map.data.pick(point) != id:
				contained = false
		for previous: PackedVector2Array in polygons:
			for intersection: PackedVector2Array in Geometry2D.intersect_polygons(quad, previous):
				if polygon_area(intersection) > .00001:
					overlap = true
		polygons.append(quad)
	check(contained, context + " all rotated footprint corners stay in exact province geometry")
	check(not overlap, context + " reserved building plots do not overlap")
	check(records.size() <= 56, context + " respects 56-object province cap")


func fixture_snapshot(base: Dictionary, id: String, kinds: Array, level: int) -> Dictionary:
	var result := base.duplicate(true)
	result.settlement_buildings = {}
	result.settlement_buildings[id] = {}
	for kind: String in kinds:
		result.settlement_buildings[id][kind] = level
	return result


func preferred_country(map: Dictionary) -> String:
	for province: Dictionary in map.provinces.values():
		var owner := str(province.get("owner", "Neutral"))
		if province.get("habitable", false) and not province.get("water", false) and owner != "Neutral" and map.countries.get(owner, {}).get("playable", true):
			return owner
	return ""


func capture_map(map, id: String, district: Array) -> void:
	if DisplayServer.get_name() == "headless":
		return
	app._clear_selection()
	app.minimap.hide()
	map.set_display_options({"show_armies": false})
	map.focus_province(id, 16.0)
	var town := Vector2(float(district[0]), float(district[1]))
	var industry := Vector2(float(district[2]), float(district[3]))
	map.offset = map.size * .5 - (town + industry) * .5 * map.zoom
	map._apply_camera()
	await settle()
	RenderingServer.force_draw(false)
	var image := root.get_texture().get_image()
	# Exact viewport pixels, cropped to the unobstructed map; no resampling,
	# compositing or independently illustrated buildings.
	var crop_size := Vector2i(850, 620)
	var crop_position := Vector2i(map.global_position + (map.size - Vector2(crop_size)) * .5)
	image = image.get_region(Rect2i(crop_position, crop_size))
	var path := output_dir.path_join("Japan-epuletek.png")
	check(image != null and not image.is_empty() and image.save_png(path) == OK, "live Japan building screenshot saves")


func run() -> void:
	root.size = Vector2i(1400, 900)
	app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	app.rule_data.event_rules_json = JSON.stringify({"secret_objectives": [], "global_events": [], "player_events": []})
	var durations: Dictionary = Native.read_json("res://data/content/construction.json")
	for kind: String in durations.buildings:
		durations.buildings[kind] = 2
	app.rule_data.construction_rules_json = JSON.stringify(durations)
	var kinds: Array = Native.read_json("res://data/content/trade_type_1.json").buildings.keys()
	kinds.sort()
	for scenario: String in ["japan_1400", "world_1400", "north_america"]:
		var entry: Dictionary = app.scenarios.filter(func(row): return row.id == scenario)[0]
		var source := Native.read_json(entry.map)
		check(app.start_campaign(entry, "JASH" if scenario == "japan_1400" else preferred_country(source)), scenario + " real campaign/map starts")
		await settle()
		var map = app.world_map
		var layer = map.building_layer
		check(layer != null and layer.get_parent() == map.world and layer is MeshInstance2D, scenario + " retained building batch is in the real world transform")
		var districts := Native.read_json("res://data/scenarios/%s/building_districts.json" % scenario)
		var id := ""
		var radius := -1.0
		for candidate: String in districts:
			if int(app.state.visibility.get(candidate, 0)) == 2 and float(districts[candidate][4]) > radius:
				id = candidate
				radius = float(districts[candidate][4])
		check(not id.is_empty(), scenario + " has a currently visible dry building district")
		if id.is_empty():
			continue
		var original: Dictionary = app.state.duplicate(true)
		var previous: Array = []
		for tier: int in range(4):
			var demo := fixture_snapshot(original, id, kinds, [1,4,10,20][tier])
			map.apply_state(demo)
			var plots: Array = layer.placements.get(id, [])
			var correct_counts := true
			for kind: String in kinds:
				correct_counts = correct_counts and int(layer.placed_counts.get(id, {}).get(kind, 0)) == tier + 1
			check(correct_counts and plots.size() == kinds.size() * (tier + 1), "%s level%d has %d completed objects per catalog type" % [scenario, [1,4,10,20][tier], tier + 1])
			var retained := true
			for record: Dictionary in previous:
				retained = retained and plots.has(record)
			check(retained, scenario + " existing plots remain fixed as more levels are added")
			validate_plots(map, id, plots, "%s tier%d %s" % [scenario, tier + 1, id])
			check(layer.local_lane_count <= 2, scenario + " development uses at most two shared lanes")
			if scenario == "japan_1400":
				check(layer.cottage_count > 0 and layer.cottage_count <= plots.size()*3, "bounded residential infill follows existing industry")
			for lane: PackedVector2Array in layer._plan(id).lanes:
				var worst_turn := 0.0
				for point in range(1,lane.size()-1):
					worst_turn = maxf(worst_turn, absf((lane[point]-lane[point-1]).angle_to(lane[point+1]-lane[point])))
				check(worst_turn < deg_to_rad(20.0), scenario + " shared lane bends remain rounded")
			previous = plots.duplicate(true)
		var stable: Dictionary = layer.placements.duplicate(true)
		var builds: int = layer.mesh_builds
		map.apply_state(fixture_snapshot(original, id, kinds, 99))
		check(layer.placements == stable and layer.mesh_builds == builds, scenario + " levels above20 remain capped without rebuilding identical count mesh")
		map.zoom_at(map.size * .5, 1.8)
		map.zoom_at(map.size * .5, 1.0 / 1.8)
		check(layer.placements == stable and layer.mesh_builds == builds, scenario + " camera zoom never relocates plots or rebuilds world mesh")
		var fogged := fixture_snapshot(original, id, kinds, 20)
		fogged.visibility[id] = 1
		map.apply_state(fogged)
		check(not layer.placements.has(id), scenario + " fog hides completed building objects")
		map.apply_state(fixture_snapshot(original, id, kinds, 20))
		check(layer.placements == stable, scenario + " re-observation restores exactly the same plots")
		map.apply_state(original)
		var native_save := Native.invoke_raw("save")
		var restored: Dictionary = app.rule_data.duplicate(true)
		restored.save_json = native_save
		restored.map_json = FileAccess.get_file_as_string(entry.map)
		var response := Native.invoke("load", restored)
		check(response.get("ok", false), scenario + " unedited actual native save reloads")
		if response.get("ok", false):
			var before: Dictionary = layer.placements.duplicate(true)
			app._render_state(response)
			check(layer.placements == before, scenario + " real save/load keeps actual building placements stable")
		if scenario == "japan_1400":
			var world: Dictionary = Native.invoke("save").state
			var home: String = app.state.countries[app.state.player_tag].capital
			world.provinces[home].buildings = {}
			world.provinces[home].rural = 100000
			world.provinces[home].urban = 100000
			world.countries[app.state.player_tag].treasury = 100000
			world.military.ai_war_enabled = false
			if await restore(world, entry):
				check(Native.invoke("build", {"province": home, "building": "Farm"}).get("ok", false), "normal native Farm construction starts")
				app._render_state(Native.invoke("snapshot"))
				check(not layer.placements.has(home), "queued Farm produces no completed map object")
				app._render_state(Native.invoke("advance", {"days": 1, "compact_snapshot": true}))
				check(not layer.placements.has(home), "unfinished daily snapshot produces no completed object")
				app._render_state(Native.invoke("advance", {"days": 1, "compact_snapshot": true}))
				check(int(layer.placed_counts.get(home, {}).get("Farm", 0)) == 1, "normal daily completion creates the first Farm object")
				check(Native.invoke("remove_building", {"province": home, "building": "Farm"}).get("ok", false), "normal native Farm deconstruction succeeds")
				app._render_state(Native.invoke("snapshot"))
				check(not layer.placements.has(home), "deconstruction removes the Farm immediately")
			# Save a native-valid developed district for the live picture. Court
			# and Fort retain their gameplay level cap of one.
			world = Native.invoke("save").state
			id = home
			for kind: String in kinds:
				world.provinces[id].buildings[kind] = 1 if kind in ["Fort", "Courthouse"] else 20
			world.provinces[id].development.Infrastructure = 10
			if await restore(world, entry):
				check(layer.placements.get(id, []).size() == 50, "native-valid developed Japan district renders50 objects with Fort/Courthouse caps")
				validate_plots(map, id, layer.placements.get(id, []), "native-valid developed Japan district")
				await capture_map(map, id, districts[id])
		reports.append({"scenario": scenario, "tested_province": id, "mesh_builds": layer.mesh_builds,
				"local_lanes":layer.local_lane_count, "cottages":layer.cottage_count})
	var report := {"ok": failures.is_empty(), "checks": checks, "failures": failures, "maps": reports,
		"renderer": RenderingServer.get_video_adapter_name(), "display": DisplayServer.get_name(), "dll_sha256": FileAccess.get_sha256("res://bin/world_conquest.dll")}
	var file := FileAccess.open(output_dir.path_join("building-objects-qa.json"), FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(report, "\t"))
	app.free()
	print("%s %d building-object checks" % ["PASS" if failures.is_empty() else "FAIL", checks])
	quit(0 if failures.is_empty() else 1)
