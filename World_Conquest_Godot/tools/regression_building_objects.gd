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


func restore(world: Dictionary, entry: Dictionary) -> bool:
	var request: Dictionary = app.rule_data.duplicate(true)
	request.map_json = FileAccess.get_file_as_string(entry.map)
	request.save_json = preload("res://tools/native_save_fixture.gd").encode(world)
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


func validate_japanese_approaches(map, base: Dictionary, districts: Dictionary) -> void:
	# Reveal the geography in a presentation-only copy and give each town a
	# single workshop. This also covers lots assigned to the side street.
	var roads := Native.read_json("res://data/scenarios/japan_1400/roads.json")
	var terminals := {}
	for node: Dictionary in roads.nodes:
		if node.kind == "town":
			terminals[node.id] = Vector2(node.point[0],node.point[1])
	var snapshot := base.duplicate(true)
	snapshot.settlement_buildings = {}
	# Check the original road terminals separately from the island spurs,
	# which have their own junction and texture station tests.
	for id: String in map.building_layer._island_towns: snapshot.visibility[id] = 0
	for id: String in districts:
		snapshot.visibility[id] = 2
		snapshot.settlement_buildings[id] = {"Farm":1}
	map.apply_state(snapshot)
	var layer = map.building_layer
	var roads_by_town := {}
	var connected := true
	var branch_count := 0
	var textured := true
	var cursor := 0
	var arrays: Array = layer._lane_layer.mesh.surface_get_arrays(0)
	var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	for street: Dictionary in layer.local_lanes:
		var points: PackedVector2Array = street.points
		var id: String = street.province
		var station := 0.0
		if not roads_by_town.has(id):
			connected = connected and terminals.has(id) and points[0].distance_to(terminals[id]) < .0003
			roads_by_town[id] = points
		else:
			var main: PackedVector2Array = roads_by_town[id]
			var junction := main.find(points[0])
			connected = connected and junction > 0
			for i in range(1, junction + 1):
				station += main[i-1].distance_to(main[i])
			branch_count += 1
		for i in points.size():
			if i > 0: station += points[i-1].distance_to(points[i])
			textured = textured and uv[cursor].distance_to(Vector2(-1,station)) < .0002
			textured = textured and uv[cursor+1].distance_to(Vector2(1,station)) < .0002
			cursor += 2
	check(roads_by_town.size() == terminals.size() and terminals.size() == 494 and connected,
			"each town's first occupied lot connects to its intercity road terminal")
	check(branch_count > 0, "side streets serve occupied addresses even before the twelfth plot")
	check(textured and cursor == uv.size(), "road texture distance runs continuously through every lane and fork")
	var existing: Dictionary = layer.placements
	var campuses := snapshot.duplicate(true)
	for id: String in districts:
		campuses.settlement_buildings[id].Academy = 1
		campuses.settlement_buildings[id].Fort = 1
		campuses.settlement_buildings[id].Courthouse = 1
	map.apply_state(campuses)
	var plots: Dictionary = layer.placements
	var all_valid := layer._academies.mesh != null
	for id: String in districts:
		var rows: Array = plots.get(id,[])
		all_valid = all_valid and rows.size() == 3 and rows.has(existing[id][0]) and map.forts.completed.has(id)
		var slots := {}
		for row: Dictionary in rows:
			all_valid = all_valid and not slots.has(row.slot)
			slots[row.slot] = true
			if row.kind == "Academy":
				for corner: Vector2 in corners(row):
					all_valid = all_valid and map.data.pick(corner) == id
	check(all_valid, "Academies fit every district without moving existing buildings")
	map.apply_state(snapshot)
	check(layer._academies.mesh == null and layer.placements == existing, "removing academies restores earlier lots")
	map.apply_state(base)


func validate_new_districts(map, base: Dictionary, districts: Dictionary, id: String) -> void:
	var icons = preload("res://ui/japan_building_icons.gd")
	var layer = map.building_layer
	var all_kinds: Array = icons.SHAPES.keys()
	var unique := {}
	for kind: String in all_kinds:
		var texture: Texture2D = icons.texture(kind)
		if texture == null: continue
		var art := texture.get_image()
		if art != null and art.get_used_rect().has_area():
			unique[hash(art.get_data())] = true
	check(all_kinds.size() == 39 and unique.size() == 39, "38 building icons plus the road upgrade icon")
	# Coastal projects, mines and irrigation have separate, site-specific geometry.
	for kind: String in ["Harbor","Artificial Island","River Dam","Irrigated Rice","Mine","Road","Fort"]:
		all_kinds.erase(kind)
	var trial := fixture_snapshot(base,id,all_kinds,1)
	map.apply_state(trial)
	var first: Array = layer.placements.get(id,[])
	check(first.size() == 32, "all 32 in-town buildings get a primary plot alongside the separate fort")
	validate_plots(map,id,first,"all Japanese buildings")
	check(layer._annexes.mesh != null and layer._annexes.mesh.surface_get_array_len(0) == 19*4,
			"new district models draw as one quad per site in a single batch")
	var atlas: Image = layer._annexes.texture.get_image()
	var tiles := {}
	for i in 19:
		var art := atlas.get_region(Rect2i(i%4*96,floori(i/4.)*96,96,96))
		if art.get_used_rect().has_area(): tiles[hash(art.get_data())] = true
	check(tiles.size() == 19,"all new buildings have distinct nonempty overhead models")
	var complete := true
	# All precomputed layouts fit every primary, even at full saturation.
	var levels: Dictionary = {}
	for kind: String in all_kinds: levels[kind] = 4 if kind != "Academy" else 1
	for district: String in districts:
		var plots: Array = layer._objects(district,levels)
		var primary := {}
		var occupied := {}
		for plot: Dictionary in plots:
			if plot.primary: primary[plot.kind] = true
			occupied[plot.slot] = true
		complete = complete and primary.size() == 32 and occupied.size() == 56 and plots.size() == 56
	check(complete, "all 494 Japanese districts have unique main sites and cap expansions at 56")
	map.apply_state(fixture_snapshot(base,id,all_kinds,20))
	var full: Array = layer.placements.get(id,[])
	for plot: Dictionary in first: check(full.has(plot),"stable primary plot for " + plot.kind)
	validate_plots(map,id,full,"saturated Japanese district")
	trial.visibility[id] = 1
	map.apply_state(trial)
	check(layer._annexes.mesh == null and layer._academies.mesh == null,
			"the fog clears both extra building batches")
	map.apply_state(base)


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
	var base_kinds: Array = Native.read_json("res://data/content/trade_type_1.json").buildings.keys()
	base_kinds.sort()
	for scenario: String in ["japan_1400", "world_1400", "north_america"]:
		var kinds := base_kinds.duplicate()
		if scenario=="japan_1400":
			kinds.erase("Mine")
			kinds.erase("Fort") # Dedicated site covered by regression_japan_forts.gd.
		var entries: Array = app.scenarios.filter(func(row): return row.id == scenario)
		if entries.is_empty() and scenario != "japan_1400":
			print("Not enabled on this branch: ",scenario)
			continue
		var entry: Dictionary = entries[0]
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
		if scenario == "japan_1400":
			validate_japanese_approaches(map, original, districts)
			validate_new_districts(map,original,districts,id)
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
			var town_lanes: int = layer.local_lanes.filter(func(lane):return lane.province==id).size() if scenario=="japan_1400" else int(layer.local_lane_count)
			check(town_lanes <= 2, scenario + " development uses at most two shared lanes per town")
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
		if scenario == "japan_1400":
			check(layer._smoke.mesh == null and not layer._smoke.visible, "hidden workshops never emit smoke")
		else:
			check(layer._smoke == null, "other maps have no chimney layer")
		map.apply_state(fixture_snapshot(original, id, kinds, 20))
		check(layer.placements == stable, scenario + " re-observation restores exactly the same plots")
		if scenario == "japan_1400":
			layer.set_smoke_zoom(16.)
			check(layer._smoke.visible and layer._smoke.mesh.surface_get_array_len(0) == 8, "one town has at most two subtle workshop plumes")
			layer.set_smoke_zoom(3.)
			check(not layer._smoke.visible, "strategic zoom hides smoke")
			map.apply_state(fixture_snapshot(original, id, ["Farm","Market"], 4))
			check(layer._smoke.mesh == null, "farms and markets have no chimney animation")
			layer.set_smoke_zoom(map.zoom)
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
			world.provinces[id].buildings.Fort = 1
			world.provinces[id].development.Infrastructure = 10
			if await restore(world, entry):
				check(layer.placements.get(id, []).size() == (kinds.size()-1)*4+1 and map.forts.completed.has(id), "Mine and fort have separate sites, Courthouse stays capped")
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
