extends "res://tools/benchmark_bluewater.gd"
## Pan across all decorative island rings and northern survey seam masks.
## At each site verify the streamed layers and 8,833 framebuffer samples.
## Run at 1280x720 with --smoke --qa-output=ABSOLUTE_DIRECTORY and an isolated APPDATA.
func island_path() -> Array:
	var sites := []
	var map = app.world_map
	for id in map.data.uncharted_rings.size():
		var ring: PackedVector2Array = map.data.uncharted_rings[id]
		var lo := ring[0]
		var hi := lo
		var double_area := 0.
		var best := -1.
		var anchor := Vector2.ZERO
		for i in ring.size():
			var a := ring[i-1]
			var b := ring[i]
			lo = lo.min(b)
			hi = hi.max(b)
			double_area += (a-ring[0]).cross(b-ring[0])
			var d := a.distance_squared_to(b)
			if d <= best: continue
			if a.x == b.x and a.x in [-7600.,14000.]: continue
			if a.y == b.y and a.y in [-5580.,20020.]: continue
			best = d
			anchor = (a+b)*.5
		if hi.y < 3020. and hi.x < 6500.: continue
		if absf(double_area) >= 6000000. or best < 0: continue
		sites.append([id,anchor,clampf(460./(hi-lo).length(),5.,map.maximum_zoom)])
	return sites

func run() -> void:
	if out_dir.is_empty() or root.size.x<600 or root.size.y<400: quit(2); return
	root.gui_embed_subwindows = true
	root.set_disable_input(true)
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	root.mode = Window.MODE_WINDOWED
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	Engine.max_fps = 24
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await settle(8)
	app._show_setup("japan_1400")
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	if app.state.is_empty() or app.world_map.data == null:
		printerr("No campaign ",app.notice.text)
		quit(1)
		return
	app._pause_clock()
	app._resume_after_event = false
	for i in 12:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event",{"option":0,"prime_map":true}))
		await settle(2)
	app._clear_selection()
	if not app.state.developer.get("reveal_map",false): app._toggle_fog()
	await settle(16)
	# Check preferences without changing the zoom or panning to force a refresh.
	var map = app.world_map
	map.focus_position(Vector2(12440,3752),12.)
	await settle(4)
	map.set_display_options({"show_locations":false})
	if map._ocean_life.visible or map._ocean_life._on:
		printerr("Motion layer stayed on after disabling locations")
		quit(1)
		return
	map.set_display_options({"show_locations":true})
	if not map._ocean_life._on:
		printerr("Motion layer did not resume")
		quit(1)
		return
	var sites := island_path()
	await sweep(sites)

func sweep(sites: Array) -> void:
	var map = app.world_map
	var file := FileAccess.open(out_dir.path_join("survey.csv"),FileAccess.WRITE)
	file.store_line("id,x,y,zoom,seconds,range,black,white,pink,static_mib,graphics_mib,stands,surf,opened,missing")
	var errors := 0
	var start := Time.get_ticks_msec()
	print("Survey ",sites.size()," sites on ", root.size," at ",Engine.max_fps)
	for j in sites.size():
		var site: Array = sites[j]
		var at: Vector2 = site[1]
		var z: float = site[2]
		for k in 24:
			var u := k/23.-.5
			map.focus_position(at + Vector2(68.*u,18.*sin(u*3.))/z,z)
			await process_frame
		await RenderingServer.frame_post_draw
		var pic := root.get_texture().get_image()
		if pic == null or pic.get_width()<482 or pic.get_height()<290:
			printerr("Invalid viewport")
			quit(2)
			return
		var pink := 0
		var black := 0
		var white := 0
		var low := 1.
		var high := 0.
		var missing := 0
		for layer in 2:
			if not map._shore._layers[layer].visible: continue
			var rect: Rect2i = map._shore._windows[layer]
			for y in range(rect.position.y,rect.end.y):
				for x in range(rect.position.x,rect.end.x):
					var key := Vector2i(x,y)
					if map._shore._tiles[layer].has(key) and not map._shore._resident[layer].has(key): missing += 1
		var center := pic.get_size()/2
		for dy in range(-144,145,4):
			for dx in range(-240,241,4):
				var color := pic.get_pixel(center.x+dx,center.y+dy)
				if color.r>.88 and color.b>.88 and color.g<.10: pink += 1
				var light := color.get_luminance()
				if light<.005: black += 1
				if light>.995: white += 1
				low = minf(light,low)
				high = maxf(light,high)
		var bad := pink>0 or high-low<.035 or missing>0 or white>100
		if bad: errors += 1
		var row := [site[0],at.x,at.y,z,(Time.get_ticks_msec()-start)*.001,high-low,black,white,pink,
			OS.get_static_memory_usage()/1048576.,Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)/1048576.,
			map._shore._resident[0].size(),map._shore._resident[1].size(),map._shore.decoded_pages,missing]
		file.store_csv_line(PackedStringArray(row))
		if j%12 == 0 or bad: file.flush()
		if j%25 == 0 or bad: print(j+1,"/",sites.size()," ",row)
		if j%43 == 0 or (bad and errors<16): pic.save_png(out_dir.path_join("Coast%d.png"%site[0]))
	file.close()
	print("Survey complete. ", sites.size()," shore views, ",errors," alerts.")
	app.queue_free()
	await settle(4)
	quit(0 if errors==0 and sites.size()>0 else 1)
