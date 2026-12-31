extends SceneTree

const Native = preload("res://ui/native_campaign.gd")

func _initialize() -> void:
	call_deferred("_verify")

func _verify() -> void:
	if not Native.invoke("ping").get("native", false):
		fail("Godot could not load the native simulation library")
		return
	var scene = load("res://ui/Main.tscn")
	if scene == null:
		fail("Main scene did not load")
		return
	var app = scene.instantiate()
	root.add_child(app)
	await process_frame
	if not app.has_method("start_campaign"):
		fail("Main script did not load")
		return
	var entries: Array = Native.read_json("res://data/scenarios/index.json").scenarios
	var scenario_id := "japan_1400"
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scenario="):
			scenario_id = argument.trim_prefix("--scenario=")
	var matching := entries.filter(func(entry): return entry.id == scenario_id)
	if matching.is_empty() or not matching[0].ready:
		fail("Scenario unavailable: " + scenario_id)
		return
	var scenario: Dictionary = matching[0]
	app._show_setup(scenario.map)
	if scenario_id != "japan_1400":
		await verify_scenario(app, scenario)
		return
	app.setup_window.confirmed.emit()
	if app.state.is_empty():
		fail("Campaign did not start: " + app.notice.text)
		return
	app.setup_window.show()
	app._show_next_event()
	if is_instance_valid(app.event_dialog):
		fail("Campaign event opened over the exclusive setup window")
		return
	app.setup_window.hide()
	await process_frame
	await process_frame
	if app.state.day != 1 or app.state.player_tag != "JASH" or app.state.territory_owner.size() != int(scenario.locations) or app.world_map.data.province_ids.size() != int(scenario.locations):
		fail("Unexpected starting campaign state")
		return
	var inspected := Native.invoke("inspect", {"province": "JPN-000632"})
	if not inspected.get("ok", false) or inspected.province.urban < 2000 or inspected.province.rural < 20000:
		fail("Expected a populated Kyoto province")
		return
	var start_gold: float = app.state.countries.JASH.treasury
	if not verify_event_dialogs(app):
		fail("Campaign event dialogs did not open and close in order")
		return
	if not verify_clock_controls(app):
		fail("The five-level clock or Space pause did not work")
		return
	var budget := Native.invoke("budget", {"kind": "taxation", "value": 55})
	# The Armory requires JP_IND_04. Pick an affordable project that will
	# still be in the queue when we reload and advance to day 37.
	var previews: Dictionary = Native.invoke("inspect",{"province":"JPN-000632","building_previews":true}).building_previews
	var project_name := ""
	for name: String in previews:
		if not previews[name].can_build or previews[name].days<=36: continue
		if project_name.is_empty() or previews[name].cost<previews[project_name].cost: project_name = name
	if project_name.is_empty():
		fail("No available long-term construction project in Kyoto")
		return
	var project := Native.invoke("build", {"province": "JPN-000632", "building": project_name})
	var subject := Native.invoke("society")
	if not budget.get("ok", false) or not project.get("ok", false) or subject.get("cultures", {}).is_empty():
		fail("Finance, construction, or society action failed: " + str(project))
		return
	# A diplomatic or Japanese event may stop the clock before the month ends.
	for i in 64:
		if not app.state.get("events",[]).is_empty():
			var pending: Dictionary = app.state.events[0]
			var option := 0
			if pending.type == "jp_choice" and not pending.options[0].enabled: option = 1
			if is_instance_valid(app.event_dialog): app._event_answer(option)
			else: app._render_state(Native.invoke("event",{"option":option}))
		elif int(app.state.day)<36:
			await app.advance(36-int(app.state.day))
		else: break
	if app.state.day != 36 or app.state.countries.JASH.treasury == start_gold:
		fail("Native monthly simulation stopped on day " + str(app.state.day) + " " + app.notice.text)
		return
	var saved := Native.invoke_raw("save")
	var payload := Native.rules()
	payload.save_json = saved
	payload.map_json = FileAccess.get_file_as_string(scenario.map)
	var loaded := Native.invoke("load", payload)
	if not loaded.get("ok", false) or loaded.day != 36 or loaded.countries.JASH.treasury != app.state.countries.JASH.treasury:
		fail("Native save round trip failed: " + str(loaded.get("message", "")))
		return
	var continued := Native.invoke("advance", {"days": 1})
	if not continued.get("ok", false) or continued.day != 37:
		fail("Loaded simulation did not continue: " + str(continued.get("message", "")))
		return
	var axes := Native.invoke("inspect", {"province": "JPN-000632"})
	if not axes.get("jobs", {}).has(project_name):
		fail("Construction project did not survive the campaign save")
		return
	var wars := Native.invoke("war_options", {"country": "JHOS"})
	if not wars.get("ok", false) or not wars.get("options", {}).has("no_cb"):
		fail("War declaration options not available")
		return
	for mode in ["Local Culture", "Primary Culture", "Religion", "Development", "Infrastructure", "Claims", "Unrest", "Relations", "Army strength", "Economy"]:
		var layer := Native.invoke("map_layer", {"mode": mode})
		if not layer.get("ok", false) or not layer.get("colors", {}).has("JPN-000632"):
			fail("Could not build map overlay: " + mode + " " + str(layer.get("message", "")))
			return
		app._choose_map_mode(mode)
	app._choose_map_mode("Political")
	var army: Dictionary = continued.military.armies[0]
	var army_id: String = army.army_id
	var origin: String = army.province
	app._render_state(continued)
	app._select_army(army_id)
	for other in app.map_catalog.provinces[army.province].neighbors:
		if continued.territory_owner.get(other, "") == "JASH":
			app.world_map.province_context_requested.emit(other)
			if app._player_army(army_id).get("status") == "moving":
				break
	if app._player_army(army_id).get("status") != "moving":
		fail("Could not start movement with a province right-click")
		return
	app.world_map.province_context_requested.emit(origin)
	var stopped: Dictionary = app._player_army(army_id)
	if stopped.get("province") != origin or stopped.get("status") != "stationed" or stopped.has("movement"):
		fail("Right-clicking the current province did not cancel the route")
		return
	if not Native.invoke("declare_war", {"country": "JHOS", "casus_belli": "no_cb"}).get("ok", false):
		fail("Could not declare war using a valid casus belli")
		return
	var peace := Native.invoke("peace_offer", {"country": "JHOS"})
	if peace.get("offer", {}).get("truce_days", 0) != 730:
		fail("Could not build peace offer after war declaration")
		return
	var agreement: Dictionary = peace.offer
	agreement.truce_days = 730
	for payer in agreement.parties:
		for key in ["gold", "reparations", "months"]:
			agreement.concessions[payer][key] = int(agreement.concessions[payer][key])
	var preview := Native.invoke("peace_preview", {"offer": agreement})
	var treaty := Native.invoke("peace_commit", {"offer": agreement})
	if not preview.get("accepted", false) or not treaty.get("ok", false):
		fail("Peace offer failed: " + str(treaty))
		return
	if not await verify_finance_controls(app):
		fail("Finance or Trade Routes did not apply campaign changes")
		return
	app._open_society()
	app._open_generals()
	app._open_technology()
	app._diplomacy("JHOS")
	for child in app.get_children():
		if child is AcceptDialog:
			child.queue_free()
	await process_frame
	var capture := OS.get_environment("WORLD_CONQUEST_CAPTURE")
	if not capture.is_empty():
		await process_frame
		await RenderingServer.frame_post_draw
		var capture_status := root.get_texture().get_image().save_png(capture)
		if capture_status != OK:
			fail("Could not capture viewport: " + error_string(capture_status))
			return
		print("Saved screenshot to " + capture)
	print("PASS native library, setup, Japan map, inspect, modal events, five-level clock, Finance and Trade Routes, buildings, society, monthly economy, map layers, save/load, right-click movement/stop, declaration and peace")
	print("Japan locations: %d; JASH treasury: %.2f -> %.2f" % [app.state.territory_owner.size(), start_gold, app.state.countries.JASH.treasury])
	quit()

func verify_event_dialogs(app) -> bool:
	if not is_instance_valid(app.event_dialog) or not app.event_dialog.visible:
		return false
	for i in range(16):
		if app.state.get("events", []).is_empty():
			return not is_instance_valid(app.event_dialog)
		var dialog: AcceptDialog = app.event_dialog
		if not is_instance_valid(dialog) or not dialog.visible:
			return false
		var event_type: String = app.state.events[0].get("type", "")
		app._event_answer(0 if event_type == "choice" else -1)
		if dialog.visible:
			return false
		app._show_next_event()
	return false

func verify_clock_controls(app) -> bool:
	if not app.timer.is_stopped():
		return false
	var intervals := [4.0, 2.0, 2.0 / 3.0, 0.08]
	for level in range(1, 6):
		app.speed.speed_requested.emit(level)
		if app._clock_level != level or not app.timer.is_stopped():
			return false
		app.speed.pause_requested.emit()
		if level < 5 and (app.timer.is_stopped() or not is_equal_approx(app.timer.wait_time, intervals[level - 1])):
			return false
		if level == 5 and (not app.timer.is_stopped() or not app._max_speed_running):
			return false
		app.speed.pause_requested.emit()
	app.speed.speed_requested.emit(4)
	var key := InputEventKey.new()
	key.keycode = KEY_SPACE
	key.pressed = true
	app._input(key)
	if app.timer.is_stopped() or not is_equal_approx(app.timer.wait_time, 0.08):
		return false
	key.echo = true
	app._input(key)
	if app.timer.is_stopped():
		return false
	key.echo = false
	app._input(key)
	if not app.timer.is_stopped():
		return false
	app.speed.pause_requested.emit()
	if app.timer.is_stopped() or app._clock_level != 4:
		return false
	app.speed.pause_requested.emit()
	return app.timer.is_stopped()

func verify_finance_controls(app) -> bool:
	if not verify_finance_sort_signal():
		return false
	# The headless dummy display defaults to 64 x 64. Use a real viewport so
	# embedded-window pointer coordinates remain inside the root window.
	root.size = Vector2i(1400, 900)
	await process_frame
	app._open_finance()
	await process_frame
	if not is_instance_valid(app._finance_menu) or not is_instance_valid(app._nation_dialog) or not app._nation_dialog.visible:
		return finance_failure("Finance window did not open")
	(app._finance_menu._sliders["taxation"] as HSlider).value = 61
	app._finance_menu.flush_pending_budget_changes()
	if int(app.state.countries.JASH.budget.taxation) != 61:
		return finance_failure("Budget slider value did not reach the simulation")
	var data := Native.invoke("finance", {"compact": true})
	var choices: Array = data.get("market", {}).get("policies", {}).keys()
	if choices.is_empty():
		return finance_failure("No owned market available")
	var hub: String = choices[0]
	# In the current Finance dialog only the Trade Routes tab owns the
	# picker. Some historical markets only have a subset of destinations.
	var ledger=app._finance_route_tab
	if not is_instance_valid(ledger):
		return finance_failure("Missing Trade Routes ledger")
	var tabs: TabContainer=ledger.get_parent()
	tabs.current_tab=tabs.get_tab_idx_from_control(ledger)
	await process_frame
	await process_frame
	var destinations: Array=[]
	for row: Dictionary in app._trade_destinations(data.market,hub):
		if row.get("candidate_available",false) and not row.get("blocked",false):
			destinations.append(row.id)
	if destinations.is_empty():
		return finance_failure("No export destination available")
	var target: String = destinations[0]
	for index in ledger._picker.item_count:
		if ledger._picker.get_item_metadata(index) == hub:
			ledger._picker.select(index)
			break
	if not await click_ui_button(ledger._edit_button):
		return finance_failure("Edit Trade Routes button did not receive a GUI click")
	if not is_instance_valid(app._trade_routes_menu):
		return finance_failure("Edit Trade Routes did not open the route editor")
	var trade = app._trade_routes_menu
	if not trade._split.button_pressed and not await click_ui_button(trade._split):
		return finance_failure("Split exports did not open the percentage editors")
	for editor: SpinBox in trade._editors.values():
		editor.value = 0
	if not await type_ui_text((trade._editors[target] as SpinBox).get_line_edit(), "42,75"):
		return finance_failure("Export percentage field did not accept keyboard input")
	# Do not call manual_requested or the panel's submit method: exercise the
	# actual scaled button, focus loss and pending-comma-text commit path.
	if not await click_ui_button(trade._apply):
		return finance_failure("Apply Manual Shares button did not receive a GUI click")
	var updated := Native.invoke("finance", {"compact": true})
	if not updated.market.policies[hub].manual or not is_equal_approx(float(updated.market.policies[hub].shares.get(target, -1.0)), 42.75):
		return finance_failure("Typed 42,75 was not saved as 42.75: " + str(updated.market.policies[hub]))
	if not await type_ui_text((trade._editors[target] as SpinBox).get_line_edit(), "31,25"):
		return finance_failure("Export percentage field did not accept a replacement draft")
	for key in ["share", "profit"]:
		if not await click_ui_button(trade._headers[key]):
			return finance_failure("Trade Routes %s header did not receive a GUI click" % key)
		if not is_equal_approx(float(trade._shares[target]), 31.25):
			return finance_failure("Sorting by %s discarded the in-progress percentage" % key)
	if destinations.size() > 1:
		(trade._editors[destinations[1]] as SpinBox).value = 99
		if not await click_ui_button(trade._apply):
			return finance_failure("Apply did not receive a GUI click for excess allocation")
		var invalid := Native.invoke("finance", {"compact": true})
		if not trade._status.visible or not trade._status.text.contains("100") or invalid.market.policies[hub].shares != updated.market.policies[hub].shares:
			return finance_failure("Excess allocation changed the saved policy or lacked an inline error")
	if not await click_ui_button(trade._automatic):
		return finance_failure("Use Automatic Routes button did not receive a GUI click")
	var automatic := Native.invoke("finance", {"compact": true})
	if automatic.market.policies[hub].manual or not automatic.market.policies[hub].shares.is_empty():
		return finance_failure("Automatic routes did not clear the manual policy")
	app._dismiss_economy_page()
	app._dismiss_economy_page()
	return not is_instance_valid(app._economy_window) or finance_failure("Closing Trade Routes and Finance left the window open")

func finance_failure(message: String) -> bool:
	printerr("Finance/Trade: " + message)
	return false

func tree_route_ids(tree: Tree) -> Array[String]:
	var ids: Array[String] = []
	var item := tree.get_root().get_first_child()
	while item != null:
		ids.append(str(item.get_metadata(0)))
		item = item.get_next()
	return ids

func verify_finance_sort_signal() -> bool:
	var finance = load("res://ui/finance_menu.gd").new()
	var rows: Array[Dictionary] = [
		{"id": "a", "name": "A", "source": "hub", "target": "a", "export": 2.0, "player_profit": 9.0},
		{"id": "b", "name": "B", "source": "hub", "target": "b", "export": 10.0, "player_profit": 100.0},
		{"id": "c", "name": "C", "source": "hub", "target": "c", "export": 100.0, "player_profit": 2.0}]
	var markets: Array[Dictionary] = [{"id": "hub", "name": "Test market"}]
	finance.setup({}, {}, rows, markets, "hub")
	var tree: Tree = finance._tree
	# Godot sends TWO arguments. A direct one-argument callback test misses the
	# original broken connection and incorrectly reports header sorting as working.
	tree.column_title_clicked.emit(1, MOUSE_BUTTON_LEFT)
	var passed := tree_route_ids(tree) == ["c", "b", "a"]
	tree.column_title_clicked.emit(2, MOUSE_BUTTON_RIGHT)
	passed = passed and tree_route_ids(tree) == ["c", "b", "a"]
	tree.column_title_clicked.emit(1, MOUSE_BUTTON_LEFT)
	passed = passed and tree_route_ids(tree) == ["a", "b", "c"]
	tree.column_title_clicked.emit(2, MOUSE_BUTTON_LEFT)
	passed = passed and tree_route_ids(tree) == ["b", "a", "c"]
	var requested := ["", ""]
	finance.routes_requested.connect(func(market_id: String, destination_id: String):
		requested[0] = market_id
		requested[1] = destination_id)
	tree.get_root().get_first_child().select(0)
	tree.item_activated.emit()
	passed = passed and requested == ["hub", "b"]
	finance.free()
	if not passed:
		printerr("Finance Tree header signal, numeric order or route activation regression")
	return passed

func reveal_ui_control(control: Control) -> void:
	var parent := control.get_parent()
	while parent != null:
		if parent is ScrollContainer:
			(parent as ScrollContainer).ensure_control_visible(control)
		parent = parent.get_parent()
	await process_frame

func click_ui_button(button: BaseButton) -> bool:
	await reveal_ui_control(button)
	if not is_instance_valid(button) or not button.is_visible_in_tree() or button.disabled:
		return false
	var window := button.get_window()
	var center := button.get_global_transform_with_canvas() * (button.size * 0.5)
	var motion := InputEventMouseMotion.new()
	motion.position = center
	motion.global_position = center
	window.push_input(motion, true)
	await process_frame
	# Headless viewport injection skips OS hover notifications. Supply only that
	# notification; activation still goes through real scaled GUI input events.
	button.notification(Control.NOTIFICATION_MOUSE_ENTER)
	var clicked := [false]
	button.pressed.connect(func(): clicked[0] = true, CONNECT_ONE_SHOT)
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		event.position = center
		event.global_position = center
		window.push_input(event, true)
		await process_frame
	if is_instance_valid(button):
		button.notification(Control.NOTIFICATION_MOUSE_EXIT)
	return bool(clicked[0])

func type_ui_text(field: LineEdit, text: String) -> bool:
	await reveal_ui_control(field)
	field.grab_focus()
	# SpinBox formats its field on deferred focus entry. Type only after that
	# frame, as a user would, so formatting cannot overwrite the key events.
	await process_frame
	field.select_all()
	var window := field.get_window()
	var erase := InputEventKey.new()
	erase.keycode = KEY_BACKSPACE
	erase.pressed = true
	window.push_input(erase, true)
	for index in text.length():
		var event := InputEventKey.new()
		event.pressed = true
		event.unicode = text.unicode_at(index)
		event.keycode = KEY_COMMA if text[index] == "," else (KEY_PERIOD if text[index] == "." else KEY_0 + event.unicode - 48)
		window.push_input(event, true)
		await process_frame
	var expected := text.replace(",", ".").to_float()
	if not field.has_focus() or not is_equal_approx(field.text.replace(",", ".").to_float(), expected):
		printerr("Trade keyboard input: expected %s, field %s, focused %s" % [text, field.text, field.has_focus()])
		return false
	return true

func verify_scenario(app, scenario: Dictionary) -> void:
	var country: String = "SWED" if scenario.id == "world_1400" else "AZTE"
	var start_time := Time.get_ticks_msec()
	print("Starting %s as %s" % [scenario.id, country])
	for i in app.country_menu.item_count:
		if app.country_menu.get_item_metadata(i).tag == country:
			app.country_menu.select(i)
			break
	app.setup_window.confirmed.emit()
	app.setup_window.hide()
	await process_frame
	if app.state.is_empty() or app.state.player_tag != country or app.state.territory_owner.size() != int(scenario.locations):
		fail("Could not start %s as %s: %s" % [scenario.id, country, app.notice.text])
		return
	var startup_ms := Time.get_ticks_msec() - start_time
	var stats: Dictionary = app.world_map.get_debug_stats()
	print("Country-label layout: %.3f ms; %d cached label outlines" % [stats.get("country_label_layout_ms", 0), stats.get("label_outline_cache", 0)])
	print("Country layout jobs: %d; %.3f MiB referenced ring payload" % [stats.country_label_jobs, stats.label_outline_mib])
	var expected_borders := 554845 if scenario.id == "world_1400" else 90730
	if stats.provinces != int(scenario.locations) or stats.meshes == 0 or stats.original_border_segments != expected_borders or stats.invalid_fill_parts != 0:
		fail("Scenario geometry did not render: " + str(stats))
		return
	var capital: String = app.state.countries[country].capital
	var centers: Dictionary = app.world_map.data.centers
	if not centers.has(capital):
		fail("Starting capital is missing from " + scenario.id)
		return
	var center: Vector2 = centers[capital]
	if app.world_map.get_province_at_screen(app.world_map.world_to_screen(center)) != capital:
		fail("Could not select the starting capital " + capital)
		return
	var inspection := Native.invoke("inspect", {"province": capital})
	if not inspection.get("ok", false) or inspection.province.urban + inspection.province.rural <= 0:
		fail("No population data for the starting capital " + capital)
		return
	if scenario.id == "north_america":
		var society := Native.invoke("society")
		if society.get("nation", {}).get("primary_culture") != "Nahua":
			fail("Expected the original Nahua primary culture for AZTE")
			return
	print("Campaign and capital verified. Advancing past the first month.")
	var month_start_time := Time.get_ticks_msec()
	for i in range(10):
		if app.state.day == 36:
			break
		if app.state.get("events", []).is_empty():
			await app.advance(36 - int(app.state.day))
		else:
			app._render_state(Native.invoke("event", {"option": 0}))
	if app.state.day != 36:
		fail("Campaign failed to run through a monthly tick: " + app.notice.text)
		return
	var monthly_ms := Time.get_ticks_msec() - month_start_time
	print("Monthly tick completed. Checking save/load.")
	var payload := Native.rules()
	payload.save_json = Native.invoke_raw("save")
	payload.map_json = FileAccess.get_file_as_string(scenario.map)
	var loaded := Native.invoke("load", payload)
	if not loaded.get("ok", false) or loaded.day != 36 or loaded.player_tag != country:
		fail("Scenario save round trip failed: " + str(loaded.get("message", "")))
		return
	var capture := OS.get_environment("WORLD_CONQUEST_CAPTURE")
	if not capture.is_empty():
		app.world_fit()
		await process_frame
		await RenderingServer.frame_post_draw
		var capture_status := root.get_texture().get_image().save_png(capture)
		if capture_status != OK:
			fail("Could not capture viewport: " + error_string(capture_status))
			return
	print("PASS %s as %s: %d provinces, %d rendered meshes, %d original borders, capital picking, monthly tick and save/load (%d ms to start, %d ms for 35 days)" % [
		scenario.id, country, stats.provinces, stats.meshes, stats.original_border_segments, startup_ms, monthly_ms])
	quit()

func fail(message: String) -> void:
	printerr("FAIL " + message)
	quit(1)
