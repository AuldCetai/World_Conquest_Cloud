extends SceneTree
## Exercise active construction on a real campaign map, then simulate delays
## and crowded sites. Run with --smoke and optionally --qa-output=<folder>.
const Native = preload("res://ui/native_campaign.gd")
const HOME := "JPN-000632"
const NARA := "JPN-000633"
const NEIGHBOR := "JPN-000389"
var output := ""
var errors := 0
var checks := 0
var map: Control
var overlay: Control
var clicked := ""

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	verify.call_deferred()

func check(ok: bool, test: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		printerr("FAIL ", test)

func settle(shot := "") -> void:
	for i in 5: await process_frame
	if DisplayServer.get_name() == "headless":
		overlay.refresh_army_layout()
		overlay.recruitment.build(overlay)
		overlay.construction.build(overlay)
	else:
		await RenderingServer.frame_post_draw
		if not output.is_empty() and not shot.is_empty():
			check(root.get_texture().get_image().save_png(output.path_join(shot + ".png")) == OK, "Save " + shot)

func card(id: String) -> Dictionary:
	for item: Dictionary in overlay.construction.records:
		if item.province == id: return item
	return {}

func verify_layout(count: int) -> void:
	var records: Array = overlay.construction.records
	check(records.size() == count, "%d visible sites" % count)
	var obstacles: Array[Rect2] = overlay._name_blockers()
	for training: Dictionary in overlay.recruitment.records: obstacles.append(training.rect)
	for item: Dictionary in records:
		check(map.visible_map_rect().encloses(item.rect), "Inside viewport")
		check(not obstacles.any(func(box: Rect2): return box.intersects(item.rect)), "No collisions")
		check(map.hover_target(item.rect.get_center()) == item.province, "Hit the actual construction site")
		obstacles.append(item.rect)

func verify() -> void:
	root.content_scale_size = Vector2i(1280, 800)
	root.size = root.content_scale_size
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	await process_frame
	overlay = map.overlay_layer
	var path := "res://data/scenarios/japan_1400/"
	check(map.load_scenario(path+"map.json", path+"polygons.json"), "Japan map")
	map.construction_selected.connect(func(id: String): clicked = id)
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(path + "map.json")
	rules.country = "JASH"
	rules.seed = 235
	var state := Native.invoke("start", rules)
	check(state.get("ok",false), "Japanese campaign")
	for i in 20:
		if state.events.is_empty(): break
		state = Native.invoke("event", {"option":0})
	# Give the capital free labour, leaving game rules and durations intact.
	var world: Dictionary = Native.invoke("save").state
	world.provinces[HOME].rural = 100000
	world.countries.JASH.treasury = 10000
	world.military.ai_war_enabled = false
	rules.save_json = preload("res://tools/native_save_fixture.gd").encode(world)
	var loaded := Native.invoke("load", rules)
	check(loaded.get("ok",false), "Restore campaign " + str(loaded.get("message","")))
	var recruit := Native.invoke("recruit", {"unit":"infantry","province":HOME})
	var build := Native.invoke("build", {"building":"Farm","province":HOME})
	check(recruit.get("ok",false), "Recruit " + str(recruit.get("message","")))
	check(build.get("ok",false), "Build " + str(build.get("message","")))
	var full := Native.invoke("snapshot")
	check(full.get("building_projects",{}).get(HOME,{}).has("Farm"), "Full snapshot contains player project")
	map.apply_state(full)
	state = Native.invoke("advance", {"days":4,"compact_snapshot":true})
	map.apply_state(state)
	map.focus_province(HOME, 17)
	await settle("Kyoto-Construction")
	verify_layout(1)
	check(overlay.recruitment.records.size()==1,"Simultaneous recruitment")
	if card(HOME).is_empty():
		quit(1)
		return
	var home := card(HOME)
	var row: Dictionary = home.rows[0]
	check(home.heading.contains("Kyoto") and row.title=="Farm", "Province and project")
	check(row.eta=="26 days" and row.date=="31 Jan 1400", "Compact daily snapshot and expected date")
	check(is_equal_approx(row.progress,4.0/30), "Daily construction progress")
	var point: Vector2 = home.rect.get_center()
	map._preview.show_at(HOME, point)
	await settle("Kyoto-Construction-Hover")
	check(map._preview.visible and map._preview._construction.text.contains("4/30 days"), "Construction preview")
	check(not map._preview.get_rect().intersects(home.rect), "Tooltip respects badge")
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = point
		event.pressed = pressed
		map._gui_input(event)
	check(clicked==HOME,"Click targets actual province")
	map._preview.cancel()
	map.focus_province(HOME, 5)
	await settle()
	verify_layout(0)
	map.focus_province(HOME,17)
	# Campaign events interrupt long advance requests. Continue to 31 Jan.
	var completed := state
	for i in 40:
		if int(completed.date.day) >= 31: break
		if not completed.events.is_empty():
			completed = Native.invoke("event",{"option":0})
		else:
			completed = Native.invoke("advance",{"days":31-int(completed.date.day),"compact_snapshot":true})
	map.apply_state(completed)
	await settle()
	verify_layout(0)
	check(completed.get("building_projects",{}).is_empty() and completed.date.day==31, "Completed without stale targets")
	var projects := {HOME:{"River Dam":{"days":450,"progress":192}, "Farm":{"days":30,"progress":29}},
		NARA:{"Market":{"days":60,"progress":24,"paused":true}},
		NEIGHBOR:{"Irrigated Rice":{"days":75,"progress":42}}}
	map.apply_state({"date":{"year":1404,"month":2,"day":28},"building_projects":projects})
	map.focus_province(NARA, 8)
	await settle("Construction-Sites")
	verify_layout(3)
	if not card(HOME).is_empty():
		var first: Dictionary = card(HOME).rows[0]
		check(first.eta=="1 day" and first.date=="29 Feb 1404", "Soonest job first, leap day")
		check(overlay.construction.summary(HOME).contains("River Dam"), "Parallel projects")
	if not card(NARA).is_empty():
		var stopped: Dictionary = card(NARA).rows[0]
		check(stopped.eta=="Paused" and stopped.date.is_empty(), "No false ETA on hold")
		check(overlay.construction.summary(NARA).contains("regain control"), "Pause reason")
	map.set_display_options({"show_locations":false})
	await settle()
	verify_layout(0)
	map.set_display_options({"show_locations":true})
	var sight: Dictionary = state.visibility.duplicate()
	sight[HOME] = 1
	map.apply_state({"visibility":sight})
	await settle()
	verify_layout(2)
	map.apply_state({"territory_owner":{NARA:"JHOS"}})
	await settle()
	verify_layout(1)
	check(not card(NEIGHBOR).is_empty(),"No hidden or enemy projects")
	map.apply_state({"building_projects":{}})
	await settle()
	verify_layout(0)
	print("Construction badges ",checks," checks, ",errors," errors")
	quit(1 if errors else 0)
