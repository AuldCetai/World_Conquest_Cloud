extends SceneTree
## Standalone relief and shoreline probe. Run with --smoke and optionally
## --qa-output=ABSOLUTE_DIRECTORY to retain the rendered samples.
const Ocean = preload("res://map/region_landscape.gd")
const Hydro = preload("res://map/island_hydro.gd")
var streams
const Island = preload("res://map/island_relief.gd")
const SIZE := Vector2i(1280,720)
var sheet
var terrain
var world := Node2D.new()
var checks := 0
var failures := 0
var output := ""

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args() or DisplayServer.get_name()=="headless":
		printerr("Island checks require a rendering device and --smoke.")
		quit(2)
		return
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	verify.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		push_error("FAIL "+label)
	return ok

func sample(label: String, at: Vector2, zoom: float) -> void:
	world.position = Vector2(SIZE)*.5-at*zoom
	world.scale = Vector2.ONE*zoom
	sheet.set_view(zoom,"Political")
	terrain.update_camera(Rect2(),zoom)
	streams.update_camera(Rect2(),zoom)
	await process_frame
	await RenderingServer.frame_post_draw
	var pic := root.get_texture().get_image()
	if not output.is_empty():
		check(pic.save_png(output.path_join(label+".png"))==OK,label)
	var green := 0
	var stone := 0
	for j in range(0,SIZE.y,6):
		for i in range(0,SIZE.x,6):
			var col := pic.get_pixel(i,j)
			if col.g>col.b*1.22 and col.r>.072 and col.g>.184: green += 1
			if col.r>col.b and col.r>.134: stone += 1
	if label in ["Hawaii","Haleakala","Java","Borneo","Sumatra","Andaman","Coral","NewZealand"]:
		check(green>50 or stone>100,label+" has visible land")
	if label=="Interior": check(green==0 and stone==0,"Inland veil retained")
	print(label," green ",green," rocky ",stone)

func verify() -> void:
	root.content_scale_size = SIZE
	root.size = SIZE
	root.add_child(world)
	var file := FileAccess.open(Island.PATH,FileAccess.READ)
	if not check(file!=null,"Missing island atlas"):
		quit(1)
		return
	var model = {"map_size":Vector2(3000,2400),"world_rect":Rect2(-7600,-5580,21600,25600),
		"modules":[{"id":"korea"},{"id":"frontier"},{"id":"bluewater"}],
		"scenario":{"id":"japan_1400","ocean_expansion_version":1},"background":preload("res://Assets/backgrounds/japan_1400_natural_v230.png")}
	var vertices := PackedVector2Array()
	file.seek(32)
	var water_file := FileAccess.open(Hydro.PATH,FileAccess.READ)
	water_file.seek(24)
	for land in ["frontier","bluewater"]:
		var polygon := FileAccess.get_file_as_string("res://data/regions/%s/unknown_lands.json" % land)
		check(file.get_buffer(32)==polygon.strip_edges().sha256_buffer(),"Source hash "+land)
		check(water_file.get_buffer(32)==polygon.strip_edges().sha256_buffer(),"Water source hash "+land)
		var data = JSON.parse_string(polygon)
		for point: Array in data.triangles: vertices.append(Vector2(point[0],point[1]))
	model.uncharted_vertices = vertices
	sheet = Ocean.new()
	world.add_child(sheet)
	sheet.configure(model)
	sheet.set_motion_enabled(false)
	sheet._ocean.set_shader_parameter("preview_clock",101.)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	var surface := ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var backdrop := MeshInstance2D.new()
	backdrop.mesh = surface
	backdrop.modulate = Color("#070a0d")
	world.add_child(backdrop)
	terrain = Island.new()
	world.add_child(terrain)
	var start := Time.get_ticks_usec()
	terrain.configure(model,surface)
	print("Island atlas ",terrain.atlas_bytes," bytes, configure ",(Time.get_ticks_usec()-start)*.001," ms")
	check(terrain.mesh == surface,"Shared mesh")
	check(terrain.atlas_bytes>0 and terrain.atlas_bytes<32*1024*1024,"Sparse terrain")
	streams = Hydro.new()
	world.add_child(streams)
	start = Time.get_ticks_usec()
	streams.configure(model)
	print("Streams configure ",(Time.get_ticks_usec()-start)*.001," ms")
	check(streams.get_child_count()==3,"Bank and water layers")
	if failures>0:
		quit(1)
		return
	await sample("Hawaii",Vector2(12480,3734),1.14)
	await sample("Haleakala",Vector2(12685,3742),8.)
	await sample("Big",Vector2(12797,3893),3.7)
	await sample("Summit",Vector2(12790,3923),21.)
	await sample("Coral",Vector2(12719,3878),7.)
	await sample("Java",Vector2(-2800,7920),1.6)
	await sample("Borneo",Vector2(-2414,6410),.81)
	await sample("Sumatra",Vector2(-5154,6410),1.7)
	await sample("Andaman",Vector2(-5629,4934),.45)
	await sample("Burma",Vector2(-5510,4483),2.)
	await sample("Interior",Vector2(-6900,1980),1.)
	await sample("Australia",Vector2(3950,10820),.4)
	await sample("Torres",Vector2(2280,8376),.5)
	await sample("NewZealand",Vector2(7176,12855),.45)
	await sample("Aleutians",Vector2(10900,-1174),.46)
	await sample("Ross",Vector2(6708,17306),.5)
	await sample("Antarctica",Vector2(3928,16810),.3)
	await sample("Islets",Vector2(12815,3900),12.)
	await sample("Sand",Vector2(12737,3900),17.)
	await sample("Channels",Vector2(-6010,4948),6.)
	await sample("Inlet",Vector2(-6013,4992),24.)
	await sample("Toba",Vector2(-5006,6418),4.3)
	await sample("Taupo",Vector2(7983,12612),5.5)
	await sample("Wakatipu",Vector2(6729,13528),3.6)
	await sample("Overview",Vector2(3200,7220),.027)
	print("Island checks ",checks," failures ",failures)
	quit(0 if failures==0 else 1)
