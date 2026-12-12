extends SceneTree
## Actual monthly simulation and native save/load at the Otsu road-river crossing.
const Native = preload("res://ui/native_campaign.gd")
const SaveFixture = preload("res://tools/native_save_fixture.gd")
const SCENARIO := "res://data/scenarios/japan_1400/"
const PROVINCE := "JPN-000519"
var crossing := Vector2.ZERO
var map
var rules: Dictionary
var failures: Array[String] = []
var output_dir := "user://crossing_qa"
var checks := 0

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output_dir = arg.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures.append(message)
		printerr("FAIL ",message)

func expect_style(snapshot: Dictionary, level: int, description: String) -> void:
	check(snapshot.get("ok",false), description+" native response")
	if not snapshot.get("ok",false): return
	map.apply_state(snapshot)
	check(int(snapshot.get("settlement_development",{}).get(PROVINCE,-1)) == level, description+" simulation development")
	check(map.road_layer.is_paved(PROVINCE) == (level >= 6), description+" road surface")
	check(map.building_layer.is_lane_paved(PROVINCE) == (level >= 6), description+" town lane surface")
	var expected := "stone" if level >= 10 else "mixed" if level >= 6 else "timber" if level >= 3 else "wood"
	check(map.bridge_layer.bridge_style(PROVINCE) == expected, description+" bridge design "+expected)
	check(map.bridge_layer.is_stone(PROVINCE) == (level >= 10), description+" stone deck")

func capture(label: String) -> void:
	if DisplayServer.get_name() == "headless": return
	map.focus_province(PROVINCE,16.0)
	map.offset = map.size*.5 - map.zoom*crossing
	map._apply_camera()
	await process_frame
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	var region := Rect2i(Vector2i(map.size*.5)-Vector2i(190,126), Vector2i(380,252))
	check(frame.get_region(region).save_png(output_dir.path_join("Otsu-"+label+".png")) == OK, "live screenshot "+label)
	if label == "10" and "--capture-flow" in OS.get_cmdline_user_args():
		for i in 24:
			await create_timer(.11).timeout
			await RenderingServer.frame_post_draw
			var moving := root.get_texture().get_image().get_region(region)
			check(moving.save_png(output_dir.path_join("flow-%02d.png"%i)) == OK,"record flowing river")

func open_save(raw: String) -> Dictionary:
	var request := rules.duplicate()
	request.save_json = raw
	return Native.invoke("load",request)

func run() -> void:
	root.content_scale_size = Vector2i(960,640)
	root.size = root.content_scale_size
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_preset(Control.PRESET_TOP_LEFT)
	map.size = Vector2(root.size)
	check(map.load_scenario(SCENARIO+"map.json",SCENARIO+"polygons.json"), "load Japan via normal map adapter")
	rules = Native.rules()
	rules.map_json = FileAccess.get_file_as_string(SCENARIO+"map.json")
	rules.country = map.data.owner(PROVINCE)
	rules.seed = 235
	rules.event_rules_json = JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
	var started := Native.invoke("start",rules)
	check(started.get("ok",false), "start Otsu's owning country")
	if not started.get("ok",false):
		quit(1)
		return
	map.apply_state(started)
	for bridge: Dictionary in map.bridge_layer.records:
		if bridge.province == PROVINCE and "outlet-biwa" in bridge.river_ids and bridge.bank_span > 0:
			crossing = Vector2(bridge.point[0], bridge.point[1])
			break
	check(crossing != Vector2.ZERO, "the province contains a measured road/river crossing")
	map.set_display_options({"show_armies":false,"show_country_names":false})
	var initial: Dictionary = Native.invoke("save").state
	for level: int in [2,5,9]:
		var world := initial.duplicate(true)
		world.provinces[PROVINCE].development = {"Agriculture":level-2,"Commerce":1,"Infrastructure":1}
		world.provinces[PROVINCE].development_focus = "Agriculture"
		world.provinces[PROVINCE].development_progress = {"Agriculture":.9999,"Commerce":0.0,"Infrastructure":0.0}
		world.military.ai_war_enabled = false
		var before := SaveFixture.encode(world)
		expect_style(open_save(before),level,"restored level "+str(level))
		await capture(str(level))
		var next := {}
		for day in 35:
			next = Native.invoke("advance",{"days":1,"compact_snapshot":true})
			if not next.get("ok",false) or int(next.get("settlement_development",{}).get(PROVINCE,-1)) != level: break
			map.apply_state(next)
		expect_style(next,level+1,"monthly development "+str(level+1))
		await capture(str(level+1))
		var after := Native.invoke_raw("save")
		expect_style(open_save(before),level,"load earlier save")
		expect_style(open_save(after),level+1,"load upgraded save")
	print("%s %d live route upgrade checks" % ["PASS" if failures.is_empty() else "FAIL",checks])
	map.free()
	quit(0 if failures.is_empty() else 1)
