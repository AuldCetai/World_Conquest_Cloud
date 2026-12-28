extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const Modes = preload("res://map/map_modes.gd")
var checks := 0
var failures := 0
func check(ok: bool, message: String) -> void:
	checks += 1
	if ok: print("PASS ", message)
	else: failures += 1; printerr("FAIL ", message)
func frames(n: int = 8) -> void:
	for i in n: await process_frame
func shot(file: String) -> Image:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.save_png("res://reports/" + file)
	return image
func timings() -> Dictionary:
	var values: Array[float] = []
	for i in 120:
		var start := Time.get_ticks_usec()
		await process_frame
		values.append(float(Time.get_ticks_usec()-start)/1000.)
	values.sort()
	return {"frames": values.size(), "median_ms": values[60], "p95_ms": values[114]}
func _initialize() -> void:
	root.gui_embed_subwindows = true
	root.size = Vector2i(1400, 900)
	root.content_scale_size = root.size
	run.call_deferred()
func run() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app); await frames(25)
	var entry: Dictionary = {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	check(app.start_campaign(entry, "JMNG"), "Current campaign starts with visual sidecar")
	if failures: quit(1); return
	app._pause_clock(); app._resume_after_event = false
	for i in 30:
		await process_frame
		if app.state.get("events", []).is_empty(): break
		if is_instance_valid(app.event_dialog):
			var kind: String = app.state.events[0].get("type", "")
			app._event_answer(0 if kind in ["choice", "jp_choice", "ai_diplomacy"] else -1)
	app._pause_clock()
	await app._act("developer_option", {"option": "reveal_map", "enabled": true})
	app._pause_clock(); await frames(15)
	var map = app.world_map
	app._preferences.values.visual_effects = true
	map.set_visual_effects_enabled(true)
	check(map.data.province_ids.size() == 8043, "Province count unchanged")
	check(app.mapmode_menu.item_count == Modes.GAME.size(), "Game uses shared mapmode catalogue")
	for i in app.mapmode_menu.item_count:
		check(app.mapmode_menu.get_item_text(i) == Modes.GAME[i], "Canonical mapmode " + Modes.GAME[i])
	check(Modes.ATLAS.religious == "Religion" and Modes.ATLAS.trade == "Trade goods", "Atlas labels match game and editor")
	check(Modes.canonical("Terrain type") == "Terrain", "Legacy mode request normalizes at map boundary")
	var traffic: Dictionary = Native.read_json("res://data/regions/visual_scenery.json").packs.ming.land_traffic
	var file := FileAccess.open(traffic.path, FileAccess.READ)
	var raw := file.get_buffer(file.get_length())
	var point := Vector2(raw.decode_float(48*8), raw.decode_float(48*8+4))
	map.focus_position(point, 16.); await frames(25)
	check(map.carts.multimesh != null and map.carts.loads == 1, "Shared cart batch loads once at close zoom")
	if map.carts.multimesh == null: quit(1); return
	var carts = map.carts
	var rows: Array = []
	for i in carts._route_provinces.size():
		var refs: Array = carts._route_provinces[i]
		if not refs.is_empty() and str(refs[0]) in map.data.provinces and map.data.provinces[refs[0]].get("region_pack", "") == "ming": rows.append(i)
	check(rows.size() >= 384, "Chinese routes and followers join shared batch")
	check(carts.get_index() > map._ming_towns.get_index() and carts.get_index() < map.border_layer.get_index(), "Carts render above regional roads and below borders/fog")
	if not rows.is_empty():
		var first: Color = carts.multimesh.get_instance_custom_data(rows[0])
		var seed := fposmod((first.r+1.)*.618034,1.)
		var laps := 30.+floorf(22.*fposmod(first.r*.4567,1.))
		var clock := fposmod(.5/1.1-seed,1.)*3600./laps
		carts.material.set_shader_parameter("clock_override",clock)

	# Fix decorative clocks for a fair map-pixel comparison.
	if is_instance_valid(map._weather):
		map._weather.set_process(false)
		map._weather.set_time(0.)
	if is_instance_valid(map._passage): map._passage.set_process(false)
	map.atmosphere_layer.set_wave_preview(true,20.)
	if is_instance_valid(map._merchant_seas): map._merchant_seas.set_preview_clock(20.)
	var original: Dictionary = {}
	for i: int in rows:
		original[i] = carts.multimesh.get_instance_custom_data(i)
		var color: Color = original[i]; color.a = 0.
		carts.multimesh.set_instance_custom_data(i, color)
	await frames(10)
	var before_image := await shot("v288_china_before.png")
	var before := await timings()
	for i: int in rows: carts.multimesh.set_instance_custom_data(i, original[i])
	await frames(10)
	var after_image := await shot("v288_china_after.png")
	var center: Vector2i = Vector2i(map.global_position + map.offset + point * map.zoom)
	var changed := 0
	for y in range(center.y-22,center.y+23):
		for x in range(center.x-22,center.x+23):
			if before_image.get_pixel(x,y) != after_image.get_pixel(x,y): changed += 1
	check(changed > 20, "Chinese cart changes visible pixels on its road")
	var after := await timings()
	var saved := Native.invoke_raw("save")
	app._open_options(); await frames()
	check(app._options.controls.has("visual_effects"), "Display settings expose decorative motion")
	app._options.draft.visual_effects = false
	app._options._commit(); await frames()
	check(not map.visual_effects_enabled and not carts.visible, "Applying settings hides carts immediately")
	check(not is_instance_valid(map._passage) or (not map._passage.visible and not map._passage.is_processing()), "Disabled seagulls do not process")
	check(not is_instance_valid(map._whales) or (not map._whales.visible and not map._whales.is_processing()), "Disabled whales do not process")
	check(map._ming_water._boats == null or not map._ming_water._boats.visible, "Decorative river boats hidden")
	check(map.road_layer.visible and map.harbor_layer.visible, "Static roads and harbors remain visible")
	check(Native.invoke_raw("save") == saved, "Visual settings do not mutate simulation")
	var prefs = preload("res://ui/game_preferences.gd").new()
	prefs.restore()
	check(not prefs.values.visual_effects, "Motion setting persists")
	map.set_map_mode("Religion"); map.focus_position(point, 15.); await frames()
	check(not carts.visible, "Mode and camera changes cannot re-enable disabled motion")
	map.set_visual_effects_enabled(true); await frames()
	check(carts.visible and carts.loads == 1, "Re-enable reuses existing cart batch")
	if not rows.is_empty():
		var row: int = rows[0]
		var pid: String = carts._route_provinces[row][0]
		var sight: int = map.data.visibility.get(pid, 0)
		map.data.visibility[pid] = 1; carts.refresh_sight()
		check(carts.multimesh.get_instance_custom_data(row).a == 0., "Chinese cart is hidden in fog")
		map.data.visibility[pid] = sight; carts.refresh_sight()
	for mode: String in Modes.GAME:
		app._choose_map_mode(mode)
		await frames(2)
		check(map.political_layer.mode == mode, "Shared renderer accepts " + mode)
		if mode == "Markets": check(map._frontier_trade._file != null, "Markets loads current overland cache")
	app._choose_map_mode("Political")
	var metrics := {"hardware": RenderingServer.get_video_adapter_name(), "before": before, "after": after,
		"instances": carts.multimesh.instance_count, "routes_china": traffic.provinces.size(), "cart_loads": carts.loads,
		"scope": "Paused close-up, decorative clocks fixed; 120 frame intervals each. Ming instances alpha-masked/visible in the same loaded batch. Not a v287-v288 speed benchmark or GT510 acceptance."}
	var output := FileAccess.open("res://reports/v288_frame_metrics.json", FileAccess.WRITE)
	output.store_string(JSON.stringify(metrics, "  ")); output.close()
	print("v288 GUI: ", checks, " checks; ", failures, " failures")
	quit(1 if failures else 0)
