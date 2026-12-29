extends SceneTree
## Rendering probe. Use --script res://tools/regression_ocean_life.gd -- --smoke
const Ocean = preload("res://map/region_landscape.gd")
const Life = preload("res://map/ocean_life.gd")
const SIZE := Vector2i(992,570)
var checks := 0
var failures := 0
var output := ""
var world: Node2D
var sheet
var life

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args() or DisplayServer.get_name() == "headless":
		quit(2)
		return
	for p in OS.get_cmdline_user_args():
		if p.begins_with("--qa-output="): output = p.trim_prefix("--qa-output=")
	verify.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ",label)
		failures += 1

func snap(mark: Vector2, zoom: float, t: float, label: String = "") -> Image:
	world.scale = Vector2.ONE*zoom
	world.position = Vector2(SIZE)*.5-mark*zoom
	sheet.set_view(zoom,"Political")
	sheet._ocean.set_shader_parameter("preview_clock",1.)
	life.update_camera(Rect2(-world.position/zoom,Vector2(SIZE)/zoom),zoom)
	for b: MultiMeshInstance2D in life._batches.values():
		b.material.set_shader_parameter("preview_clock",t)
	await process_frame
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	if not output.is_empty() and not label.is_empty():
		check(im.save_png(output.path_join(label+".png")) == OK,label+" save")
	return im

func compare(label: String, mark: Vector2, zoom: float, t: float) -> void:
	life.set_motion_enabled(false)
	var off := await snap(mark,zoom,t)
	check(not life.visible,label+" disabled")
	life.set_motion_enabled(true)
	var a := await snap(mark,zoom,t,label)
	var before: int = life.rebuilds
	var b := await snap(mark,zoom,t+.72)
	check(life.visible and off.get_data() != a.get_data(),label+" visible")
	check(a.get_data() != b.get_data(),label+" motion")
	check(life.rebuilds == before,label+" reused stationary camera")
	# Cross several page boundaries and both detail thresholds. The same
	# frozen time and camera must restore the exact pose, even for a calf.
	await snap(mark+Vector2(-850,640),.47,t)
	await snap(mark+Vector2(420,-380),6.2,t)
	var restored := await snap(mark,zoom,t)
	check(restored.get_data() == a.get_data(),label+" survives camera return")
	print(label," ",life._used)

# Virtual client windows exercise batching on 1080p and 4K without
# allocating a second framebuffer. Counts include the padded offscreen rim.
func check_survey_window(span: Vector2, at: Vector2, zoom: float) -> void:
	var dimensions := span/zoom
	var frame := Rect2(at-.5*dimensions,dimensions)
	life.update_camera(frame,zoom)
	var expected := 0
	var schools := 0
	for tier in life._windows.size():
		var series: PackedByteArray = life._rows[tier]
		var window: Rect2i = life._windows[tier]
		var cols := ceili(Life.SPAN.x / Life.SIZES[tier])
		for y in range(window.position.y,window.end.y):
			for x in range(window.position.x,window.end.x):
				var i := 4*(x+y*cols)
				if series[i+2] == 4:
					expected += 6+series[i+3]%5
					schools += 1
	var school: MultiMesh = life._batches[2].multimesh
	var presented := 0
	for i in school.visible_instance_count:
		presented += roundi(10.*school.get_instance_custom_data(i).g)
	check(expected > 384 and presented == expected,"Full shoals at "+str(span))
	check(school.visible_instance_count == schools,"One instance per shoal")
	print("Shoal survey ",span," count ",presented," expected ",expected," in ",schools," groups")
	var capacity := school.instance_count
	life.update_camera(Rect2(frame.position+Vector2(-320,85),dimensions),zoom)
	life.update_camera(frame,zoom)
	check(school.visible_instance_count == schools and school.instance_count >= capacity,"Return to same survey")
	var rendered := 0
	for batch: MultiMeshInstance2D in life._batches.values():
		if batch.visible:
			rendered += 1
			check(batch.name == "FlyingFish" or batch.texture != null,"Painted species has artwork")
	check(rendered > 0 and rendered <= 4,"Bounded life draws")

func check_wrap(label: String, at: Vector2, zoom: float) -> void:
	var zero := await snap(at,zoom,0.)
	var hour := await snap(at,zoom,3600.)
	check(zero.get_data() == hour.get_data(),label+" continuous clock wrap")
	var later := await snap(at,zoom,.5)
	check(zero.get_data() != later.get_data(),label+" advances past wrap")

func verify() -> void:
	root.content_scale_size = SIZE
	root.size = SIZE
	world = Node2D.new()
	root.add_child(world)
	var model = {"map_size":Vector2(3000,2400),"world_rect":Rect2(-7600,-5580,21600,25600),
		"modules":[{"id":"korea"},{"id":"frontier"},{"id":"bluewater"}],
		"scenario":{"id":"japan_1400","ocean_expansion_version":1},"background":preload("res://Assets/backgrounds/japan_1400_natural_v230.png")}
	sheet = Ocean.new()
	world.add_child(sheet)
	sheet.configure(model)
	life = Life.new()
	world.add_child(life)
	var old: Dictionary = model.duplicate(true)
	old.scenario.erase("ocean_expansion_version")
	life.configure(old)
	check(not life._ready_chart,"No overlays on older regional surveys")
	life.configure(model)
	check(life._ready_chart,"Survey loaded")
	await snap(Vector2(1343,1500),12.,3.)
	check(not life.visible and life.get_child_count()==0,"No added animals in Japan")
	await snap(Vector2(12420,3753),.12,1.)
	check(not life.visible and life.get_child_count()==0,"No batch for atlas")
	await compare("Calf", Vector2(12454,3762),22.,4.68)
	await compare("Orca", Vector2(13069,369),23.,16.)
	await compare("Shoal", Vector2(12380,3769),24.,1.64)
	await compare("Flock", Vector2(12524,3730),20.,4.75)
	await compare("Petrels", Vector2(6716,17286),19.,2.)
	await compare("Watch",Vector2(12441,3753),.8,2.)
	await compare("Open",Vector2(-5629,4934),.37,2.)
	check_survey_window(Vector2(1920,1080),Vector2(12313,7331),.89)
	check_survey_window(Vector2(3840,2160),Vector2(10654,6903),.91)
	life.set_motion_enabled(false)
	await snap(Vector2(1343,1500),12.,3.)
	life.set_motion_enabled(true)
	check(not life.visible,"No stale batch on re-enabling away from the water")
	life.update_camera(Rect2(-4568,15090,48,36),24.)
	check(life._used[0]+life._used[1] == 0 and life._used[3] > 0,"No swimmers on leading Antarctic floes")
	await check_wrap("Humpbacks",Vector2(12450,3760),17.)
	await check_wrap("Flying fish",Vector2(12380,3769),20.)
	await check_wrap("Seabirds",Vector2(12543,3760),7.)
	var detail := preload("res://map/japan_closeup.gd")
	detail.enabled = false
	await snap(Vector2(12441,3753),16.,.91)
	check(not life.visible,"Close-up disabled")
	detail.enabled = true
	life.configure(null)
	await snap(Vector2(12441,3753),16.,.91)
	check(not life.visible,"Reset disables life")
	print("Ocean life ",checks," checks, ",failures," failures")
	quit(1 if failures>0 else 0)
