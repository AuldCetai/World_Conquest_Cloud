extends SceneTree
## Native training lifecycle, then in-memory map snapshots for crowding, fog
## and delays. Run with --smoke and optionally --qa-output=<folder>.
const Native = preload("res://ui/native_campaign.gd")
const Training = preload("res://ui/japan_training.gd")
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
	else:
		await RenderingServer.frame_post_draw
		if not output.is_empty() and not shot.is_empty():
			check(root.get_texture().get_image().save_png(output.path_join(shot + ".png")) == OK, "Save " + shot)

func card(id: String) -> Dictionary:
	for item: Dictionary in overlay.recruitment.records:
		if item.province == id: return item
	return {}

func verify_layout(count: int) -> void:
	var records: Array = overlay.recruitment.records
	check(records.size() == count, "%d visible sites" % count)
	var obstacles: Array[Rect2] = overlay._name_blockers()
	for item: Dictionary in records:
		check(map.visible_map_rect().encloses(item.rect), "Inside viewport")
		check(not obstacles.any(func(box: Rect2): return box.intersects(item.rect)), "No collisions")
		check(map.hover_target(item.rect.get_center()) == item.province, "Hit the actual training site")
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
	map.recruitment_selected.connect(func(id: String): clicked = id)
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(path + "map.json")
	rules.country = "JASH"
	rules.seed = 235
	var state := Native.invoke("start", rules)
	check(state.get("ok",false), "Japanese campaign")
	for i in 20:
		if state.events.is_empty(): break
		state = Native.invoke("event", {"option":0})
	var order := Native.invoke("recruit", {"unit":"infantry", "province":HOME})
	check(order.get("ok", false), "Queue Ashigaru " + str(order.get("message", "")))
	if not order.get("ok", false):
		quit(1)
		return
	state = Native.invoke("advance", {"days":4})
	map.apply_state(state)
	map.focus_province(HOME, 17)
	await settle("Kyoto-Training")
	verify_layout(1)
	if card(HOME).is_empty():
		quit(1)
		return
	var home := card(HOME)
	check(home.heading.contains("Kyoto") and home.title.contains("Ashigaru") and home.eta == "6 days", "Local name, unit, countdown")
	check(is_equal_approx(home.progress, .4), "Daily training progress")
	var point: Vector2 = home.rect.get_center()
	map._preview.show_at(HOME, point)
	await settle("Kyoto-Hover")
	check(map._preview.visible and map._preview._training.text.contains("4/10 training days"), "Training preview")
	check(not map._preview.get_rect().intersects(home.rect), "Tooltip respects badge")
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = point
		event.pressed = pressed
		map._gui_input(event)
	check(clicked == HOME, "Click opens correct recruitment site")
	var completed := Native.invoke("advance", {"days":6})
	map.apply_state(completed)
	await settle()
	verify_layout(0)
	check(completed.military.recruitment_queue.is_empty() and completed.military.men > state.military.men, "Training completed in native campaign")
	# Mixed local and army orders with serial delays and fractional supply.
	var military: Dictionary = state.military.duplicate(true)
	var army := {"army_id":"fixture", "name":"Eastern Host"}
	military.armies = [army]
	var queue: Array = military.recruitment_queue
	queue[0].remaining = 2
	queue.append({"province":NARA, "unit":"militia", "remaining":1, "training_days":0})
	queue.append({"province":NEIGHBOR, "unit":"infantry", "remaining":1, "training_days":4, "reinforce_army":"fixture", "supply_fraction":.75})
	queue.append({"province":HOME, "unit":"militia", "remaining":1, "training_days":0})
	military.recruitment_training[NEIGHBOR] = {"days":10, "supply":.75}
	var orders := Training.orders(military)
	check(orders[1].waiting and orders[3].waiting and orders[1].eta == 0, "Serial queue is waiting, no false countdown")
	check(not orders[2].waiting and orders[2].eta == 7, "Army reinforcements use fractional supply and carry")
	map.apply_state({"military":military})
	map.focus_province(NARA, 6)
	await settle("Multiple-Sites")
	verify_layout(3)
	check(card(HOME).get("title","").contains("×2 +1") and card(NARA).get("eta","") == "Queued", "Same-site groups and waiting status")
	check(overlay.recruitment.summary(NEIGHBOR).contains("Eastern Host"), "Destination army")
	map.focus_province(NARA, 1)
	await settle("Strategic-Training")
	verify_layout(3)
	check(card(NEIGHBOR).get("compact", false), "Compact at far zoom")
	military.recruitment_training[NEIGHBOR].supply = 0.0
	military.recruitment_training[HOME].reason = "Waiting for treasury funds."
	map.apply_state({"military":military})
	await settle()
	check(card(NEIGHBOR).get("eta","") == "Hold" and overlay.recruitment.summary(NEIGHBOR).contains("No supply"), "No ETA while out of supply")
	check(overlay.recruitment.summary(HOME).contains("treasury funds"), "Native blocking message")
	map.set_display_options({"show_armies":false})
	await settle()
	verify_layout(0)
	map.set_display_options({"show_armies":true})
	var sight: Dictionary = state.visibility.duplicate()
	sight[HOME] = 1
	map.apply_state({"visibility":sight})
	await settle()
	verify_layout(2)
	map.apply_state({"territory_owner":{NARA:"JHOS"}})
	await settle()
	verify_layout(1)
	check(not card(NEIGHBOR).is_empty(), "No hidden or enemy sites")
	map.apply_state({"military":{"recruitment_queue":[]}})
	await settle()
	verify_layout(0)
	print("Recruitment badges ", checks, " checks, ", errors, " errors")
	quit(1 if errors else 0)
