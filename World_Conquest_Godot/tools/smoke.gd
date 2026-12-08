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
	app._show_next_event()
	if is_instance_valid(app.event_dialog):
		fail("Campaign event opened over the exclusive setup window")
		return
	app.setup_window.hide()
	await process_frame
	await process_frame
	if app.state.day != 1 or app.state.player_tag != "JASH" or app.state.territory_owner.size() != 663:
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
		fail("The four-level clock or Space pause did not work")
		return
	var budget := Native.invoke("budget", {"kind": "taxation", "value": 55})
	var project := Native.invoke("build", {"province": "JPN-000632", "building": "Armory"})
	var subject := Native.invoke("society")
	if not budget.get("ok", false) or not project.get("ok", false) or subject.get("cultures", {}).is_empty():
		fail("Finance, construction, or society action failed: " + str(project))
		return
	await app.advance(35)
	if app.state.day != 36 or app.state.countries.JASH.treasury == start_gold:
		fail("Native monthly simulation did not advance: " + app.notice.text)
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
	if not axes.get("jobs", {}).has("Armory"):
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
	var peace := Native.invoke("peace_offer", {"country": "JHOS"})
	if peace.get("offer", {}).get("truce_days", 0) != 730:
		fail("Could not build peace offer")
		return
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
	if not verify_finance_controls(app):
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
	print("PASS native library, setup, original Japan map, inspect, modal events, four-level clock, Finance and Trade Routes, buildings, society, monthly economy, map layers, save/load, right-click movement/stop, declaration and peace")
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
	for level in range(1, 5):
		app.speed.speed_requested.emit(level)
		if app._clock_level != level or not app.timer.is_stopped():
			return false
	app.speed.speed_requested.emit(5)
	if app._clock_level != 4:
		return false
	var key := InputEventKey.new()
	key.keycode = KEY_SPACE
	key.pressed = true
	app._input(key)
	if app.timer.is_stopped() or not is_equal_approx(app.timer.wait_time, 0.12):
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
	app._open_finance()
	if not is_instance_valid(app._finance_menu) or not app._economy_window.visible:
		return false
	app._finance_menu.budget_requested.emit("taxation", 61)
	if int(app.state.countries.JASH.budget.taxation) != 61:
		return false
	var data := Native.invoke("finance", {"compact": true})
	var choices: Array = data.get("market", {}).get("policies", {}).keys()
	if choices.is_empty():
		return false
	var hub: String = choices[0]
	var destinations: Array = data.market.centres.keys().filter(func(target): return target != hub)
	if destinations.is_empty():
		return false
	var target: String = destinations[0]
	app._finance_menu.routes_requested.emit(hub)
	if not is_instance_valid(app._trade_routes_menu):
		return false
	app._trade_routes_menu.manual_requested.emit({target: 42.0})
	var updated := Native.invoke("finance", {"compact": true})
	if not updated.market.policies[hub].manual or updated.market.policies[hub].shares.get(target) != 42.0:
		return false
	app._dismiss_economy_page()
	if not is_instance_valid(app._finance_menu):
		return false
	app._finance_menu.routes_requested.emit(hub)
	if not is_instance_valid(app._trade_routes_menu):
		return false
	app._trade_routes_menu.automatic_requested.emit()
	var automatic := Native.invoke("finance", {"compact": true})
	if automatic.market.policies[hub].manual or not automatic.market.policies[hub].shares.is_empty():
		return false
	app._dismiss_economy_page()
	app._dismiss_economy_page()
	return not is_instance_valid(app._economy_window)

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
