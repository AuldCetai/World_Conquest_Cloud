extends SceneTree
## Deterministic cache regression. Freeze motion, approach tile borders from
## opposite sides, evict the cache between sweeps and compare rendered pixels.
## Invoke with a graphics driver, --smoke and optionally --full or --quick.
const Shore = preload("res://map/island_shores.gd")
var shore := Shore.new()
var world := Node2D.new()
var failures := 0
var count := 0
var out_dir := ""
var dims := Vector2(768,432)
var full := false

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not "--smoke" in args or DisplayServer.get_name()=="headless":
		quit(2)
		return
	full = "--full" in args
	for arg: String in args:
		if arg.begins_with("--qa-output="): out_dir = arg.trim_prefix("--qa-output=")
	run.call_deferred()

func view(at: Vector2, z: float, mode := "Political") -> void:
	world.position = dims*.5-at*z
	world.scale = Vector2.ONE*z
	shore.set_camera(Rect2(at-dims*(.5/z),dims/z),z,mode,false)

func check(ok: bool, label: String) -> void:
	count += 1
	if not ok:
		failures += 1
		push_error(label)

func rendered() -> Image:
	await process_frame
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()

func run() -> void:
	root.content_scale_size = Vector2i(dims)
	root.size = root.content_scale_size
	var quick := "--quick" in OS.get_cmdline_user_args()
	Engine.max_fps = 30 if full else 90
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	root.add_child(world)
	var veil := Node2D.new()
	world.add_child(veil)
	world.add_child(shore)
	shore.configure(veil)
	if shore._source == null:
		push_error("Missing shore cache")
		quit(1)
		return
	var sites: Array[Vector2] = []
	# Exercise borders on both axes with the actual surf pages. Cropped
	# points at the frame are fine, since these renders isolate the layers.
	for key: Vector2i in shore._tiles[1]:
		for side: Vector2i in [Vector2i.RIGHT,Vector2i.DOWN]:
			if not shore._tiles[1].has(key+side): continue
			sites.append((Vector2(key)+Vector2(.5,.5)+Vector2(side)*.5)*shore._cell)
	sites.sort()
	var rng := RandomNumberGenerator.new()
	rng.seed = 140026
	for k in range(sites.size()-1,0,-1):
		var other := rng.randi_range(0,k)
		var prev := sites[k]
		sites[k] = sites[other]
		sites[other] = prev
	var wanted := mini(sites.size(),12 if quick else (sites.size() if full else 160))
	sites.resize(wanted)
	sites.push_front(Vector2(12671.75,3712.))
	var stamps := PackedStringArray()
	var moved := 0
	var errors := 0
	var elapsed := Time.get_ticks_msec()
	print("Tile order test on ",sites.size()," sites")
	for pass_id in 2:
		var step := 1. if pass_id==0 else -1.
		for j in sites.size():
			var at := sites[j]
			var z: float = [23.,6.5,4.1,10.7][j%4]
			view(at+Vector2(1.,.98)*step*(65.+dims.x/z),z)
			await process_frame
			view(at,z)
			var image := await rendered()
			var hash_state := HashingContext.new()
			hash_state.start(HashingContext.HASH_SHA256)
			hash_state.update(image.get_data())
			var stamp := hash_state.finish().hex_encode()
			if pass_id == 0:
				stamps.append(stamp)
				if stamp != stamps[0]: moved += 1
			elif stamp != stamps[j]:
				errors += 1
				if errors<=3:
					print("Unstable tile at ",at," zoom ",z)
					if not out_dir.is_empty(): image.save_png(out_dir.path_join("unstable%d.png"%j))
			if j%128==0:
				print("Pass ",pass_id+1," site ",j+1,"/",sites.size()," mismatches ",errors)
			for i in 2:
				var previous := -2147483648
				var layer := shore._layers[i]
				var sorted := true
				for node in layer.get_children():
					var order := int(node.get_meta(&"tile_order"))
					sorted = sorted and order > previous
					previous = order
				check(sorted,"Out-of-order pages")
				check(shore._resident[i].size()<=shore.CAPS[i],"Too many resident pages")
		view(sites[0],14.,"Population")
		check(not shore._layers[0].visible and not shore._layers[1].visible,"Hidden in economic views")
		await process_frame
	view(sites[0],14.)
	var opened := shore.decoded_pages
	for k in 120: view(sites[0],14.)
	check(opened==shore.decoded_pages,"Repeated tile decode on idle camera")
	check(errors==0,"Different pixels after a page reload")
	check(moved>sites.size()*.35,"Unexpectedly empty viewport")
	var surf := shore._layers[1]
	world.remove_child(shore)
	shore.queue_free()
	await process_frame
	await process_frame
	check(not is_instance_valid(surf),"Orphan surf after map teardown")
	print("Camera test ",count," checks ",failures," failures. ",sites.size()," comparisons, ",opened,
		" pages decoded in ",(Time.get_ticks_msec()-elapsed)*.001," s")
	quit(0 if failures==0 else 1)
