extends "res://tools/regression_merchant_seas.gd"
## Disposable campaign. Run with --smoke and optionally --qa-output=ABSOLUTE_DIRECTORY.
## Exercises real province visibility, motion settings and partial rebuilds.
const PORT := "JPN-000391"

func count_ports(life: Node2D) -> int:
	var total := 0
	for page in life.pages.values(): total += page.multimesh.instance_count
	return total

func run() -> void:
	root.content_scale_size = Vector2i(1280,720)
	root.size = root.content_scale_size
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	await process_frame
	map.show_preview = false
	for row: Dictionary in Native.read_json("res://data/scenarios/index.json").scenarios:
		if row.id == "japan_1400": entry = row
	if not check(map.load_scenario(entry.map,entry.polygons),"Load map"):
		quit(1)
		return
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(entry.map)
	rules.country = "JJOS"
	rules.seed = 235
	rules.default_reveal_map = true
	var scene := Native.invoke("start",rules)
	if not check(scene.get("ok",false),"Start campaign"):
		quit(1)
		return
	var saved := Native.invoke_raw("save")
	map.apply_state(scene)
	map.set_display_options({"show_country_names":false,"show_locations":true,"show_armies":false,"show_capitals":false})
	map.set_weather_enabled(false)
	map.set_closeup(true)
	map.set_borders_only(true)
	traffic = map._merchant_seas
	var ports = map.harbor_layer
	var life = ports._life
	var site := Vector2.ZERO
	for row in ports.records:
		if row.province == PORT:
			site = Vector2(row.point[0], row.point[1])
			break
	check(site != Vector2.ZERO and ports.levels.has(PORT), "Opening port at Kobe")
	focus_at(site,24.)
	var original := count_ports(life)
	check(original > 0 and original <= ports.levels.size(), "At most one scene per visible harbor")
	map.set_visual_effects_enabled(false)
	check(not life.visible and not traffic.fleet.visible and not ports._fishing.visible, "Reduced motion hides decorative traffic")
	var layers := [map.atmosphere_layer.material, map._ming_relief._ink, map._frontier_relief._shore]
	layers.append_array(map.background_layer._regions._materials)
	map.set_map_mode("Trade goods")
	focus_at(Vector2(-1330,1658),12.)
	for m in layers:
		check(m.get_shader_parameter("wave_motion")==false, "Waves stay off after mode and zoom change")
	map.set_map_mode("Political")
	map.set_visual_effects_enabled(true)
	focus_at(site,24.)
	check(life.visible and traffic.fleet.visible and ports._fishing.visible,"Motion restores vessels and quays")
	for m in layers:
		check(m.get_shader_parameter("wave_motion")==true, "Water motion restored")
	map.set_closeup(false)
	check(not life.visible,"Classic view hides close-up details")
	map.set_closeup(true)
	check(life.visible,"Detailed view restores the quays")
	var old_pages: int = ports.page_builds
	var buildings: Dictionary = scene.settlement_buildings.duplicate(true)
	buildings[PORT].Harbor = 10
	var state := {"player_tag":"JJOS","settlement_buildings":buildings}
	ports.apply_snapshot(state,true)
	check(ports.page_builds == old_pages+1, "One page upload for one upgrade")
	ports.apply_snapshot(state,true)
	check(ports.page_builds == old_pages+1, "No repeat upload for identical sight")
	life._art.set_shader_parameter("preview_clock",28.)
	map.atmosphere_layer.set_wave_preview(true,17.)
	await settle()
	await capture("Kobe")
	var sight: Dictionary = map.data.visibility
	map.data.visibility = sight.duplicate()
	map.data.visibility[PORT] = 1
	ports.apply_snapshot(state,true)
	check(not ports._plans.has(PORT) and not ports._fishing.shown.has(PORT), "Fog hides the port and its boats")
	check(count_ports(life)==original-1, "Fog hides the port workers and gull")
	map.data.visibility = sight
	buildings[PORT]["Artificial Island"] = 1
	ports.apply_snapshot(state,true)
	check(count_ports(life)==original-1 and ports._plans[PORT].island, "No jetty workers on artificial island")
	ports.apply_snapshot(scene,true)
	check(count_ports(life)==original, "Removing island restores jetty")
	map.data.visibility = sight.duplicate()
	map.data.visibility[traffic.seas[1]] = 0
	traffic.refresh(map.data,ports.levels,true)
	check(traffic._status.get_pixel(1,0).r==0. and traffic._status.get_pixel(0,0).r==0., "Hidden water and external routes")
	map.data.visibility = sight
	traffic.refresh(map.data,ports.levels,true)
	check(traffic._status.get_pixel(1,0).r>0. and traffic._status.get_pixel(0,0).r>0., "Reopen after sight change")
	chart = traffic.fleet.material.get_shader_parameter("tracks").get_image()
	focus_at(target(2,.19),23.)
	await settle()
	await capture("Voyage")
	check(saved == Native.invoke_raw("save"), "No effect on the simulation or RNG")
	map.queue_free()
	await process_frame
	print("Quays and water ", checks, " checks, ", failures," failures")
	quit(1 if failures>0 else 0)
