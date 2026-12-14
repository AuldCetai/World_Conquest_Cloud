extends SceneTree

const Native = preload("res://ui/native_campaign.gd")
var output := ""
var failures := 0
var checks := 0

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):
			output = arg.trim_prefix("--qa-output=")
			DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", message)

func settle() -> void:
	for i in 8: await process_frame

func capture(filename: String) -> void:
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(filename + ".png")) == OK, "Save " + filename)

func click(button: Button) -> void:
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		event.position = button.get_global_rect().get_center()
		root.push_input(event, true)
	await settle()

func run() -> void:
	root.size = Vector2i(1540, 990)
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup()
	await settle()
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	for i in 18:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event", {"option": 0}))
		await settle()
	app._pause_clock()
	var map = app.world_map
	var button: Button = app._borders_only_button
	check(button.is_visible_in_tree() and button.get_index() == app.mapmode_menu.get_index() + 1, "Next to selector")
	check(root.get_visible_rect().encloses(button.get_global_rect()), "Button on screen")
	var capital: String = app.state.countries.JASH.capital
	map.focus_province(capital, 3.2)
	map.set_selected_province(capital)
	await settle()
	var original := [map.zoom, map.offset, map.selected_province, map.data.visibility.duplicate(), map.fog_layer.visible]
	await capture("Political")
	await click(button)
	check(map.borders_only and button.button_pressed and button.text == "Restore map", "Visible toggle state")
	check(not map.political_layer.visible and not map.highlight_layer.visible, "No colour or selection")
	check(map.overlay_layer.army_hit_boxes.is_empty() and map.overlay_layer.battle_hit_boxes.is_empty(), "No hidden hits")
	check(original == [map.zoom, map.offset, map.selected_province, map.data.visibility, map.fog_layer.visible], "Camera, selection and fog preserved")
	var drawn := []
	for batch in map.border_layer.stroke_batches:
		if batch.is_visible_in_tree(): drawn.append(str(batch.name))
	check(drawn == ["Provinces"], "Only province strokes " + str(drawn))
	await capture("BordersOnly")
	var original_owner: String = map.data.owner(capital)
	map.apply_state({"territory_owner": {capital: "neutral"}})
	await settle()
	check(not map.political_layer.visible, "Ownership changes keep the political layer hidden")
	for batch in map.border_layer.stroke_batches:
		if batch.name.begins_with("Countries_"):
			check(not batch.visible, "Rebuilt national borders stay hidden")
	map.apply_state({"territory_owner": {capital: original_owner}})
	await click(button)
	check(not map.borders_only and not button.button_pressed and map.highlight_layer.visible and map.political_layer.visible, "Restore political")
	app._choose_map_mode("Development")
	app._preferences.apply(app, {"show_borders": false, "show_armies": false}, false)
	await click(button)
	check(map.border_layer.visible and not map.preferred_borders(), "Temporary borders")
	app._preferences.apply(app, {"show_borders": true}, false)
	check(map.preferred_borders(), "Options can enable borders while forced")
	app._preferences.apply(app, {"show_borders": false}, false)
	check(map.border_layer.visible and not map.preferred_borders(), "Options defer hiding borders until exit")
	map.focus_province(capital, 8.5)
	await settle()
	await capture("BordersOnlyDetail")
	await app.advance(1)
	await settle()
	check(map.borders_only and not map.political_layer.visible and map.overlay_layer.borders_only, "Preserved on day update")
	await click(button)
	check(not map.show_armies and not map.border_layer.visible, "Original options restored")
	check(map.political_layer.mode == "Development" and not map.political_layer.mode_values.is_empty(), "Native map restored")
	await click(button)
	app.mapmode_menu.item_selected.emit(0)
	await settle()
	check(not map.borders_only and not button.button_pressed and map.political_layer.mode == app.mapmode_menu.get_item_text(0), "Selecting a layer exits borders only")
	print("Japan borders only checks=", checks, " failures=", failures)
	quit(1 if failures else 0)
