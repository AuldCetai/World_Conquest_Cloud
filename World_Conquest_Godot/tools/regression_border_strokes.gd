extends SceneTree
## Shared-edge classes, incremental transfers and subpixel coverage in screen space.
const MapData = preload("res://map/map_data.gd")
const Border = preload("res://map/border_layer.gd")
const Highlight = preload("res://map/highlight_layer.gd")
var failures: Array[String] = []
var checks := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures.append(message)
		printerr("FAIL ",message)

func sample_map(packed: bool) -> RefCounted:
	var map := MapData.new()
	map.scenario.id = "japan_1400"
	map.province_ids.assign(["a","b","c","ocean","bay"])
	for id in map.province_ids:
		map.provinces[id] = {"owner":"Blue" if id in ["a","b"] else "Red",
				"water":id in ["ocean","bay"]}
	var rows := [[-800,0,800,0,0,1], [-800,25,800,25,1,2], [-800,45,800,45,0,3],
			[-800,55,800,55,4,0], [-800,70,800,70,4,3], [-800,85,800,85,2,-1]]
	if packed:
		for row: Array in rows:
			for n in row: map.border_rows.append(n)
	else:
		map.edges = rows
	return map

func measure(view: SubViewport, border: Node2D, zoom: float, y: float, phase: float, x: float = 0.0) -> float:
	border.scale = Vector2.ONE * zoom
	border.position = Vector2(30.0 - x*zoom, 48.0 + phase - y*zoom)
	border.view_zoom = zoom
	await process_frame
	await RenderingServer.frame_post_draw
	var frame := view.get_texture().get_image()
	var dark := 0.0
	for ix in range(32,64):
		for iy in range(43,54):
			dark += 1.0 - frame.get_pixel(ix,iy).g
	return dark/32.0

func test_highlights(view: SubViewport) -> void:
	var data := sample_map(true)
	var border := Border.new()
	view.add_child(border)
	await border.configure(data)
	var highlight := Highlight.new()
	view.add_child(highlight)
	data.meshes["a"] = border.get_node("Provinces").mesh
	highlight.configure(data, border)
	var hover: MeshInstance2D = highlight.get_node("Hover")
	var selection: MeshInstance2D = highlight.get_node("Selection")
	highlight._display_outline(hover, "a")
	var original := hover.mesh
	check(original != null, "hover has an outline mesh")
	highlight.view_zoom = 24.0
	highlight._display_outline(hover, "")
	highlight._display_outline(selection, "a")
	check(hover.mesh == null and selection.mesh == original, "selecting the hovered province reuses its outline")
	check(selection.material.get_shader_parameter("view_zoom") == 24.0, "selection width follows zoom without rebuilding geometry")
	highlight.configure(data, border)
	check(highlight._mesh_cache.is_empty(), "reloading Japan clears old highlight meshes")
	data.scenario.id = "world_1400"
	await border.configure(data)
	highlight.configure(data, border)
	check(highlight.get_child_count() == 0, "Japan highlight nodes do not leak into world mode")
	check(border.get_node("Provinces").material.shader == Border.STROKE_SHADER, "world mode retains original border material")
	highlight.free()
	border.free()

func test_frontier_joins(view: SubViewport) -> void:
	var data := sample_map(true)
	data.border_rows.clear()
	for x in range(0, 128, 8):
		data.border_rows.append_array(PackedFloat32Array([x,48.5,x+8,48.5,0,2]))
	var border := Border.new()
	view.add_child(border)
	await border.configure(data)
	await process_frame
	await RenderingServer.frame_post_draw
	var frame := view.get_texture().get_image()
	var brightest := 0.0
	for x in range(4,124):
		brightest = maxf(brightest, frame.get_pixel(x,48).g)
	check(brightest < 0.3, "the bright frontier rim never cuts across connected segments")
	border.free()

func test_occupation(view: SubViewport) -> void:
	var paint := Polygon2D.new()
	paint.polygon = PackedVector2Array([Vector2.ZERO, Vector2(400,0), Vector2(400,400), Vector2(0,400)])
	paint.color = Color.RED
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://map/political_fill.gdshader")
	mat.set_shader_parameter("natural_political",true)
	mat.set_shader_parameter("occupied",true)
	mat.set_shader_parameter("controller_color",Color.GREEN)
	paint.material = mat
	view.add_child(paint)
	for z: float in [0.45,2.,24.]:
		paint.scale = Vector2.ONE*z
		await process_frame
		await RenderingServer.frame_post_draw
		var frame := view.get_texture().get_image()
		var bands := 0
		for x in range(1,128):
			if frame.get_pixel(x,48).g > 0.5 and frame.get_pixel(x-1,48).g <= 0.5:
				bands += 1
		check(bands >= 3 and bands <= 8, "occupation bands stay readable at zoom %s" % z)
	paint.free()

func run() -> void:
	var view := SubViewport.new()
	view.size = Vector2i(128,96)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var paper := ColorRect.new()
	paper.size = Vector2(view.size)
	paper.color = Color.WHITE
	view.add_child(paper)
	var stats := {}
	for packed in [false,true]:
		var data = sample_map(packed)
		var border := Border.new()
		view.add_child(border)
		await border.configure(data)
		check(border.province_lines.size() == 4, "only true land-land edges appear in province batch")
		check(border.coast_lines.size() == 6 and border.water_lines.size() == 2, "both coast orientations, unmatched shore, and water zones")
		check(border.nation_lines.size() == 2, "a land-water boundary cannot become a national frontier")
		check(border.province_outline("a").size() == 6, "inspected province keeps original clickable outline")
		var province_mesh = border.get_node("Provinces").mesh
		var coast_batch = border.get_node("Coasts")
		border.set_physical_coast(true)
		check(not coast_batch.visible, "physical shoreline replaces map-ink coastline")
		border.set_physical_coast(false)
		check(coast_batch.visible, "analytical map restores ordinary coastline")
		data.provinces["a"].owner = "Red"
		await border.rebuild()
		check(border.nation_lines.size() == 4 and border.coast_lines.size() == 6, "land ownership change updates frontiers without reclassifying coast")
		check(province_mesh == border.get_node("Provinces").mesh, "ownership change keeps the internal border mesh")
		data.provinces["a"].owner = "Blue"
		await border.rebuild()
		if packed and DisplayServer.get_name() != "headless":
			for z: float in [0.45,1.0,8.0,16.0,24.0]:
				for phase: float in [0.0,.38]:
					var province := await measure(view,border,z,0.,phase)
					var nation := await measure(view,border,z,25.,phase)
					stats[str(z)+"/"+str(phase)] = [province,nation]
					check(province > .21 and province < .50, "internal province line remains a readable hairline")
					check(nation > province*2.7 and nation < 1.9, "national line remains distinct and at most two pixels of ink")
		border.free()
	if DisplayServer.get_name() != "headless":
		var lake_map := sample_map(true)
		lake_map.border_rows = PackedFloat32Array([1200,1573,1330,1573,0,1])
		var lake_border := Border.new()
		view.add_child(lake_border)
		await lake_border.configure(lake_map)
		lake_border.set_physical_coast(true)
		check(await measure(view,lake_border,8.,1573.,0.,1240.) > .2, "province border is visible on the dry approach to Lake Biwa")
		check(await measure(view,lake_border,8.,1573.,0.,1278.) < .02, "the same province border is masked under Lake Biwa")
		lake_border.set_physical_coast(false)
		check(await measure(view,lake_border,8.,1573.,0.,1278.) > .2, "analytical maps retain the complete province edge")
		lake_border.free()
		await test_frontier_joins(view)
		await test_occupation(view)
	await test_highlights(view)
	print("Border profiles ",stats)
	print("%s %d border checks" % ["PASS" if failures.is_empty() else "FAIL",checks])
	quit(0 if failures.is_empty() else 1)
