extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const PID := "JPN-000519"
var checks := 0
var failures: Array[String] = []
var output_dir := "user://japan_bridge_qa"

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
	root.size = Vector2i(1400,900)
	var map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_preset(Control.PRESET_TOP_LEFT)
	map.size = Vector2(root.size)
	await process_frame
	var folder := "res://data/scenarios/japan_1400/"
	check(map.load_scenario(folder+"map.json",folder+"polygons.json"), "real Japan map loads")
	map.set_display_options({"show_country_names":false,"show_armies":false})
	var request := Native.rules()
	request.map_json = FileAccess.get_file_as_string(folder+"map.json")
	request.country = "JASH"
	request.seed = 235
	check(Native.invoke("start",request).get("ok",false), "real Japan campaign starts")
	Native.invoke("developer_option",{"option":"reveal_map","enabled":true})
	var base := Native.invoke("snapshot")
	map.apply_state(base)
	var layer = map.bridge_layer
	var baked_bridges: Array = Native.read_json(folder+"bridges.json").bridges
	check(not baked_bridges.is_empty() and layer.bridge_count == baked_bridges.size() and layer.data_loads == 1, "every baked crossing loads once")
	var crossing: Dictionary = {}
	var local_decks := 0
	var missed := 0
	for row: Dictionary in layer.records:
		if row.province == PID:
			local_decks += 1
			if "outlet-biwa" in row.river_ids and row.bank_span > 0 and not row.deck_paths.is_empty():
				crossing = row
		for hit: Array in row.crossings:
			var point := Vector2(hit[0], hit[1])
			var nearest := INF
			for path: Array in row.deck_paths:
				for i in range(1, path.size()):
					var a := Vector2(path[i - 1][0], path[i - 1][1])
					var b := Vector2(path[i][0], path[i][1])
					nearest = minf(nearest, point.distance_to(Geometry2D.get_closest_point_to_segment(point, a, b)))
			if nearest > .001:
				missed += 1
	check(missed == 0, "every measured river crossing lies on its float32 deck")
	check(not crossing.is_empty(), "the road across Biwa's natural outlet at Otsu has a measured deck")
	if crossing.is_empty():
		map.free()
		quit(1)
		return
	map.zoom = 16.0
	map.offset = map.size*.5 - Vector2(crossing.point[0],crossing.point[1])*map.zoom
	map._apply_camera()
	var previous_style := ""
	var previous_builds := -1
	var images: Array[Image] = []
	for level: int in [0,2,3,5,6,9,10,20]:
		var snapshot: Dictionary = base.duplicate(true)
		snapshot.settlement_development[PID] = level
		var plans_before: int = layer.deck_builds
		map.apply_state(snapshot)
		check(layer.deck_builds - plans_before <= local_decks, "one development change rebuilds only the affected decks")
		var expected := "stone" if level>=10 else "mixed" if level>=6 else "timber" if level>=3 else "wood"
		check(layer.bridge_style(PID) == expected and layer.is_stone(PID) == (level>=10), "live threshold%d chooses%s" % [level,expected])
		if previous_style == expected:
			check(layer.mesh_builds == previous_builds, "same material tier never rebuilds geometry")
		previous_style = expected
		previous_builds = layer.mesh_builds
		map.apply_state(snapshot)
		check(layer.mesh_builds == previous_builds, "identical daily snapshot returns without rebuilding")
		if level in [2,3,6,10] and DisplayServer.get_name() != "headless":
			await settle()
			RenderingServer.force_draw(false)
			var image := root.get_texture().get_image().get_region(Rect2i(Vector2i(root.size/2)-Vector2i(100,75),Vector2i(200,150)))
			images.append(image)
			check(image.save_png(output_dir.path_join("Otsu-%s.png" % expected)) == OK, "actual16x%s close-up saves" % expected)
	var hidden: Dictionary = base.duplicate(true)
	hidden.settlement_development[PID] = 50
	hidden.visibility[PID] = 1
	map.apply_state(hidden)
	check(layer.bridge_style(PID) == "wood" and not layer.is_stone(PID), "recalled province ignores supplied hidden development")
	var fog1: int = layer.displayed_bridges
	hidden.visibility[PID] = 0
	map.apply_state(hidden)
	check(layer.displayed_bridges < fog1 and layer.bridge_style(PID) == "wood", "unexplored province hides bridges and never exposes stone")
	var former_development: Dictionary = hidden.settlement_development.duplicate()
	var other: Dictionary = base.duplicate(true)
	other.player_tag = "OTHER"
	other.settlement_development = {}
	map.apply_state(other)
	check(layer.bridge_style(PID) == "wood", "observer change does not reuse former visible development")
	check(hidden.settlement_development == former_development, "observer switch preserves the caller's previous snapshot")
	map.apply_state(base)
	var builds: int = layer.mesh_builds
	for zoom: float in [1.0,2.0,2.5,4.0,6.0,8.0,16.0]:
		map.zoom = zoom
		map._apply_camera()
		check(layer.mesh_builds == builds, "zoom only changes LOD")
		check(layer.visible == map.road_layer.visible, "roads and their decks fade at the same zoom")
	check(layer.modulate.a == 1.0, "high zoom propagates opaque bridge objects")
	for mode: String in ["Trade goods","Development","Unrest"]:
		map.set_map_mode(mode)
		check(not layer.visible, "analytic mode%s hides bridges" % mode)
	map.set_map_mode("Political")
	check(layer.visible, "political mode restores bridges")
	var compact := Native.invoke("advance",{"days":1,"compact_snapshot":true})
	check(compact.get("ok",false) and compact.has("settlement_development"), "real compact snapshot supplies the live three-field sum")
	map.apply_state(compact)
	check(layer.is_stone(PID) == (int(compact.settlement_development.get(PID,0))>=10), "bridge agrees with actual compact simulation data")
	request.save_json = Native.invoke_raw("save")
	var restored := Native.invoke("load",request)
	check(restored.get("ok",false), "unedited actual native save reloads")
	var style: String = layer.bridge_style(PID)
	map.apply_state(restored)
	check(layer.bridge_style(PID) == style, "native save/load retains actual visible material")
	var arrays: Array = layer.get_child(0).mesh.surface_get_arrays(0)
	var vertices: PackedVector2Array = arrays[Mesh.ARRAY_VERTEX]
	var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var valid := true
	for point: Vector2 in vertices:
		valid = valid and point.is_finite()
	for index: int in indices:
		valid = valid and index>=0 and index<vertices.size()
	check(valid and layer.debug_stats().draw_calls == 1, "one retained batch has finite geometry and valid GPU indices")
	var stats: Dictionary = layer.debug_stats()
	if images.size() == 4:
		var contact := Image.create_empty(800,150,false,Image.FORMAT_RGBA8)
		for index in range(4):
			contact.blit_rect(images[index],Rect2i(0,0,200,150),Vector2i(index*200,0))
		check(contact.save_png(output_dir.path_join("Otsu-negy-hid.png")) == OK, "same-camera four-material comparison saves without resampling")
	for scenario: String in ["world_1400","north_america"]:
		map.zoom = 1
		var path := "res://data/scenarios/%s/" % scenario
		check(map.load_scenario(path+"map.json",path+"polygons.json"), scenario+" actual map loads")
		check(not layer.active and layer.data_loads == 0 and layer.get_child_count()==0, scenario+" does not load Japan bridge data")
		await settle()
	var report := {"ok":failures.is_empty(),"checks":checks,"failures":failures,"gpu":stats,"renderer":RenderingServer.get_video_adapter_name()}
	var file := FileAccess.open(output_dir.path_join("japan-bridges-qa.json"),FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(report,"\t"))
	map.free()
	print("%s %d bridge checks; %s" % ["PASS" if failures.is_empty() else "FAIL",checks,stats])
	quit(0 if failures.is_empty() else 1)
