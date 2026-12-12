extends SceneTree
## Run with --script res://tools/regression_japan_roster.gd -- --smoke [--qa-output=<folder>].
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var output := ""
var errors:=0
var checks:=0
func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):output=arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():quit(2);return
	if not output.is_empty():DirAccess.make_dir_recursive_absolute(output)
	verify.call_deferred()
func check(value:bool,message:String):
	checks+=1
	if not value:
		printerr("FAIL ",message)
		errors+=1
func settle():
	for i in 7:await process_frame
func snap(name:String):
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output+"/"+name+".png")
func verify():
	root.content_scale_size=Vector2i(1400,900)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	if not app.has_method("_show_setup"):quit(1);return
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 18:
		if app.state.events.is_empty():break
		if is_instance_valid(app.event_dialog):app._event_answer(0)
		else:app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	app._pause_clock()
	app._select_province(app.state.countries.JASH.capital)
	app._province_inspector._tabs.current_tab = 4
	var b = app._province_roster
	check(b.visible and b.rows.size() == 21, "Twenty-one units in Japan")
	if b.rows.is_empty():quit(1);return
	await settle()
	var local: Dictionary = app._province_inspector._last_view.province.buildings
	check(local.get("Barracks",0) > 0, "Opening capital Barracks")
	check(not b.rows.militia.plus.disabled and not b.rows.infantry.plus.disabled, "Opening recruitment")
	check(b.rows.matchlock.plus.disabled and b.rows.matchlock.plus.tooltip_text.contains("Gunsmith"), "Building and tech gate together")
	var dutch: Dictionary = b.rows.dutch_musketeers
	check(dutch.plus.disabled and dutch.plus.tooltip_text.contains("Dutch settlement") and dutch.plus.tooltip_text.contains("12 months"), "Dutch charter lock")
	check(dutch.row.has_node("Badge") and dutch.row.get_node("Badge").texture != null, "Dutch tricolour shield")
	var charter := {"buildings":["Artificial Island"], "site_ids":["port"], "sites":1, "free_sites":1}
	var buildings := {"Artificial Island":1}
	check(b.local_reason(charter, false, buildings, "port").is_empty(), "Settled island qualifies")
	check(not b.local_reason(charter, false, buildings, "inland").is_empty(), "Charter is province-specific")
	check(b.local_reason(charter, true).is_empty() and not b.local_reason(charter, true, {}, "", 2).is_empty(), "One free site per order")
	charter.free_sites=0
	check(not b.local_reason(charter, true).is_empty(), "Busy island unavailable for reinforcements")
	for unit: Dictionary in app.state.military.unit_roster:
		var row: Dictionary = b.rows[unit.id]
		check(row.title.text == unit.name and (unit.requirement.is_empty() or row.plus.tooltip_text.contains(unit.requirement)), "Name and requirements " + unit.id)
		var can_recruit: bool = unit.available
		for building: String in unit.buildings:
			check(row.plus.tooltip_text.contains(building), "Requirement " + building)
			can_recruit = can_recruit and local.get(building, 0) > 0
		check(row.plus.disabled != can_recruit, "Availability " + unit.id)
		check(row.plus.get_parent().size.x <= b.size.x + 1, "Width " + unit.id)
	await snap("01-roster")
	b._tabs.ranged.pressed.emit()
	check(b.rows.archers.row.visible and not b.rows.infantry.row.visible, "Filter ranged")
	await snap("02-ranged")
	b._compare.pressed.emit();await settle()
	var cmp = app.find_child("JapanUnitComparison", true, false)
	check(cmp != null, "Compare opens")
	check(cmp.pickers[0].item_count == 21 and cmp.pickers[1].item_count == 21, "All combinations")
	check(cmp._cells.ratio[0].text == "0.139" and cmp._cells.ratio[1].text == "0.078", "Reference ratio")
	await snap("03-compare")
	cmp.pickers[0].select(20);cmp.pickers[0].item_selected.emit(20)
	check(cmp._cells.gold[0].text == "72.00" and cmp._cells.fire[0].text == "2.40", "Compare Dutch stats")
	check(cmp.pickers[0].get_item_icon(20) != null and cmp._details[0].text.contains("Dutch settlement"), "Dutch comparison requirements")
	root.content_scale_size = Vector2i(1280,720)
	root.size = root.content_scale_size
	await snap("04-compare-small")
	cmp.get_window().queue_free();await settle()

	b._tabs.infantry.pressed.emit()
	b.rows.militia.plus.pressed.emit()
	await settle()
	b._orders.button_pressed = true
	b._orders.pressed.emit()
	check(app.state.military.recruitment_queue.size() == 1 and b._summary.text.contains("Peasant Levy"), "National queue")
	check(b.rows.infantry.plus.disabled, "Capacity includes queued men")
	await snap("04b-order")
	b._cancel.pressed.emit();await settle()
	check(app.state.military.recruitment_queue.is_empty() and not b.rows.infantry.plus.disabled, "Cancel all")
	for army:Dictionary in app.state.armies:
		if army.owner == "JASH":app._select_army(str(army.id));break
	var a = app._army_inspector
	await snap("05-army-summary")
	a._recruit_button.button_pressed=true;await settle()
	var roster = a._roster
	check(roster.rows.size() == 21, "Twenty-one reinforcement types")
	check(roster.rows.dutch_musketeers.plus.disabled and roster.rows.dutch_musketeers.lock.tooltip_text.contains("Dutch settlement"), "No initial Dutch reinforcements")
	check(roster.rows.matchlock.plus.disabled, "Locked matchlock")
	roster.rows.militia.plus.pressed.emit()
	roster._tabs.ranged.pressed.emit()
	check(roster.rows.archers.plus.disabled and roster.rows.archers.lock.tooltip_text.contains("Archery School"), "Archery locked")
	check(a._recruit_draft.militia == 1, "Draft retained on group change")
	await snap("05-army")
	roster._tabs.infantry.pressed.emit()
	roster.rows.militia.minus.pressed.emit()
	check(a._recruit_draft.militia == 0, "Remove request")
	roster._tabs.artillery.pressed.emit()
	await snap("06-army-artillery")

	roster._tabs.infantry.pressed.emit()
	roster.rows.infantry.plus.pressed.emit()
	check(not a._recruit_commit.disabled, "Reinforcement request valid")
	a._recruit_commit.pressed.emit();await settle()
	var queue: Array = app.state.military.recruitment_queue
	check(queue.size() == 1 and queue[0].unit == "infantry" and queue[0].reinforce_army == app.selected_army, "Reinforcement order")
	check(a._recruit_sites.text.contains("Ashigaru"), "Training name")
	app._select_province(app.state.countries.JASH.capital)
	check(b._summary.text.contains("Ashigaru"), "Army order appears in province")
	b._cancel.pressed.emit();await settle()
	check(app.state.military.recruitment_queue.is_empty(), "Army orders cancelled")
	app._province_inspector._tabs.current_tab = 0;await settle()
	check(app._province_inspector._preview.visible, "Terrain preview restored")
	print("Checks ", checks," errors ",errors)
	quit(0 if not errors else 1)
