extends SceneTree
## --script res://tools/regression_bluewater_climate.gd -- --smoke
## A small, isolated rendering probe, using the production data and shaders.
const Ocean = preload("res://map/region_landscape.gd")
const SIZE := Vector2i(928,520)
var sheet
var checks := 0
var failures := 0

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args() or DisplayServer.get_name()=="headless":
		printerr("Bluewater shader checks require a rendering device and --smoke.")
		quit(2)
		return
	verify.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		printerr("FAIL ",label)
		failures += 1
	return ok

func sample(at: Vector2, zoom: float, clock: float) -> Image:
	sheet.scale = Vector2.ONE*zoom
	sheet.position = Vector2(SIZE)*.5-at*zoom
	sheet.set_view(zoom,"Political")
	sheet._ocean.set_shader_parameter("preview_clock",clock)
	await process_frame
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()

func compare(at: Vector2, zoom: float, label: String) -> void:
	sheet.set_motion_enabled(false)
	var a := await sample(at,zoom,0.)
	sheet.set_view(zoom*.5,"Markets")
	var b := await sample(at,zoom,14.)
	check(a.get_data() == b.get_data(),label+" motion setting held")
	sheet.set_motion_enabled(true)
	a = await sample(at,zoom,0.)
	b = await sample(at,zoom,14.)
	check(a.get_data() != b.get_data(),label+" waves resumed")
	var start := 0
	var end := 0
	var changed := 0
	for y in range(1,SIZE.y,5):
		for x in range(1,SIZE.x,5):
			var first := a.get_pixel(x,y)
			var last := b.get_pixel(x,y)
			if first.r>.55: start+=1
			if last.r>.55: end+=1
			if absf(first.r-last.r)>.34: changed+=1
	print(label," ice pixels ",start," to ",end,", moving edges ",changed)
	if label=="Ice":
		check(start>2000 and end>2000 and changed>250,"Diverging ice and open leads")
	elif label=="Shelf":
		var pale := 0
		for y in range(1,SIZE.y,5):
			for x in range(1,SIZE.x,5):
				var color := a.get_pixel(x,y)
				if color.g>.38 and color.g-color.r>.18: pale+=1
		check(pale>50,"Reef water follows Hawaii's shelf")
	else:
		check(start<100 and end<100,"No sea ice in temperate regions")

func verify() -> void:
	root.content_scale_size = SIZE
	root.size = SIZE
	var file := FileAccess.open(Ocean.SHELF_PATH,FileAccess.READ)
	if not check(file!=null,"Missing shelf"):
		quit(1)
		return
	file.seek(36)
	for land in ["frontier","bluewater"]:
		var polygon := FileAccess.get_file_as_string("res://data/regions/%s/unknown_lands.json" % land)
		check(file.get_buffer(32)==polygon.strip_edges().sha256_buffer(),"Source hash "+land)
	var model = {"map_size":Vector2(3000,2400),"world_rect":Rect2(-7600,-5580,21600,25600),
		"modules":[{"id":"korea"},{"id":"frontier"},{"id":"bluewater"}],
		"scenario":{"id":"japan_1400"},"background":preload("res://Assets/backgrounds/japan_1400_natural_v230.png")}
	var base = Ocean.new()
	root.add_child(base)
	base.configure(model)
	check(base._ocean.get_shader_parameter("shelf_index")==null,"No shelf texture on legacy charts")
	base.queue_free()
	await process_frame
	model.scenario.ocean_expansion_version=1
	sheet = Ocean.new()
	root.add_child(sheet)
	sheet.configure(model)
	if not check(sheet._ocean.get_shader_parameter("southern_chart")==true,"Loaded shelf"):
		quit(1)
		return
	var starts: int = sheet.tile_count
	await compare(Vector2(4900,16790),4.,"Ice")
	await compare(Vector2(12718,3878),5.,"Shelf")
	await compare(Vector2(2456,13930),5.,"Storm")
	var wide := await sample(Vector2(4424,15430),.53,7.)
	sheet._ocean.set_shader_parameter("southern_chart",false)
	var original := await sample(Vector2(4424,15430),.53,7.)
	check(wide.get_data()!=original.get_data(),"Southern Ocean shading enabled")
	var near := await sample(Vector2(-126,1830),1.1,13.)
	sheet._ocean.set_shader_parameter("southern_chart",true)
	var after := await sample(Vector2(-126,1830),1.1,13.)
	check(near.get_data()==after.get_data(),"Original Japan seam unchanged")
	check(starts==sheet.tile_count,"No scene tiles added by ocean motion")
	print("Bluewater coast and climate ",checks," checks, ",failures," failures")
	quit(1 if failures>0 else 0)

