extends SceneTree
const Data = preload("res://map/map_data.gd")
const MODES = ["Political", "Provinces", "Terrain", "Vegetation", "Trade goods", "Areas", "Regions", "Connections", "Local Culture", "Primary Culture", "Religion", "Development", "Claims", "Authority", "Unrest", "Relations", "Economy", "Markets", "Roads"]
var checks := 0
var failures := 0
var results := {}
func _initialize() -> void:
	create_timer(240).timeout.connect(func(): printerr("Ambient probe watchdog"); quit(1))
	run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok: failures += 1; printerr("FAIL ", message)
func settle(frames := 5) -> void:
	for i in frames: await process_frame
func capture(path: String) -> Image:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	if not path.is_empty(): image.save_png(path)
	return image
func run() -> void:
	root.size = Vector2i(1400,900)
	var before := "--before" in OS.get_cmdline_user_args()
	var folder := "res://reports/ambient_v257/"
	DirAccess.make_dir_recursive_absolute(folder)
	var maps: Array = ["world_1400", "north_america"] if "--regional" in OS.get_cmdline_user_args() else ["japan_1400"]
	for mid: String in maps:
		var map = load("res://map/WorldMap.tscn").instantiate()
		root.add_child(map); map.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		check(map.load_scenario("res://data/scenarios/"+mid+"/map.json", "res://data/scenarios/"+mid+"/polygons.json"), mid+" full retained map loads")
		map.show_country_names = false; map.show_locations = false; map.show_armies = false; map.show_capitals = false
		var sight := {}
		for pid: String in map.data.province_ids: sight[pid] = 2
		map.apply_state({"visibility":sight})
		var ambient: Dictionary = Data.new()._read_json("res://data/scenarios/"+mid+"/scenery/ambient.json") if mid != "japan_1400" else {}
		var center := Vector2(1315,1778)
		if not ambient.is_empty():
			var p: Array = ambient.whale_pods[ambient.whale_pods.size()/2][0]
			center = Vector2(p[0],p[1])
		map.zoom = 6.; map.offset = Vector2(700,450)-center*map.zoom; map._apply_camera()
		await settle(12)
		for mode: String in ["Political", "Religion"]:
			map.set_map_mode(mode); await settle()
			await capture(folder+mid+"_"+mode.to_lower()+ ("_before.png" if before else "_after.png"))
		if before:
			map.queue_free(); await settle(); continue
		check(map.atmosphere_layer.visible and map.atmosphere_layer.material != null, mid+" water material available")
		check(map._passage != null and map._whales != null, mid+" ambient animals configured")
		check(map.carts.visible and map.carts.multimesh != null, mid+" retained road traffic configured")
		if map.atmosphere_layer.material == null or map._passage == null or map._whales == null:
			map.queue_free(); await settle(); continue
		var water_id: int = map.atmosphere_layer.material.get_instance_id()
		var river_ids := []
		for river in map.landscape_layer.get_children(): river_ids.append(river.get_instance_id())
		var mesh_ids := []
		for item in map.political_layer.province_meshes.values(): mesh_ids.append(item.mesh.get_instance_id())
		var enabled_everywhere := true
		var retained := true
		for mode: String in MODES:
			map.set_map_mode(mode); await settle(1)
			enabled_everywhere = enabled_everywhere and map.atmosphere_layer.visible and map._passage.visible and map._whales.visible and map.carts.visible
			retained = retained and map.atmosphere_layer.material.get_instance_id() == water_id
		check(enabled_everywhere, mid+" sea/birds/whales enabled in all 19 mapmodes")
		var now := []
		for item in map.political_layer.province_meshes.values(): now.append(item.mesh.get_instance_id())
		check(retained and now == mesh_ids, mid+" mode switches retain water and province meshes")
		check(map.carts.loads == 1, mid+" traffic waypoints uploaded once across mode changes")
		if mid != "japan_1400":
			check(map._passage._blossom == null and map._passage._regional, mid+" no transplanted Japan blossoms or flight coordinates")
			var altered: WCMapData = Data.new()
			altered.scenario = map.data.scenario.duplicate(true)
			altered.map_size = map.data.map_size
			check(preload("res://map/ambient_scenery_data.gd").load_for(altered).is_empty(), mid+" alternative polygon source rejects maintained placements")
			altered.set("regional_scenery_compatible",true)
			altered.scenario["name"] = "Custom edited chart"
			altered.map_size = map.data.map_size
			check(preload("res://map/ambient_scenery_data.gd").load_for(altered).is_empty(), mid+" edited/custom maps reject maintained-map placements")
			var boat_pid: String = ambient.fishing.keys()[0]
			map.show_locations = true
			var fishing = map.regional_scenery._fishing
			fishing.refresh(map.data,{boat_pid:10}); map.zoom = 12.; map._apply_camera()
			var boat_mesh_id: int = fishing.mesh.get_instance_id()
			var boat_modes := true
			for mode: String in MODES:
				map.set_map_mode(mode)
				boat_modes = boat_modes and fishing.is_visible_in_tree() and fishing.mesh.get_instance_id() == boat_mesh_id
			check(boat_modes,mid+" developed coastal fishing hulls retained across every mode (synthetic Harbor10 fixture)")
			map.data.visibility[boat_pid] = 1; fishing.refresh(map.data,{boat_pid:10})
			check(fishing.shown.is_empty(),mid+" no live harbor activity in fog")
			map.data.visibility[boat_pid] = 2; fishing.refresh(map.data,{})
			map.show_locations = false
			map.zoom = 6.; map._apply_camera()
		var rivers_now := []
		for river in map.landscape_layer.get_children(): rivers_now.append(river.get_instance_id())
		check(river_ids == rivers_now and not river_ids.is_empty() and map.landscape_layer.visible, mid+" animated rivers persist without rebuilding")
		check(map._passage.get_index() < map.fog_layer.get_index() and map._whales.get_index() < map.fog_layer.get_index(), mid+" scenery remains beneath fog and borders")
		map.set_map_mode("Religion"); map.atmosphere_layer.set_wave_preview(true, 10.); await settle()
		var image_a: Image = await capture("")
		map.atmosphere_layer.set_wave_preview(true, 18.); await settle()
		var image_b: Image = await capture("")
		check(image_a.get_data() != image_b.get_data(), mid+" real rendered animation advances in analytical mode")
		# Snapshot node handles and clocks to verify animals advance independently.
		map._whales.show_time(10.); var pos: Vector2 = map._whales._whales[map._whales._live[0]].position
		map._whales.show_time(18.); check(map._whales._whales[map._whales._live[0]].position != pos, mid+" whale route advances")
		map._passage.show_time(18.,.2); check(map._passage._birds.visible_instance_count > 0, mid+" visible bird batch populated")
		map.atmosphere_layer.set_wave_preview(true)
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		var frame_us := []
		await settle(30)
		for i in 60:
			var start := Time.get_ticks_usec(); await process_frame; frame_us.append(Time.get_ticks_usec()-start)
		frame_us.sort()
		results[mid] = {"frame_ms_median":frame_us[30]/1000.,"frame_ms_p95":frame_us[57]/1000.,"draw_calls":Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),"vram_bytes":Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED),"view_center":[center.x,center.y],"zoom":map.zoom}
		var retained_calls := Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		map.atmosphere_layer.hide(); map._passage.hide(); map._whales.hide(); map.carts.hide()
		await settle(30); frame_us.clear()
		for i in 60:
			var start := Time.get_ticks_usec(); await process_frame; frame_us.append(Time.get_ticks_usec()-start)
		frame_us.sort()
		results[mid]["fx_disabled_frame_ms_median"] = frame_us[30]/1000.
		results[mid]["fx_disabled_frame_ms_p95"] = frame_us[57]/1000.
		results[mid]["fx_draw_call_delta"] = retained_calls - Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		map.atmosphere_layer.show()
		# Unknown world locations stay exactly the same dark pixels with FX on/off.
		for pid: String in sight: sight[pid] = 0
		map.apply_state({"visibility":sight}); map.atmosphere_layer.set_wave_preview(true,10.); map._passage.hide(); map._whales.hide(); await settle()
		if mid != "japan_1400":
			var hidden := true
			for i in map.carts.multimesh.instance_count: hidden = hidden and map.carts.multimesh.get_instance_custom_data(i).a == 0.
			check(hidden, mid+" road traffic masked in fog/TI")
		var fog_a: Image = await capture("")
		map.atmosphere_layer.set_wave_preview(true,18.); await settle()
		var fog_b: Image = await capture("")
		# Japan intentionally leaves unplayable outer ocean translucent; test land TI separately.
		var land_id := ""
		for pid: String in map.data.province_ids:
			if not map.data.is_water(pid): land_id = pid; break
		map.focus_province(land_id,6.); await settle()
		map.atmosphere_layer.set_wave_preview(true,10.); await settle(); fog_a = await capture("")
		map.atmosphere_layer.set_wave_preview(true,18.); await settle(); fog_b = await capture("")
		check(fog_a.get_pixel(700,450).is_equal_approx(fog_b.get_pixel(700,450)),mid+" TI land stays opaque over water animation")
		map.zoom=1.; map._apply_camera(); await settle()
		check(not map._passage.visible and not map._whales.visible,mid+" closeup wildlife culled at strategic zoom")
		map.queue_free(); await settle()
	var file := FileAccess.open(folder+("before" if before else "after")+("_regional" if "--regional" in OS.get_cmdline_user_args() else "_japan")+".json",FileAccess.WRITE)
	file.store_string(JSON.stringify({"checks":checks,"failures":failures,"measurements":results},"  ")); file.close()
	print("AMBIENT v257 ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
