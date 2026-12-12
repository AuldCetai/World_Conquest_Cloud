extends SceneTree

const Native = preload("res://ui/native_campaign.gd")
const MAP := "res://data/scenarios/japan_1400/map.json"
var checks := 0
var failures := PackedStringArray()

func _initialize() -> void:
	call_deferred("_verify")

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures.append(message)
		printerr("FAIL ", message)

func check_mesh(batch: MeshInstance2D, id: String, map: WCWorldMap, level: int) -> bool:
	if not is_instance_valid(batch):
		return false
	var arrays := batch.mesh.surface_get_arrays(0)
	var positions: PackedVector2Array = arrays[Mesh.ARRAY_VERTEX]
	var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	var site: Array = map.overlay_layer.settlement_site(id)
	var anchor := Vector2(site[2], site[3])
	for i in range(0, positions.size(), 4):
		if positions[i].is_equal_approx(anchor):
			return level < 0 or uvs[i].is_equal_approx(Vector2(2 * level, 2 * map.overlay_layer.settlement_variant(id)))
	return false

func _verify() -> void:
	var args := Native.rules()
	args.map_json = FileAccess.get_file_as_string(MAP)
	args.country = "JASH"
	args.seed = 2026
	var state := Native.invoke("start", args)
	if not state.get("ok", false) or not state.has("settlement_development"):
		printerr("FAIL Native settlement state missing")
		quit(1)
		return
	var map: WCWorldMap = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	check(map.load_scenario(MAP, MAP.get_base_dir().path_join("polygons.json")), "Japan geometry loads")
	map.apply_state(state)
	var cap := str(state.countries.JASH.capital)
	var cap_level := int(state.settlement_development[cap])
	var inspected := Native.invoke("inspect", {"province": cap})
	var dev: Dictionary = inspected.province.development
	check(cap_level == int(dev.Agriculture + dev.Commerce + dev.Infrastructure), "levels match province inspector")
	var town := ""
	for id: String in state.settlement_development:
		if id != cap and map.data.owner(id) == "JASH":
			town = id
			break
	if town.is_empty():
		printerr("FAIL Could not find a second owned Japanese location")
		quit(1)
		return
	var overlay := map.overlay_layer
	var atlas: Image = overlay.settlement_atlas.get_image()
	var cell := atlas.get_width() / 4
	check(cell > 0 and atlas.get_height() == 8 * cell, "four stages for all four pairs of overhead town / capital layouts")
	var designs := {}
	for row in 8:
		for column in 4:
			var tile := atlas.get_region(Rect2i(column * cell, row * cell, cell, cell))
			designs[tile.get_data().hex_encode().sha256_text()] = true
	check(designs.size() == 32, "all settlement layout and development combinations have distinct artwork")
	var layouts := {}
	for id: String in state.settlement_development:
		layouts[int(overlay.settlement_variant(id)) >> 3] = true
	check(layouts.size() == 4, "multiple layouts distributed across actual visible provinces")
	var original_variants := {}
	for id: String in state.settlement_development:
		original_variants[id] = overlay.settlement_variant(id)
	check(check_mesh(overlay.capital_batch, cap, map, cap_level), "capital level reaches its own mesh")
	check(check_mesh(overlay.location_batch, town, map, -1) and not check_mesh(overlay.location_batch, cap, map, -1), "towns and capitals have distinct footprints")
	var eligible := 0
	for id: String in map.data.province_ids:
		if state.visibility[id] == 2 and map.data.provinces[id].habitable:
			eligible += 1
	check(eligible == state.settlement_development.size(), "only visible habitable locations exported")
	var persistent_mesh: Mesh = overlay.location_batch.mesh
	map.apply_state(Native.invoke("snapshot"))
	map.focus_province(cap, 12.0)
	check(overlay.location_batch.mesh == persistent_mesh, "unchanged snapshots and camera moves retain meshes")
	map.set_display_options({"show_armies": false, "show_country_names": false, "show_locations": false})
	check(not overlay.location_batch.visible and overlay.capital_batch.visible, "town/capital toggles independent")
	map.apply_state({"map_markers": []})
	var graphical := DisplayServer.get_name() != "headless"
	var samples := {}
	var levels: Dictionary = state.settlement_development.duplicate()
	for level: int in [0, 1, 2, 3, 5, 6, 9, 10, 11, 40]:
		levels[cap] = level
		map.apply_state({"settlement_development": levels.duplicate()})
		check(check_mesh(overlay.capital_batch, cap, map, level), "mesh updates at level %d" % level)
		if graphical:
			await process_frame
			await RenderingServer.frame_post_draw
			var screen := root.get_texture().get_image()
			var site: Array = overlay.settlement_site(cap)
			var center := Vector2i(map.world_to_screen(Vector2(site[2], site[3])) + map.global_position)
			var crop := screen.get_region(Rect2i(center - Vector2i(44, 44), Vector2i(88, 88)))
			samples[level] = crop.get_data()
	if graphical:
		for pair in [[0, 1], [1, 2], [2, 3], [5, 6], [9, 10], [10, 11], [11, 40]]:
			check(samples[pair[0]] != samples[pair[1]], "rendered capital changes at %s" % str(pair))
	var visibility: Dictionary = state.visibility.duplicate()
	visibility[cap] = 1
	map.apply_state({"visibility": visibility})
	check(not check_mesh(overlay.capital_batch, cap, map, -1), "fog hides settlement")
	map.apply_state({"visibility": state.visibility, "countries": {"JASH": {"capital": town}}})
	check(check_mesh(overlay.capital_batch, town, map, -1) and check_mesh(overlay.location_batch, cap, map, -1), "capital relocation switches both sprite families")
	# Preserve exact JSON integers and checksums from a normal save. Give every
	# province the same three development components, then load through the game.
	var development := RegEx.new()
	development.compile('"development":\\{"Agriculture":[0-9]+,"Commerce":[0-9]+,"Infrastructure":[0-9]+\\}')
	args.save_json = development.sub(Native.invoke_raw("save"), '"development":{"Agriculture":2,"Commerce":3,"Infrastructure":5}', true)
	var restored := Native.invoke("load", args)
	check(restored.get("ok", false) and restored.get("settlement_development", {}).get(cap) == 10, "save/load derives upgraded artwork from actual development")
	if restored.get("ok", false):
		map.apply_state(restored)
		check(check_mesh(overlay.capital_batch, cap, map, 10), "loaded capital uses restored level")
		check(restored.settlement_layout_seed == args.seed and original_variants.keys().all(func(id): return original_variants[id] == overlay.settlement_variant(id)), "save/load preserves every footprint and orientation")
	var without_seed := RegEx.new()
	without_seed.compile('"settlement_layout_seed":[0-9]+,')
	args.save_json = without_seed.sub(args.save_json, "")
	var legacy := Native.invoke("load", args)
	check(legacy.get("ok", false) and legacy.get("settlement_layout_seed") == 0, "pre-settlement saves get a stable layout")
	args.erase("save_json")
	args.seed = 2027
	var replay := Native.invoke("start", args)
	map.apply_state(replay)
	check(replay.get("settlement_layout_seed") == args.seed and original_variants.keys().any(func(id): return original_variants[id] != overlay.settlement_variant(id)), "new campaign seeds change village plans")
	for scenario: String in ["world_1400", "north_america"]:
		var folder := "res://data/scenarios/" + scenario
		args.erase("save_json")
		args.map_json = FileAccess.get_file_as_string(folder.path_join("map.json"))
		args.country = "SWED" if scenario == "world_1400" else "AZTE"
		var other := Native.invoke("start", args)
		check(other.get("ok", false) and not other.has("settlement_development"), scenario + " keeps its usual snapshot")
		check(map.load_scenario(folder.path_join("map.json"), folder.path_join("polygons.json")), scenario + " map loads")
		map.apply_state(other)
		check(overlay.settlement_atlas == null and overlay.capital_batch.texture == overlay.sprite_cache.capital and overlay.location_batch.texture == overlay.sprite_cache.location, scenario + " keeps original city and capital markers")
	print("PASS" if failures.is_empty() else "FAIL", " settlement regression (", checks, " checks)")
	quit(0 if failures.is_empty() else 1)
