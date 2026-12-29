extends "res://tools/regression_tabletop.gd"
## --script res://tools/voyage_navigation.gd -- --smoke [--qa-output=ABSOLUTE_DIRECTORY] [--small]
## Covers the historical selector chart and the expanded, live campaign view.
const Keys = preload("res://ui/keybindings.gd")
const Native = preload("res://ui/native_campaign.gd")
var app

func capture(label: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	var pic := root.get_texture().get_image()
	check(pic != null and pic.save_png(output.path_join(label + ".png")) == OK, "Save " + label)

func hit(key: int) -> void:
	var event := Keys.event_for(key)
	event.keycode = event.physical_keycode
	event.pressed = true
	root.push_input(event,true)
	event = event.duplicate()
	event.pressed = false
	root.push_input(event,true)

func mouse(point: Vector2, dbl := false, drag_to := Vector2.INF) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion,true)
	await settle()
	for down in [true,false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = point
		event.global_position = point
		event.pressed = down
		event.double_click = dbl and down
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		root.push_input(event,true)
		if down and drag_to.is_finite():
			motion = InputEventMouseMotion.new()
			motion.position = drag_to
			motion.global_position = drag_to
			motion.relative = drag_to - point
			motion.button_mask = MOUSE_BUTTON_MASK_LEFT
			root.push_input(motion,true)
			point = drag_to
		await settle()

func atlas() -> void:
	app._show_setup()
	await settle()
	app._open_nation_picker()
	await settle()
	var picker = app._nation_picker_dialog.find_child("NationPicker",true,false)
	if not check(picker != null and picker.texture != null and picker.picks != null,"Atlas matches"): return
	var bounds := Rect2(-7600,-5580,18500,11990)
	check(picker._atlas_bounds() == bounds,"Atlas is independent of live world")
	check(picker.catalog.world_rect[3] > bounds.size.y,"Campaign extends south")
	for mode: String in ["political","terrain","religious","trade"]:
		picker._mode(mode)
		await settle()
		check(picker.texture != null and not picker.preview_notice.visible,"Mode " + mode)
	picker._mode("political")
	check(picker.region_selector.item_count >= 9,"All historical charts")
	for i in range(1,picker.region_selector.item_count):
		picker.region_selector.select(i)
		picker._region_selected(i)
		await settle()
		var label := str(picker.region_selector.get_item_text(i))
		var focus: Array = picker.region_selector.get_item_metadata(i)
		var chart_center := Vector2(focus[0]+focus[2],focus[1]+focus[3]) * .5
		var point: Vector2 = picker.map_rect().position + (chart_center-bounds.position)/bounds.size * picker.map_rect().size
		check(Rect2(Vector2.ZERO,picker.map.size).has_point(point),label + " centred")
		if i in [1,3,4]: await capture("Nation-" + str(i))
	var tested := 0
	var fallback := picker.preview.country_points.duplicate() as Dictionary
	for tag: String in picker.country_tags:
		if not fallback.has(tag): continue
		picker.zoom = 8.0
		if not check(picker.select_nation(tag),"Picker " + tag): continue
		var screen: Vector2 = picker.map_rect().position + picker.point * picker.map_rect().size
		var row: Dictionary = picker._province_at(screen,picker.map_rect())
		check(row.get("owner","-") == tag,"Matching owner " + tag)
		var p: Dictionary = picker.catalog.provinces.get(picker.catalog.countries[tag].get("capital",""),{})
		if not p.is_empty():
			var expected: Vector2 = (Vector2(p.x,p.y)-bounds.position)/bounds.size
			check(expected.distance_to(picker._province_uv(p)) < .00001,"Province coordinate " + tag)
		tested += 1
	print(tested," nations")
	check(tested >= 102,"Complete capital pass")
	for tag in ["JASH","JMNG","JJOS"]:
		picker.preview.country_points.erase(tag)
		picker.select_nation(tag)
		var p: Dictionary = picker.catalog.provinces[picker.catalog.countries[tag].capital]
		var expected: Vector2 = (Vector2(p.x,p.y)-bounds.position)/bounds.size
		check(expected.distance_to(picker.point) < .00001,"Fallback " + tag)
	picker.preview.country_points = fallback
	app._close_nation_picker()
	app.setup_window.hide()
	await settle()

func run() -> void:
	root.gui_embed_subwindows = true
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	Keys.install("user://voyage_default_keys.cfg")
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = SIZE
	root.size = SIZE
	await settle()
	await atlas()
	var entry: Dictionary = {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	if not check(not entry.is_empty() and app.start_campaign(entry, "JASH"), "Open maintained Japan campaign"):
		printerr(app.notice.text)
		quit(1)
		return
	app._pause_clock()
	app._resume_after_event = false
	for i in 12:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog):
			app._event_answer(0)
		else:
			app._render_state(Native.invoke("event",{"option":0,"prime_map":true}))
		await settle()
	await settle()
	map = app.world_map
	var mini = app.minimap
	var compass = mini.compass
	print("Chart ",map.data.world_rect)
	if not check(compass.is_visible_in_tree(),"Compass available"):
		quit(1)
		return
	if "--small" in OS.get_cmdline_user_args():
		root.content_scale_size = Vector2i(1050,740)
		root.size = root.content_scale_size
		await settle()
	var initial := str(app.selected_province)
	var vision: Dictionary = map.data.visibility.duplicate()
	check(map.zoom == 1 and initial == app.state.countries.JASH.capital,"Initial capital")
	await capture("Kyoto")
	var builds := int(mini.raster_builds)
	var geom := int(mini.geometry_builds)
	await mouse(compass.get_global_rect().get_center())
	check(compass.panel.visible,"Open by mouse")
	check(not compass.panel.get_global_rect().intersects(app.sidebar.get_global_rect()),"Chart clears sidebar")
	var hawaii = compass._rows[2]
	var motion := InputEventMouseMotion.new()
	motion.position = hawaii.get_global_rect().get_center()
	motion.global_position = motion.position
	root.push_input(motion,true)
	await capture("Compass")
	check(compass._highlight == 2,"Mouse highlight")
	await mouse(hawaii.get_global_rect().get_center())
	check(not compass.panel.visible and map.screen_to_world(map.visible_map_rect().get_center()).distance_to(compass._targets[2]) < .02,"Travel by mouse")
	await capture("Hawaii")
	hit(KEY_M)
	await settle()
	check(compass.panel.visible,"Open by keyboard")
	hit(KEY_LEFT)
	await settle()
	hit(KEY_ENTER)
	await settle()
	check(not compass.panel.visible and map.screen_to_world(map.visible_map_rect().get_center()).distance_to(compass._targets[-1]) < .02,"Travel by keyboard")
	await capture("Ice")
	var target: Vector2 = mini.overview_rect().position + mini.overview_rect().size * Vector2(.35,.55)
	var center: Vector2 = map.data.world_rect.position + map.data.world_rect.size * Vector2(.35,.55)
	var saved := float(map.zoom)
	await mouse(mini.get_global_transform() * target)
	check(map.screen_to_world(map.visible_map_rect().get_center()).distance_to(center) < .1,"Click at open inspector")
	check(map.zoom == saved,"No zoom on click")
	await mouse(mini.get_global_transform() * target,true)
	check(map.zoom > saved,"Shortcut magnification")
	await mouse(mini.get_global_transform() * target,false,mini.get_global_transform() * mini.overview_rect().get_center())
	check(map.screen_to_world(map.visible_map_rect().get_center()).distance_to(map.data.world_rect.get_center()) < .1 and not mini._dragging,"Pan by dragging")
	check(compass.coordinates(compass._targets[2]).contains("W"),"Dateline")
	hit(KEY_M)
	await settle()
	hit(KEY_ESCAPE)
	await settle()
	check(not compass.panel.visible and app.selected_province == initial, "Esc dismisses only chart")
	var field := LineEdit.new()
	app.add_child(field)
	field.grab_focus()
	hit(KEY_M)
	await settle()
	check(not compass.panel.visible,"Do not interrupt typing")
	field.queue_free()
	await settle()
	for i in compass._targets.size():
		compass.toggle()
		compass._go(i)
		await settle()
		var center_world: Vector2 = map.screen_to_world(map.visible_map_rect().get_center())
		check(center_world.distance_to(compass._targets[i]) < .02,"Chart target %d" % i)
		check(mini.camera_rect().has_area() and mini._destination(mini.camera_rect().get_center()).distance_to(center_world) < .1,"Minimap follows %d" % i)
		if i == 1: await capture("Andaman")
	var focus: Vector2 = map.visible_map_rect().get_center()
	map.zoom_at(focus,1000.0)
	await capture("Detail")
	check(map.zoom == map.maximum_zoom and mini.camera_rect().has_area(),"Maritime close-up")
	check(mini._destination(mini.camera_rect().get_center()).distance_to(map.screen_to_world(focus)) < .1,"Magnified reticle tracks camera")
	map.zoom_at(focus,.00001)
	await settle()
	check(map.visible_map_rect().grow(1).encloses(projected(map._tabletop.outer_rect)), "Zoom out with inspector")
	check(map.data.visibility == vision,"No changes to fog")
	check(geom == mini.geometry_builds and builds == mini.raster_builds,"No rebuild during navigation")
	print("Camera ",compass._targets," mini ",mini.get_global_rect()," geometry ",mini.geometry_build_ms," texture ",mini.texture_bytes)
	app._clear_selection()
	map.fit_map()
	await capture("Overview")
	var local: Rect2 = map.get_global_transform().affine_inverse() * mini.get_global_rect()
	check(not local.intersects(projected(map._tabletop.outer_rect)), "Minimap clears the chart")
	map.focus_position(Vector2(-3900,5340),.67)
	await capture("Gulf")
	app._toggle_fog()
	await capture("Gulf-Revealed")
	map.fit_map()
	await capture("Unveiled")
	var partial := int(mini.partial_builds)
	mini._ownership_patched(PackedStringArray([initial]))
	await settle()
	check(mini.partial_builds == partial+1,"Incremental refresh")
	check(mini._raster.get_data() == mini._rasterize_overview(map.data).get_data(),"Patch matches full minimap")
	app._toggle_borders_only()
	await capture("Borders")
	app.queue_free()
	await settle()
	print("Camera checks ",checks," failures ",failures)
	quit(1 if failures>0 else 0)
