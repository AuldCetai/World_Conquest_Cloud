extends "res://tools/regression_frontier.gd"
## Disposable live campaign. Run with --smoke and optionally --qa-output=ABSOLUTE_DIRECTORY.
var app: Control

func snap(label: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(label+".png")) == OK, "Save "+label)

func items(picker: OptionButton) -> Dictionary:
	var ids := {}
	if not picker.disabled:
		for i in picker.item_count:
			var id := str(picker.get_item_metadata(i))
			ids[id] = true
		check(ids.size() == picker.item_count, "Distinct destinations")
	return ids

func run() -> void:
	root.gui_embed_subwindows = true
	root.set_disable_input(true)
	root.size = Vector2i(1400,900)
	root.content_scale_size = root.size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en", "dark_theme":true, "muted":true}, false)
	await settle()
	var entry := {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	if not check(app.start_campaign(entry, "JASH"), "Start East Asia"):
		printerr(app.notice.text)
		quit(1)
		return
	app._pause_clock()
	app._resume_after_event = false
	for i in 25:
		await process_frame
		if app.state.get("events",[]).is_empty(): break
		if is_instance_valid(app.event_dialog):
			var kind: String = app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock()
	if app.state.developer.get("reveal_map", false): app._toggle_fog()
	app._select_province(app.state.countries.JASH.capital)
	app._open_agents("adventurer")
	await settle()
	var panel = app.find_child("AgentAssignments",true,false)
	if not check(panel != null,"Adventurer panel"):
		quit(1)
		return
	var picker: OptionButton = panel.exploration_picker
	var all := items(picker)
	var visible: Dictionary = app.state.visibility
	var places: Dictionary = app.world_map.data.provinces
	var expected := {}
	for id: String in visible:
		if int(visible[id]) == 0: continue
		for link: String in places[id].neighbors:
			if int(visible.get(link,0)) == 0: expected[link] = true
	check(all == expected and not all.is_empty(),"No missing or extra destinations")
	await snap("chart")
	panel._scopes[1].pressed.emit()
	var land := items(picker)
	check(not land.is_empty() and not panel._basins.visible, "Land list")
	panel._scopes[2].pressed.emit()
	var water := items(picker)
	check(not water.is_empty() and panel._basins.visible, "Sea list")
	var complete := land.duplicate()
	complete.merge(water)
	check(complete == all and land.size()+water.size() == all.size(),"All destinations partitioned")
	for id: String in water:
		if not places[id].water: check(false,"Sea filter returned land")
	var ordered := true
	for i in range(1,picker.item_count):
		if picker.get_item_text(i-1).naturalnocasecmp_to(picker.get_item_text(i)) > 0: ordered = false
	check(ordered,"Natural alphabetical sea ordering")
	var chosen := ""
	var offshore := 0
	for id: String in water:
		if places[id].get("region_pack","") == "bluewater":
			offshore += 1
			if chosen.is_empty(): chosen = id
	check(not chosen.is_empty() or not app.map_catalog.has("ocean_expansion_version"),"A new ocean can be surveyed from Japan")
	print("Chart: ",all.size()," targets, ",land.size()," land, ",water.size()," seas, ",offshore," new")
	await snap("seas")
	if chosen.is_empty(): chosen = str(water.keys()[0])
	var basin := str(places[chosen].get("sea_basin", places[chosen].region))
	var menu: OptionButton = panel._basins
	for i in menu.item_count:
		if menu.get_item_metadata(i) == basin:
			menu.select(i)
			menu.item_selected.emit(i)
			break
	var subset := items(picker)
	check(subset.has(chosen) and subset.size() < water.size(), "Basin isolates part of the list")
	for id: String in subset:
		if places[id].get("sea_basin",places[id].region) != basin:
			check(false,"Mixed sea basins")
	await snap("basin")
	app._toggle_fog()
	await settle()
	check(picker.disabled and panel._explore.disabled, "Revealed world has no hidden survey target")
	app._toggle_fog()
	await settle()
	check(not picker.disabled and not panel._explore.disabled, "Destinations return without reopening the panel")
	for i in picker.item_count:
		if picker.get_item_metadata(i) == chosen:
			picker.select(i)
			picker.item_selected.emit(i)
			break
	check(panel._target(picker) == chosen, "Preserved destination after a fresh chart")
	check(not panel._explore.disabled,"Adjacent water can be explored")
	panel._explore.pressed.emit()
	await settle()
	var assigned := false
	var report: Dictionary = Native.invoke("actors",{"target":chosen})
	for task: Dictionary in report.get("tasks",{}).values():
		if task.get("type") == "explore" and task.get("target") == chosen: assigned = true
	check(assigned, "Dispatched to the selected sea, not the selected land province")
	for role: String in ["merchant","priest"]:
		app._open_agents(role)
		await settle()
		var other = app.find_child("AgentAssignments",true,false)
		check(other != null and other.exploration_picker == null,role+" keeps its own assignments")
		other.dialog.queue_free()
		await settle()
	app.queue_free()
	await settle()
	print("Ocean chart UI: ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
