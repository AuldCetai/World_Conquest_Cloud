extends SceneTree
# Exercise the small native owner patch path with known land and compare it
# with a full redraw after every transfer, including small offshore islands.
var failures := 0
var checks := 0

func check(ok: bool, what: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ", what)
		failures += 1

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	for i in 4: await process_frame
	app._show_setup()
	for i in 3: await process_frame
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	for i in 5: await process_frame
	app._pause_clock()
	var map = app.world_map
	var mini = app.minimap
	var state: Dictionary = app.state.duplicate()
	var original: Dictionary = state.territory_owner
	var samples := PackedStringArray(["JPN-000565",state.countries.JASH.capital])
	var regions := {}
	for id: String in map.data.province_ids:
		var region: String = map.data.provinces[id].get("region_pack","")
		if region in ["ming","korea","ryukyu"] and not regions.has(region) and not map.data.is_water(id) and int(state.visibility.get(id,0))==2:
			samples.append(id)
			regions[region] = true
	check(regions.size()==3,"Expanded regions present")
	var old_builds: int = mini.partial_builds
	for id: String in samples:
		for owner in ["JASH" if original[id]!="JASH" else "JHOS",original[id]]:
			var prior: Dictionary = state.territory_owner
			var patch := {}
			patch[id] = owner
			state.territory_owner = prior.duplicate()
			state.territory_owner[id] = owner
			state._patch_base = {"territory_owner":prior}
			state.map_delta = {"territory_owner":patch}
			map.focus_province(id, 20.)
			var prior_layouts: int = map.overlay_layer.country_label_builds
			map.apply_state(state)
			for i in 2: await process_frame
			check(map.overlay_layer.country_label_builds==prior_layouts, "No country text layout at province zoom")
			map.focus_province(id, 1.)
			for i in 2: await process_frame
			check(map.overlay_layer.country_label_builds==prior_layouts+1, "Country text updated on zoom out")
			check(map.data.owner(id)==owner,"Updated owner "+id)
			check(mini._raster.get_data()==mini._rasterize_overview(map.data).get_data(),"Identical minimap pixels "+id)
			var labels: Dictionary = map.overlay_layer.country_centers.duplicate(true)
			map.overlay_layer._country_cache.clear()
			map.overlay_layer.rebuild_country_centers()
			check(labels==map.overlay_layer.country_centers,"Unchanged country label layout "+id)
			var edges: PackedVector2Array = map.border_layer.nation_lines.duplicate()
			map.border_layer._has_batches = false
			map.border_layer.rebuild()
			check(edges == map.border_layer.nation_lines,"Identical country borders "+id)
	check(mini.partial_builds-old_builds==2*samples.size(),"Every transfer updated the minimap locally")
	check_scenery(map, state)
	print("Camera transfer checks ",checks," across ",samples," failures ",failures)
	quit(1 if failures else 0)

# A completion and a road change can be delivered in the same frame.
# Check the actual layer states after adding and undoing a mixed patch.
func check_scenery(map, state: Dictionary) -> void:
	var road: String = map.bridge_layer.records[0].province
	var dam := ""
	var mine := ""
	for id: String in map.data.province_ids:
		if int(state.visibility.get(id,0)) != 2 or not id.begins_with("JPN-"): continue
		if dam.is_empty() and map.waterworks.has_site(id) and not map.waterworks.drawings.has(id): dam = id
		if mine.is_empty() and map.mines.has_site(id) and not map.mines._active.has(id): mine = id
	check(not dam.is_empty() and not mine.is_empty(), "Available stream and mine sites")
	if dam.is_empty() or mine.is_empty(): return
	var original: Dictionary = state.settlement_buildings
	var roads: Dictionary = state.road_upgrades
	var previous: String = map.bridge_layer.styles[road]
	var fort := "JPN-000632"
	var had_fort: bool = map.forts.completed.has(fort)
	var updates := {}
	for id: String in [dam,mine,fort]: updates[id] = original.get(id,{}).duplicate()
	updates[dam]["River Dam"] = 1
	updates[dam]["Irrigated Rice"] = 1
	updates[mine]["Mine"] = 1
	updates[fort]["Fort"] = 0 if had_fort else 1
	map.focus_position(Vector2(2390,1690),20.)
	for adding in [true,false]:
		var next := original.duplicate()
		if adding: next.merge(updates,true)
		var upgrades := roads.duplicate()
		if adding: upgrades[road] = 2
		var road_patch := {}
		road_patch[road] = upgrades.get(road)
		var changes := {}
		for id: String in updates: changes[id] = next.get(id)
		state._patch_base = {"settlement_buildings":state.settlement_buildings,"road_upgrades":state.road_upgrades}
		state.map_delta = {"settlement_buildings":changes,"road_upgrades":road_patch}
		state.road_upgrades = upgrades
		state.settlement_buildings = next
		map.apply_state(state)
		check(map.bridge_layer.styles[road] == ("imperial" if adding else previous),"Bridge tracks upgrade")
		check(map.waterworks.drawings.has(dam)==adding,"Dam visibility")
		check(map.mines._active.has(mine)==adding,"Mine visibility")
		check(map.forts.completed.has(fort)==(adding!=had_fort),"Fort visibility")
