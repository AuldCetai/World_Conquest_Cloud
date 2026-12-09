extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const Keys = preload("res://ui/keybindings.gd")
var checks := 0
var failures: Array = []

func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func capture(name: String) -> void:
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v239_" + name + ".png")

func verify() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	if not app.has_method("start_campaign"):
		check(false, "main script loads"); quit(1); return
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	check(app.start_campaign(scenario, "JASH"), "campaign starts")
	await process_frame
	await process_frame
	var panel = app._province_inspector
	check(panel._tabs.get_tab_count() == 5, "five location sections including Recruitment")
	var tab_width := 0.0
	for index in range(5): tab_width += panel._tabs.get_tab_bar().get_tab_rect(index).size.x
	check(tab_width <= panel._tabs.get_tab_bar().size.x, "all five location tabs fit the sidebar")
	var expected := {"population": "Society", "urban": "Society", "rural": "Society", "unrest": "Society",
		"market": "Goods", "resource": "Goods", "Commerce": "Goods", "gross": "Goods", "upkeep": "Goods", "net": "Goods", "Infrastructure": "Buildings"}
	for key: String in expected:
		check(panel.page_body(expected[key]).is_ancestor_of(panel._fields[key]), key + " belongs to " + expected[key])
	check(panel.page_body("Society").is_ancestor_of(panel._cultures) and panel.page_body("Society").is_ancestor_of(panel._religions), "demographic breakdowns in Society")
	check(panel.page_body("Buildings").is_ancestor_of(app.find_child("BuildingIcons", true, false)), "construction controls in Buildings")
	check(panel.page_body("Buildings").is_ancestor_of(panel._buildings) and panel.page_body("Buildings").is_ancestor_of(panel._jobs), "levels and construction progress in Buildings")
	check(panel.page_body("Details").is_ancestor_of(panel._title_rows.Ownership) and panel.page_body("Details").is_ancestor_of(panel._army_details), "legal titles and army details stay in Details")
	var count: int = panel.get_debug_stats().render_count
	var page_id: int = panel.page_body("Society").get_instance_id()
	for section in range(4):
		panel._tabs.current_tab = section
		await process_frame
		await capture(["details", "buildings", "society", "goods"][section])
	app._render_inspection(app.selected_province)
	check(panel._tabs.current_tab == 3 and panel.get_debug_stats().render_count == count and panel.page_body("Society").get_instance_id() == page_id, "identical inspection retains pages and active tab without rebuild")
	var selected: String = app.selected_province
	# The authored capital already uses its workforce: remove one existing Farm
	# through the real command before testing the build control.
	await app._act("remove_building", {"province": selected, "building": "Farm"})
	var build: Button = app.find_child("BuildingIcons", true, false).get_child(0)
	panel._tabs.current_tab = 1
	build.pressed.emit()
	await process_frame
	check(panel._job_rows.has("Farm") and panel._tabs.current_tab == 1, "building action still works and retains tab: " + app.notice.text + " jobs=" + str(panel._job_rows.keys()))
	var water := ""
	for id: String in app.world_map.data.provinces:
		if app.world_map.data.provinces[id].get("water", false) and app.state.visibility.get(id, 0) > 0:
			water = id; break
	if not water.is_empty():
		app._select_province(water)
		check(not panel._buildings.visible and not panel._cultures.visible and not panel._fields.population.get_parent().get_parent().visible, "water clears stale social/building rows")
	app._select_province(selected)
	check(panel._fields.population.get_parent().visible, "returning to land restores population")
	await process_frame
	check(panel._tabs.get_tab_bar().get_tab_rect(0).position.x >= 0 and not panel._tabs.get_tab_bar().scrolling_enabled, "selection changes do not leave first tab scrolled out")
	panel.clear_details()
	check(not panel._tabs.visible and panel._empty.visible, "clearing selection hides all location pages")
	app._render_inspection(selected)
	app._open_developer()
	await process_frame
	var toggle: CheckButton = app.find_child("reveal_map", true, false)
	check(toggle != null and not toggle.button_pressed, "developer menu defaults off")
	var real_visibility: Dictionary = app.world_map.data.visibility.duplicate()
	toggle.button_pressed = true
	await process_frame
	check(app.state.developer.get("reveal_map", false), "developer checkbox reaches native state")
	check(app.world_map.data.visibility.values().all(func(value): return value == 2), "developer reveal reaches actual map visibility")
	toggle.button_pressed = false
	await process_frame
	check(app.world_map.data.visibility == real_visibility, "developer toggle restores actual map fog/TI")
	await capture("developer")
	for child: Node in app.get_children():
		if child is AcceptDialog: child.hide(); child.queue_free()
	await process_frame
	app._open_keybindings()
	await process_frame
	check(app.find_child("Binding_stop", true, false) != null, "editable keybindings menu opens")
	await capture("keybindings")
	var test_file := "user://v239_test_bindings.cfg"
	var original: Dictionary = {}
	for action: String in Keys.DEFAULTS: original[action] = Keys.code(action)
	check(Keys.assign("stop", Keys.event_for(KEY_F8), test_file).is_empty(), "binding can be edited and saved")
	Keys.install(test_file)
	check(Keys.code("stop") == KEY_F8, "binding reloads from disk")
	check(not Keys.assign("fit", Keys.event_for(KEY_F8), test_file).is_empty(), "conflicting shortcut rejected")
	check(not Keys.assign("pan_left", Keys.event_for(KEY_F9 | KEY_MASK_SHIFT), test_file).is_empty(), "modified camera binding rejected")
	var event := Keys.event_for(KEY_F8); event.pressed = true
	check(Keys.matches(event, "stop") and not Keys.matches(event, "fit"), "runtime matches new shortcut")
	check(Keys.reset(test_file) == OK and Keys.code("stop") == (KEY_S | KEY_MASK_SHIFT), "defaults can be restored")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(test_file))
	Keys.install()
	check(Keys.code("stop") == original.stop, "test preserves user bindings")
	var own: Dictionary = app.state.armies.filter(func(army): return army.owner == "JASH")[0]
	await app._act("split_army", {"army": str(own.id), "composition": {str(own.regiments[0].unit): 1}})
	app._select_province(own.province)
	app._select_local_armies()
	check(app.selected_armies.size() == 2, "select-all finds both local own armies")
	check(app.state.armies.filter(func(army): return army.get("selected", false)).size() == 2, "both own markers are selected")
	check(app._province_inspector._army_details.text.contains("2 armies selected"), "group details identify the lead army")
	app._select_province(selected)
	check(app.selected_armies.is_empty() and app.selected_army.is_empty(), "province selection clears entire group")
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused v239 UI checks; ", failures)
	quit(0 if failures.is_empty() else 1)
