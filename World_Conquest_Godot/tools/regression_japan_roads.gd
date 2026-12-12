extends SceneTree
## Offline topology/footprint QA runs in prepare_japan_roads.py. This verifies
## the real map adapter, retained GPU geometry, LOD, modes and campaign isolation.
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures: Array[String] = []
var output_dir := "user://japan_roads_qa"
var stats: Dictionary = {}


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


func run() -> void:
	root.size = Vector2i(1400, 900)
	var map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_preset(Control.PRESET_TOP_LEFT)
	map.size = Vector2(root.size)
	await process_frame
	var path := "res://data/scenarios/japan_1400/"
	check(map.load_scenario(path + "map.json", path + "polygons.json"), "real Japan geometry loads")
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(path + "map.json")
	rules.country = "JASH"
	rules.seed = 235
	var snapshot := Native.invoke("start", rules)
	check(snapshot.get("ok", false), "real Japan campaign starts")
	Native.invoke("developer_option", {"option": "reveal_map", "enabled": true})
	snapshot = Native.invoke("snapshot")
	map.apply_state(snapshot)
	var layer = map.road_layer
	var roads := Native.read_json(path + "roads.json")
	var sites := Native.read_json(path + "settlement_sites.json")
	stats = layer.debug_stats()
	check(stats.active and stats.mesh_builds == 1 and stats.data_loads == 1, "Japan loads and builds retained road geometry exactly once")
	check(stats.roads == roads.edges.size() and stats.points > 0 and stats.draw_calls == 2, "all baked roads render in exactly two draws")
	var nodes := {}
	var links := {}
	for node: Dictionary in roads.nodes:
		nodes[node.id] = node
		links[node.id] = []
	for edge: Dictionary in roads.edges:
		links[edge.from].append(edge.to)
		links[edge.to].append(edge.from)
	var complete := true
	for id: String in sites:
		complete = complete and nodes.has(id) and nodes[id].kind == "town" and not links.get(id, []).is_empty()
		if nodes.has(id):
			complete = complete and absf(float(nodes[id].point[0]) - float(sites[id][2])) < .00002 and absf(float(nodes[id].point[1]) - float(sites[id][3])) < .00002
	check(complete and sites.size() == 494, "all494 exact rendered town anchors are connected terminals")
	var partitions := {}
	var networks := {}
	for id: String in nodes:
		if partitions.has(id):
			continue
		var group := partitions.size()
		var todo: Array = [id]
		while not todo.is_empty():
			var current: String = todo.pop_back()
			if partitions.has(current):
				continue
			partitions[current] = group
			todo.append_array(links[current])
	for id: String in nodes:
		var mass := str(nodes[id].landmass)
		if networks.has(mass):
			complete = complete and networks[mass] == partitions[id]
		else:
			networks[mass] = partitions[id]
	check(complete and networks.size() == 33 and roads.ports.size() == 33, "each occupied landmass has one connected network and a dry port terminus")
	var vertices := 0
	var triangles := 0
	var finite := true
	for batch: MeshInstance2D in layer.get_children():
		var arrays: Array = batch.mesh.surface_get_arrays(0)
		var points: PackedVector2Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		vertices += points.size()
		triangles += indices.size() / 3
		for point: Vector2 in points:
			finite = finite and point.is_finite()
		for index: int in indices:
			finite = finite and index >= 0 and index < points.size()
		var bounded := true
		var offset := 0
		var caps := {}
		for edge: Dictionary in roads.edges:
			var radius: float = float(edge.width_map_units) * .5 + (.06 if batch.name == "RoadShoulders" else 0.0)
			for coordinate: Array in edge.points:
				var center := Vector2(float(coordinate[0]), float(coordinate[1]))
				bounded = bounded and points[offset].distance_to(center) <= radius + .0003 and points[offset + 1].distance_to(center) <= radius + .0003
				offset += 2
			for coordinate: Array in [edge.points[0], edge.points[-1]]:
				var center := Vector2(float(coordinate[0]), float(coordinate[1]))
				caps[center] = maxf(radius, float(caps.get(center, 0)))
		for center: Vector2 in caps:
			for index in range(10):
				bounded = bounded and points[offset + index].distance_to(center) <= float(caps[center]) + .0003
			offset += 10
		check(bounded and offset == points.size(), str(batch.name) + " all GPU strip/cap corners stay within the baked dry capsule radius")
	check(finite and vertices == stats.vertices and triangles == stats.triangles, "actual GPU arrays are finite and have valid indices")
	check(triangles == 2 * (2 * (int(stats.points) - int(stats.roads)) + 8 * roads.nodes.size()), "each adjacent sample pair has exactly two gap-free strip triangles plus shared round endpoints")
	check(triangles < 80000 and stats.mesh_bytes < 2500000, "shared strips reduce the former300k-triangle mesh below80k/2.5MB")
	var builds: int = layer.mesh_builds
	var batches: Array = layer.get_children()
	for zoom: float in [1.0,2.0,3.0,6.0,16.0]:
		map.zoom = zoom
		map._apply_camera()
		check(layer.mesh_builds == builds and layer.get_child(0) == batches[0] and layer.get_child(1) == batches[1], "zoom%s reuses both retained batches" % zoom)
	layer.set_zoom(1)
	check(not layer.visible, "strategic zoom hides subpixel roads")
	layer.set_zoom(3)
	check(layer.modulate.a > 0 and layer.modulate.a < .5 and layer.self_modulate.a == 1, "parent modulate propagates the actual LOD fade to both mesh children")
	layer.set_zoom(8)
	for mode: String in ["Political", "Provinces", "Ownership (polygons)", "Terrain", "Connections"]:
		map.set_map_mode(mode)
		check(layer.visible, mode + " allows roads")
	for mode: String in ["Trade goods", "Development", "Unrest", "Markets", "Religion"]:
		map.set_map_mode(mode)
		check(not layer.visible, mode + " stays unobstructed")
	map.apply_state(snapshot)
	check(layer.mesh_builds == builds, "repeated simulation snapshots never rebuild static roads")
	map.set_map_mode("Political")
	map.focus_province("JPN-000632", 8.0)
	map.set_display_options({"show_armies": false})
	await settle()
	while map.overlay_layer._static_label_budget != null:
		await process_frame
	if DisplayServer.get_name() != "headless":
		RenderingServer.force_draw(false)
		check(root.get_texture().get_image().save_png(output_dir.path_join("Japan-utak.png")) == OK, "live intercity-road picture saves")
	for scenario: String in ["world_1400", "north_america"]:
		map.zoom = 1.0
		var other := "res://data/scenarios/%s/" % scenario
		check(map.load_scenario(other + "map.json", other + "polygons.json"), scenario + " real geometry loads")
		check(not layer.active and layer.data_loads == 0 and layer.get_child_count() == 0 and layer.mesh_builds == 0, scenario + " never opens Japan road data or retains its GPU mesh")
		await settle()
	var report := {"ok": failures.is_empty(), "checks": checks, "failures": failures, "gpu": stats,
		"renderer": RenderingServer.get_video_adapter_name(), "display": DisplayServer.get_name()}
	var file := FileAccess.open(output_dir.path_join("japan-roads-godot-qa.json"), FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(report, "\t"))
	map.free()
	print("%s %d intercity-road checks; %s" % ["PASS" if failures.is_empty() else "FAIL", checks, stats])
	quit(0 if failures.is_empty() else 1)
