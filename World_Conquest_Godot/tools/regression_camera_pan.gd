extends SceneTree
# Move across viewport edges with a marching army and a stacked garrison.
# Compare the retained placement against a fresh layout on the same frame.
const MarkerLayout = preload("res://map/army_map_markers.gd")
const HOME := "JPN-000632"
const NEAR := "JPN-000633"
var errors := 0
var checks := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		if errors < 8: printerr("FAIL ", label)
		errors += 1

func check_march_return(map: Control) -> void:
	var overlay = map.overlay_layer
	var markers = overlay.army_markers
	var clock := Timer.new()
	map.add_child(clock)
	clock.start(4.)
	map.set_armies([{"id":"march","owner":"JASH","province":HOME,"men":600,
		"travel":{"source":HOME,"target":NEAR,"route":[HOME,NEAR],"progress":.43,
			"leg_days_remaining":4,"days_remaining":4}}])
	overlay.sync_march_clock(clock, 1, overlay.armies)
	map.focus_province(HOME, 20.)
	overlay.refresh_army_layout()
	check(markers.needs_march_frame(),"Visible march refreshes every frame")
	var center: Vector2 = map.offset
	map._pan(Vector2(-4600,0))
	overlay.refresh_army_layout()
	check(not markers.needs_march_frame(),"Distant march allows cached panning")
	var start: float = markers.records[0].progress
	for i in 6: await process_frame
	clock.stop()
	check(overlay.marches._phase > 0.0, "Off-screen march clock advances")
	map._pan(center - map.offset)
	overlay.refresh_army_layout()
	var fresh := MarkerLayout.new()
	fresh.build(overlay)
	check(markers.records[0].progress > start, "Returning after pause recovers elapsed travel")
	check(markers.records[0].anchor.distance_to(fresh.records[0].anchor) < .05, "Returning march matches fresh projection")
	check(overlay.pick_army(markers.records[0].body_rect.get_center()) == "march", "Returning march can be selected")
	var crossing := MarkerLayout.new()
	crossing._track_march(PackedVector2Array([Vector2(-3000,0), overlay.size*.5, Vector2(4000,0)]),overlay.size)
	check(crossing._march_in_view,"Leg crossing the view with distant endpoints stays animated")
	clock.queue_free()

func check_pan_rate(map: Control) -> void:
	for fps: float in [144.,60.,30.]:
		var step := 1.0 / fps
		for i in 60: map._pan_step_time(step)
		check(is_equal_approx(map._pan_step_time(step), step), "Steady keyboard speed at %s FPS" % fps)
		for sample in [.12, step*.45, step, step]:
			check(is_equal_approx(map._pan_step_time(sample), step), "Isolated stall and short frame do not change keyboard speed")
	check(map._pan_step_time(0.) == 0., "Zero delta has no motion")

func check_goods(map: Control) -> void:
	var overlay = map.overlay_layer
	var reduced := false
	for z: float in [.5, 1.5, 6., 20., 24.]:
		for id: String in [HOME, "JPN-000697", map.data.province_ids[0]]:
			map.focus_province(id, z)
			var all_visible := []
			for item: Dictionary in overlay.goods_records:
				if overlay._on_screen(overlay._point(item.province)): all_visible.append(item.province)
			var subset: Array = overlay._visible_goods()
			if subset.size() < overlay.goods_records.size(): reduced = true
			var local := []
			for item: Dictionary in subset:
				if overlay._on_screen(map.world_to_screen(item.point)): local.append(item.province)
			check(local == all_visible, "Goods paint order and edge culling")
	check(reduced, "Local goods query exercised")

func run() -> void:
	var map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	await process_frame
	var folder := "res://data/scenarios/japan_1400/"
	if not map.load_scenario(folder+"map.json", folder+"polygons.json"):
		quit(1)
		return
	var overlay = map.overlay_layer
	var sight := {}
	for id in map.data.province_ids: sight[id] = 2
	map.apply_state({"visibility":sight, "player_tag":"JASH",
		"map_markers":[{"province":NEAR,"kind":"fort"}],
		"armies":[{"id":"a","owner":"JASH","province":HOME,"men":1200},
			{"id":"b","owner":"JASH","province":HOME,"men":600},
			{"id":"c","owner":"JASH","province":HOME,"men":800,"travel":{
				"route":[HOME,NEAR],"progress":.43,"days_remaining":4,
				"battle_forecast":"expected","expected_battle_target":NEAR}}]})
	var retained = overlay.army_markers
	var translated := 0
	for z in [1.5, 6., 10., 21.]:
		map.focus_province(HOME, z)
		var origin: Vector2 = map.offset
		for i in 121:
			var shift := Vector2(sin(i*.065)*map.size.x*.62, cos(i*.11)*map.size.y*.48)
			map._pan(origin + shift - map.offset)
			overlay.refresh_army_layout()
			var fresh := MarkerLayout.new()
			fresh.build(overlay)
			if not retained._cards.is_empty(): translated += 1
			check(retained.records.size()==3 and retained.forecasts.size()==1,"March and forecast retained")
			for j in fresh.records.size():
				var a: Dictionary = retained.records[j]
				var b: Dictionary = fresh.records[j]
				check(a.id == b.id and a.on_screen == b.on_screen,"Card order and clipping")
				for key in ["body_rect","hit_rect","eta_rect"]:
					check(a[key].position.distance_to(b[key].position)<.05 and a[key].size.distance_to(b[key].size)<.05,"Card "+key)
				if b.on_screen and Rect2(Vector2.ZERO,overlay.size).has_point(b.body_rect.get_center()):
					check(overlay.pick_army(b.body_rect.get_center())==b.id,"Pick translated army")
				if not b.progress_points.is_empty():
					check(a.anchor.distance_to(b.anchor)<.05 and a.progress_points[-1].distance_to(b.progress_points[-1])<.05,"March position")
			for j in fresh.forecasts.size():
				check(retained.forecasts[j].position.distance_to(fresh.forecasts[j].position)<.05,"Forecast follows its target")
	check(translated>0,"Pan path exercised")
	await check_march_return(map)
	check_pan_rate(map)
	check_goods(map)
	# Weather textures must be byte-identical across a mid-build update.
	var weather = map._weather
	if DisplayServer.get_name() != "headless":
		var n: int = weather._stations.size()
		weather.apply_snapshot({"weather_codes":"2".repeat(n),"date":{"month":3}})
		weather._refresh_climate(true)
		weather.apply_snapshot({"weather_codes":"5".repeat(n-1)+"-","date":{"month":4}})
		for frame in 100:
			weather._refresh_climate(true)
			if weather._weights.is_empty(): break
		check(weather._shown_month==4 and weather._current==weather._pending,"Weather superseded")
		var pixels: PackedByteArray = weather._latest.get_image().get_data()
		weather._refresh_climate()
		check(pixels == weather._latest.get_image().get_data(),"Weather pixels agree")
	print("Camera pan checks ",checks,", translated frames ",translated,", failures ",errors)
	quit(1 if errors else 0)
