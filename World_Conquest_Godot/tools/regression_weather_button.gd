extends "res://tools/regression_japan_fog_toggle.gd"
## Run with --script res://tools/regression_weather_button.gd -- --smoke
## Uses the campaign HUD and the same mouse input as the fog regression.
const Preferences = preload("res://ui/game_preferences.gd")
var profile := "user://weather-button-%d-%d.cfg" % [OS.get_process_id(), Time.get_ticks_usec()]

func check_weather(app, expected: bool, label: String) -> void:
	var button: Button = app._weather_button
	check(button.button_pressed == expected and not button.tooltip_text.is_empty(), label + " control")
	check(app.world_map.weather_enabled == expected and app._preferences.values.japan_weather == expected, label + " display preference")

func check_layout(app, label: String) -> void:
	var hud: Control = app.mapmode_menu.get_parent()
	var previous: Control
	for item in hud.get_children():
		if not item is Control or not item.is_visible_in_tree(): continue
		var rect: Rect2 = item.get_global_rect()
		check(root.get_visible_rect().encloses(rect), label + " visible " + str(item.name))
		if previous != null:
			check(previous.get_global_rect().end.x <= rect.position.x, label + " no overlap at " + str(item.name))
		previous = item
	check(app._weather_button.is_visible_in_tree() and app._music_bar.is_visible_in_tree(), label + " weather and music available")
	check(app.notice.size.x > 0., label + " status text available")
	print(label, " window=", root.size, " canvas=", root.get_visible_rect().size,
			" weather width=", app._weather_button.size.x, " notice width=", app.notice.size.x)

func run() -> void:
	root.set_flag(Window.FLAG_NO_FOCUS, true)
	# Resize the physical window as Options does. Replacing the design canvas
	# with the physical size would disable the game's scaling for the whole HUD.
	root.size = Vector2i(1280,720)
	var app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.restore(profile)
	app._preferences.apply(app, {"muted": true}, false)
	await settle()
	app._show_setup()
	await settle()
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	if not check(app.state.get("player_tag") == "JASH", "Japan campaign started"):
		quit(1)
		return
	for i in 18:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event", {"option": 0}))
		await settle()
	app._pause_clock()
	app._clear_selection()
	var map = app.world_map
	var island := "JPN-000665"
	map.focus_province(island if map.data.centers.has(island) else app.state.countries.JASH.capital, 15.)
	await settle()
	var view := [map.zoom, map.offset]
	var sight: Dictionary = app.state.visibility.duplicate()
	var button: Button = app._weather_button
	check_weather(app, true, "Enabled by default")
	check_layout(app, "1280")
	check(app.notice.size.x > 200., "Notice retains the music HUD's minimum space")
	await capture("WeatherHUD")
	await click(button)
	check_weather(app, false, "One click off")
	check(view == [map.zoom, map.offset] and sight == app.state.visibility, "Camera and campaign sight preserved")
	var saved := Preferences.new()
	saved.restore(profile)
	check(not saved.values.japan_weather, "Weather off persists in a fresh preferences instance")
	app._open_options()
	await settle()
	check(not app._options.controls.japan_weather.button_pressed, "Options follow HUD")
	app._options.controls.japan_weather.button_pressed = true
	app._options._back()
	await settle()
	check_weather(app, false, "Cancel leaves weather off")
	var key := InputEventKey.new()
	key.keycode = KEY_F10
	key.pressed = true
	root.push_input(key, true)
	await settle()
	saved.restore(profile)
	check(not saved.values.japan_closeup and not saved.values.japan_weather, "F10 saves detail without changing weather")
	await click(app._fog_button)
	await click(app._borders_only_button)
	check_weather(app, false, "Fog and borders independent")
	check(map.borders_only and app._fog_button.button_pressed, "Both other filters on")
	check_layout(app, "1280 filters on")
	await capture("WeatherOff")
	root.size = Vector2i(960,540)
	await settle()
	check_layout(app, "960")
	await click(button)
	check_weather(app, true, "One click on")
	check(map.borders_only and not app.state.developer.get("reveal_map", false), "Weather keeps borders and fog of war")
	saved.restore(profile)
	check(saved.values.japan_weather and not saved.values.japan_closeup, "Weather on persists without changing detail")
	await click(app._borders_only_button)
	await click(app._fog_button)
	check_weather(app, true, "Persists after returning to political map")
	check_layout(app, "960 restored")
	await capture("WeatherSmall")
	print("Weather button checks=", checks, " failures=", failures)
	quit(1 if failures else 0)
