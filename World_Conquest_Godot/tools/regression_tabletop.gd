extends SceneTree
## --script res://tools/regression_tabletop.gd -- --smoke [--qa-output=ABSOLUTE_DIRECTORY]
## Uses a paused, disposable Japan campaign. No saves or preferences are written.
const SIZE := Vector2i(1600, 900)
var output := ""
var checks := 0
var failures := 0
var map


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if "--smoke" not in args:
		printerr("Run with -- --smoke")
		quit(2)
		return
	for arg in args:
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if not output.is_empty() and (not output.is_absolute_path() or DirAccess.make_dir_recursive_absolute(output) != OK):
		printerr("Cannot open screenshot directory ", output)
		quit(2)
		return
	create_timer(120).timeout.connect(func(): printerr("Tabletop timeout"); quit(1))
	run.call_deferred()


func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok


func settle() -> void:
	for i in 8: await process_frame


func capture(label: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	var path := output.path_join(label + ".png")
	check(image != null and image.get_size() == SIZE and image.save_png(path) == OK, "Save " + path)


func projected(area: Rect2) -> Rect2:
	return Rect2(map.world_to_screen(area.position), area.size * map.zoom)


func corner(label: String, edge: Vector2, wood: Vector2, target: Vector2) -> void:
	map.fit_map()
	map.zoom_at(map.world_to_screen(edge), 4.5)
	map._pan(map.size * target - map.world_to_screen(edge))
	await capture(label)
	var point: Vector2 = map.world_to_screen(wood)
	check(map.visible_map_rect().has_point(point), label + " wood visible")
	check(map.hover_target(point).is_empty() and map.get_province_at_screen(point).is_empty(), label + " no province on the wood")


func run() -> void:
	root.gui_embed_subwindows = true
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en", "dark_theme":true, "muted":true}, false)
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = SIZE
	root.size = SIZE
	await settle()
	var entry: Dictionary = {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	if not check(not entry.is_empty() and app.start_campaign(entry, "JASH"), "Open maintained Japan campaign"):
		quit(1)
		return
	app._pause_clock()
	app._clear_selection()
	await settle()
	map = app.world_map
	var frame := map.get_node_or_null("TabletopFrame") as Node2D
	if not check(frame != null, "Map owns a tabletop frame"):
		quit(1)
		return
	var inner: Rect2 = frame.get("inner_rect")
	var outer: Rect2 = frame.get("outer_rect")
	check(inner.grow(0.01).encloses(map.data.world_rect), "All regional charts remain on the playable side")
	check(outer.grow(-0.01).encloses(inner), "Wood surrounds all four edges")
	map.fit_map()
	var fit_zoom: float = map.zoom
	print("Tabletop inner ", inner, " outer ", outer, " fitted ", projected(outer))
	app._toggle_borders_only()
	await capture("01-tabletop")
	check(map.borders_only and frame.is_visible_in_tree(), "Frame remains in borders-only mode")
	check(map.visible_map_rect().grow(1.0).encloses(projected(outer)), "Fit includes the outer frame")
	var mini: Rect2 = map.get_global_transform().affine_inverse() * app.minimap.get_global_rect()
	check(not mini.intersects(projected(outer)), "Minimap clears the corner")
	map.zoom_at(Vector2(15, 15), 4.0)
	check(map.visible_map_rect().intersects(projected(inner)), "Wheel over the desk keeps the board in reach")
	map.zoom_at(Vector2(15, 15), 0.01)
	check(map.visible_map_rect().grow(1.0).encloses(projected(outer)), "Wheel zoom out frames the entire board")
	await corner("02-northwest", inner.position, inner.position.lerp(outer.position, 0.5), Vector2(0.18, 0.26))
	await corner("03-southeast", inner.end, inner.end.lerp(outer.end, 0.5), Vector2(0.75, 0.74))
	await corner("07-northeast", Vector2(inner.end.x, inner.position.y), Vector2(inner.end.x, inner.position.y).lerp(Vector2(outer.end.x, outer.position.y), 0.5), Vector2(0.81, 0.26))
	for sign_value in [-1, 1]:
		map._pan(Vector2.ONE * sign_value * 10000000)
		check(map.visible_map_rect().intersects(projected(map.data.world_rect)), "Long drag keeps map reachable")
	app._choose_map_mode("Political")
	var capital: String = app.state.countries.JASH.capital
	map.focus_province(capital, 4.0)
	await capture("04-kyoto")
	check(not frame.visible, "No tabletop draw over inland detail")
	var focus: Vector2 = map.visible_map_rect().get_center()
	check(not map.borders_only and map.get_province_at_screen(focus) == capital, "Kyoto remains pickable in Political mode")
	var wheel := InputEventMouseButton.new()
	wheel.position = focus + Vector2(95, 37)
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.pressed = true
	var anchor: Vector2 = map.screen_to_world(wheel.position)
	map._gui_input(wheel)
	check(map.zoom > 4.0 and anchor.distance_to(map.screen_to_world(wheel.position)) < 0.01, "Wheel zoom preserves the point under the cursor")
	map.fit_map()
	await settle()
	check(is_equal_approx(fit_zoom, map.zoom) and frame.is_visible_in_tree(), "Fit restores frame after mode change and zoom")
	check(map.get_node("TabletopFrame") == frame and frame.get("outer_rect") == outer, "Camera changes reuse the same world-sized frame")
	await capture("05-political")
	check(not map.overlay_layer.army_hit_boxes.is_empty(), "Army markers at board scale")
	for marker: Dictionary in map.overlay_layer.army_hit_boxes:
		check(projected(inner).grow(0.1).encloses(marker.rect), "Marker and hit target stay off the frame " + marker.id)
	app._select_province(capital)
	await settle()
	map.fit_map()
	await capture("06-inspector")
	check(app.sidebar.visible and map.visible_map_rect().grow(1.0).encloses(projected(outer)), "Board clears open inspector")
	var sample := Rect2(-2300, -180, 6400, 3820)
	frame.configure(sample)
	check(frame.inner_rect == sample and frame.outer_rect == sample.grow(inner.position.x - outer.position.x), "New bounds move the corners without scaling the rails")
	app.queue_free()
	await settle()
	print("Tabletop ", checks, " checks, ", failures, " failures")
	quit(1 if failures else 0)
