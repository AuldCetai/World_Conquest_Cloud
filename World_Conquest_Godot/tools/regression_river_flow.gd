extends SceneTree
## Measures downstream motion, bank blending and screen-space confinement in the real water shader.
const MapData = preload("res://map/map_data.gd")
const Landscape = preload("res://map/landscape_layer.gd")
var failures: Array[String] = []

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		failures.append(message)
		printerr("FAIL ",message)

func frame(view: SubViewport) -> Image:
	await process_frame
	await RenderingServer.frame_post_draw
	return view.get_texture().get_image()

func matching_error(a: Image,b: Image,dx: int) -> float:
	var squared := 0.0
	for y in range(90,99):
		for x in range(32,378):
			squared += pow(a.get_pixel(x,y).g-b.get_pixel(x+dx,y).g,2)
	return squared

func run() -> void:
	if DisplayServer.get_name() == "headless":
		quit(2)
		return
	var view := SubViewport.new()
	view.size = Vector2i(424,190)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var backdrop := ColorRect.new()
	backdrop.color = Color("#99a379")
	backdrop.size = Vector2(view.size)
	view.add_child(backdrop)
	var layer := Landscape.new()
	view.add_child(layer)
	layer.data = MapData.new()
	layer._configure_rivers({"schema":1,"rivers":[{"id":"test","parent_id":"",
			"width_map_units":1.6,"points":[[12.,18.],[75.,18.]]}]})
	layer.scale = Vector2.ONE*16.
	layer.position = Vector2(-380.,95.-18.*16.)
	var a := await frame(view)
	await create_timer(1.15).timeout
	var b := await frame(view)
	var error_backwards := INF
	var error_forward := INF
	var best_step := 0
	for step in range(2,18):
		error_backwards = minf(error_backwards,matching_error(a,b,-step))
		var e := matching_error(a,b,step)
		if e < error_forward:
			error_forward=e
			best_step=step
	check(error_forward < .8*error_backwards and error_forward < matching_error(a,b,0),
			"brightness pattern travels downstream")
	var changed := 0
	var moving_earth := 0
	var margin := 0
	var dry := a.get_pixel(200,40)
	for x in range(32,378):
		if a.get_pixel(x,95) != b.get_pixel(x,95): changed += 1
		for y in [81,109,115,74]:
			if a.get_pixel(x,y) != b.get_pixel(x,y): moving_earth += 1
		if a.get_pixel(x,81) != dry and a.get_pixel(x,75) == dry: margin += 1
	check(changed>40, "water animates visibly")
	check(moving_earth==0 and margin>20, "damp margin fades to dry land and stays stationary")
	check(layer.river_mesh_builds==1 and layer.get_child_count()==2, "animation uses two retained river batches")
	print("Current displacement ",best_step," px downstream; error forward/backward ",[error_forward,error_backwards],
			"; changed water pixels ",changed,"; wet bank samples ",margin,"; animated ground pixels ",moving_earth)
	print("PASS river flow and bank blend" if failures.is_empty() else str(failures))
	quit(0 if failures.is_empty() else 1)
