extends SceneTree
## Run with GL: Godot.exe --path . --script res://tools/tune_border_regression.gd -- --smoke
## Uses an unsaved campaign. Compare each tiled render against its individual
## source meshes in the same viewport, independent of animated weather/water.

const SIZE := Vector2i(1600, 900)
const MODES := ["Political", "Provinces", "Terrain", "Roads", "Local Culture",
		"Religion", "Markets", "Trade goods", "Regions", "Areas", "Political"]
var checks := 0
var failures := 0
var sampled_pixels := 0
var campaign
var chart

func _initialize() -> void:
	if "--smoke" not in OS.get_cmdline_user_args() or DisplayServer.get_name() == "headless":
		printerr("This visual regression requires --smoke and a rendering device.")
		quit(2)
		return
	create_timer(180).timeout.connect(func(): printerr("Map regression timeout"); quit(1))
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)

func settle() -> void:
	for i in 6: await process_frame

func run() -> void:
	root.gui_embed_subwindows = true
	root.set_disable_input(true)
	campaign = load("res://ui/Main.tscn").instantiate()
	root.add_child(campaign)
	campaign._preferences.apply(campaign, {"language": "en", "muted": true,
			"show_country_names": true, "show_capitals": true, "show_armies": true}, false)
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = SIZE
	root.size = SIZE
	await settle()
	var scenario: Dictionary = {}
	for item: Dictionary in campaign.scenarios:
		if item.id == "japan_1400": scenario = item
	if scenario.is_empty() or not campaign.start_campaign(scenario, "JASH"):
		printerr("Could not start the East Asia campaign.")
		quit(1)
		return
	campaign._pause_clock()
	campaign._clear_selection()
	chart = campaign.world_map
	if not campaign.state.developer.get("reveal_map", false):
		await campaign._act("developer_option", {"option":"reveal_map", "enabled":true})
	await settle()
	var home: String = chart.data.countries.JASH.capital
	await inspect_map(home)
	await inspect_paint(home)
	campaign.queue_free()
	await settle()
	print("Map tiles and labels: ", checks, " checks, ", sampled_pixels, " sampled pixels, ", failures, " failures")
	quit(1 if failures else 0)

func inspect_map(home: String) -> void:
	var borders = chart.border_layer
	var overlay = chart.overlay_layer
	var capitals = overlay.capital_emblems
	var paint = chart.political_layer
	var first_tile = borders._province_batch.mesh
	check(borders._province_batch.get_child_count() > 0, "Spatial border culling enabled")
	chart.fit_map()
	await settle()
	check(home in capitals.drawn_capitals, "Player capital survives de-cluttering")
	check(chart.data.countries.JMNG.capital in capitals.drawn_capitals, "Major capital retained")
	check(capitals.drawn_capitals.size() < capitals.seats.size(), "Fewer stars on the atlas")
	var nearest := INF
	for id: String in capitals.drawn_capitals:
		for other: String in capitals.drawn_capitals:
			if id == other: continue
			var distance: float = chart.data.centers[id].distance_to(chart.data.centers[other])
			nearest = minf(nearest, distance * chart.zoom)
	check(nearest >= 13.49, "No overlapping capital stars")
	var visibility: int = chart.data.visibility[home]
	chart.data.visibility[home] = 1
	capitals.queue_redraw()
	await settle()
	check(home not in capitals.drawn_capitals, "Fog hides capital")
	chart.data.visibility[home] = visibility
	chart.set_borders_only(true)
	await settle()
	check(capitals.drawn_capitals.is_empty(), "No stars in borders-only mode")
	check(not paint.is_visible_in_tree() and borders._province_batch.get_child(0).is_visible_in_tree(),
			"Only province outlines visible")
	chart.set_borders_only(false)
	await settle()
	check(home in capitals.drawn_capitals, "Capital restored")
	for tag in ["JASH", "JMNG", "PTON", "XNYU"]:
		var id: String = chart.data.countries[tag].capital
		chart.focus_province(id, 12.0)
		await settle()
		check(id in capitals.drawn_capitals, "Local capital visible " + tag)
		var position: Vector2 = chart.world_to_screen(chart.data.centers[id])
		check(chart.get_province_at_screen(position) == id, "Capital hit " + tag)
		chart.set_selected_province(id)
		await settle()
		check(chart.highlight_layer.get_node("Selection").mesh != null, "Highlight " + tag)
	check(borders._province_batch.mesh == first_tile, "Zoom preserves province batch")
	check(paint._paint_index.size() == paint.province_meshes.size(), "All land polygons painted")
	for z in [2.4, 5.8, 6.5, 7.1, 8.0, 12.0]:
		chart.focus_province(home, z)
		await settle()
		var opacity: Vector2 = overlay.name_opacities()
		check(opacity.x * opacity.y == 0.0, "Realm/province ink transition at " + str(z))
	for mode in ["Markets", "Trade goods", "Political"]:
		chart.set_map_mode(mode)
		chart.focus_province(home, 5.0)
		await settle()
		var clear := true
		for star: String in capitals.drawn_capitals:
			for card: Dictionary in overlay.army_hit_boxes:
				if card.body_rect.grow(5.5).has_point(overlay._point(star)): clear = false
		check(clear, "No capital star inside an army card in " + mode)

func inspect_paint(home: String) -> void:
	var borders = chart.border_layer
	var paint = chart.political_layer
	var capitals = chart.overlay_layer.capital_emblems
	var original_frontiers: PackedVector2Array = borders.nation_lines.duplicate()
	var edges: PackedFloat32Array = borders.packed_edges.duplicate()
	var outline: PackedVector2Array = borders.province_outline(home)
	var original_mesh = chart.data.meshes[home]
	var tile_mesh = borders._province_batch.mesh
	var context = paint.get_parent()
	var old_index: int = paint.get_index()
	var view := SubViewport.new()
	view.size = Vector2i(1050, 680)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var paper := ColorRect.new()
	paper.size = Vector2(view.size)
	paper.color = Color("2f5971")
	view.add_child(paper)
	paint.reparent(view, false)
	var atlas: Rect2 = chart.data.world_rect
	var fit := minf(view.size.x / atlas.size.x, view.size.y / atlas.size.y)
	for mode: String in MODES:
		paint.mode = mode
		paint.refresh()
		await compare(view, paint, atlas.get_center(), fit, mode)
	var location: Vector2 = chart.data.centers[home]
	await compare(view, paint, location, 5.25, "Original capital")
	chart.set_province_control(home, "JASH", "JMNG")
	await settle()
	check(chart.data.owner(home) == "JASH", "Occupation preserves ownership")
	check(borders.nation_lines == original_frontiers, "Occupation preserves borders")
	var pixel: Vector2i = paint._paint_index[home]
	var shadow := pixel + Vector2i(0, paint._paint_width)
	check(paint._paint_image.get_pixelv(shadow).a > 0.3, "Occupation pigment set")
	await compare(view, paint, location, 5.25, "Occupation hatching")
	# Transferring to an adjacent country must remove a shared border.
	var neighbour := ""
	for index: int in borders.province_edge_indices[home]:
		var left: String = chart.data.province_ids[int(edges[index + 4])]
		var right := int(edges[index + 5])
		if right < 0: continue
		var candidate: String = chart.data.province_ids[right] if left == home else left
		if not chart.data.is_water(candidate) and chart.data.owner(candidate) != "JASH":
			neighbour = chart.data.owner(candidate)
			break
	check(not neighbour.is_empty(), "Adjacent country available")
	chart.set_province_control(home, neighbour)
	await settle()
	check(chart.data.owner(home) == neighbour, "Ownership changed")
	check(borders.nation_lines != original_frontiers, "Shared border changed")
	check(home not in capitals.seats, "Lost capital removed")
	check(paint._paint_image.get_pixelv(shadow).a == 0.0, "Occupation pigment removed")
	await compare(view, paint, location, 5.25, "Ceded capital")
	chart.set_province_control(home, "JASH")
	await settle()
	check(borders.nation_lines == original_frontiers, "Original national outlines restored")
	check(borders.packed_edges == edges and borders.province_outline(home) == outline, "Source borders preserved")
	check(paint.province_meshes[home].mesh == original_mesh and borders._province_batch.mesh == tile_mesh,
			"Changes preserve original geometry")
	check(home in capitals.seats, "Restored capital present")
	await compare(view, paint, location, 5.25, "Restored capital")
	for tag in ["JMNG", "PTON", "XNYU"]:
		var id: String = chart.data.countries[tag].capital
		await compare(view, paint, chart.data.centers[id], 2.35, tag)
	paint.reparent(context, false)
	context.move_child(paint, old_index)
	view.queue_free()
	await settle()

func compare(view: SubViewport, paint: Node2D, at: Vector2, z: float, label: String) -> void:
	paint.scale = Vector2.ONE * z
	paint.position = Vector2(view.size) * 0.5 - at * z
	await process_frame
	await RenderingServer.frame_post_draw
	var actual := view.get_texture().get_image()
	for node in paint.get_children():
		node.visible = node.name == "ProvinceDetails"
	await process_frame
	await RenderingServer.frame_post_draw
	var reference := view.get_texture().get_image()
	for node in paint.get_children():
		node.visible = node.name != "ProvinceDetails"
	var worst := 0.0
	for x in range(1, actual.get_width(), 4):
		for y in range(1, actual.get_height(), 4):
			sampled_pixels += 1
			var d := actual.get_pixel(x, y) - reference.get_pixel(x, y)
			worst = maxf(worst, maxf(absf(d.r), maxf(absf(d.g), absf(d.b))) * 255.0)
	# Palette storage and the framebuffer each quantize to 8 bits per channel.
	check(worst <= 2.1, "%s exceeded palette tolerance (max %.2f)" % [label, worst])
