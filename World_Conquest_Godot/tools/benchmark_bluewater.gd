extends SceneTree
## Live, uncapped rendering benchmark. Run with an isolated APPDATA directory.
## --script res://tools/benchmark_bluewater.gd -- --smoke --qa-output=ABSOLUTE_DIRECTORY
const Native = preload("res://ui/native_campaign.gd")
const SITES := [
	["Kyoto",0,0,9.0], ["Hawaii",12480,3734,1.14], ["Kona",12753,3900,12.],
	["Andaman",-6007,4958,6.], ["Pacific",9300,6920,5.],
	["Ice",6620,16790,3.8], ["Table",0,0,0.],
	["Java",-3110,7922,2.1], ["Burma",-5490,4710,.54],
	["Fiji",8344,9474,9.], ["Tasman",7038,13320,1.5], ["Shore",12751,3885,28.]
]
var app
var out_dir := ""
var stats := {}
var frames := 240

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not "--smoke" in args or DisplayServer.get_name() == "headless":
		quit(2)
		return
	for arg: String in args:
		if arg.begins_with("--qa-output="): out_dir = arg.trim_prefix("--qa-output=")
	if "--photos" in args: frames = 0
	run.call_deferred()

func settle(n: int) -> void:
	for i in n: await process_frame

func capture(label: String) -> void:
	if out_dir.is_empty(): return
	await RenderingServer.frame_post_draw
	var pic := root.get_texture().get_image()
	if pic == null or pic.save_png(out_dir.path_join(label+".png")) != OK:
		push_error("Missing image " + label)
		quit(1)

func measure(label: String, moving: bool) -> void:
	var times := PackedFloat64Array()
	var draw_calls := 0.0
	var total := 0.0
	var start := Time.get_ticks_usec()
	var prev := start
	var late := 0
	for i in frames:
		if moving: app.world_map._pan(Vector2(4,1) if i%60<30 else Vector2(-4,-1))
		await process_frame
		var now := Time.get_ticks_usec()
		var dt := (now-prev)*.001
		prev = now
		times.append(dt)
		total += dt
		if dt > 16.67: late += 1
		draw_calls += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
	times.sort()
	stats[label] = {"samples":frames,"fps":1000.*frames/total,"average_ms":total/frames,
		"p95_ms":times[ceili(.95*frames)-1],"p99_ms":times[ceili(.99*frames)-1],"max_ms":times[-1],
		"late":late,"draws":draw_calls/frames}
	print(label, " ", JSON.stringify(stats[label]))

func live() -> void:
	var map = app.world_map
	map.focus_position(Vector2(12749.,3896.),12.)
	await settle(35)
	var frames_ms := PackedFloat64Array()
	var before := int(app.state.day)
	app._set_clock_level(5)
	var started := Time.get_ticks_usec()
	var prev := started
	var late := 0
	var over := 0
	app._run_clock()
	while Time.get_ticks_usec()-started<18000000:
		var offset : float = (Time.get_ticks_usec()-started)*.000001
		map.focus_position(Vector2(12749.+sin(offset)*22.,3896.+cos(offset*.61)*18.),12.)
		await process_frame
		var now := Time.get_ticks_usec()
		var dt := (now-prev)*.001
		frames_ms.append(dt)
		prev = now
		if dt>16.67: late += 1
		if dt>50.: over += 1
		if not app.state.events.is_empty(): break
	app._pause_clock()
	var diff := int(app.state.day)-before
	var elapsed := (prev-started)*.000001
	frames_ms.sort()
	var count := frames_ms.size()
	stats["live"] = {"samples":count,"fps":count/elapsed,"seconds":elapsed,"days":diff,
		"days_per_s":diff/elapsed,"late":late,"over50":over,"p95_ms":frames_ms[ceili(.95*count)-1],
		"p99_ms":frames_ms[ceili(.99*count)-1],"max_ms":frames_ms[-1]}
	while app._advancing: await process_frame
	print("LIVE ",JSON.stringify(stats.live))

func inspect_chart() -> bool:
	var map = app.world_map
	var health: bool = map.data.island_batches.size()>0 and map._islands.atlas_bytes > 0
	health = health and map._shore.decoded_pages>0 and map._island_hydro.get_child_count()==3
	health = health and map.data.is_uncharted(Vector2(12805,3905)) and not map.data.is_uncharted(Vector2(9300,6920))
	var opened: int = map._shore.decoded_pages
	for i in 12: map._apply_camera()
	health = health and opened == map._shore.decoded_pages
	map.set_visual_effects_enabled(false)
	health = health and not map._ocean_life.visible and not map._shore._moving
	map.set_visual_effects_enabled(true)
	print("ISLANDS ",map.data.island_batches.size()," land batches, ",opened," decoded scenery pages. OK ",health)
	return health

func run() -> void:
	root.gui_embed_subwindows = true
	root.set_disable_input(true)
	var start := Time.get_ticks_usec()
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = Vector2i(1600,900)
	root.size = root.content_scale_size
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await settle(8)
	stats["init_ms"] = (Time.get_ticks_usec()-start)*.001
	start = Time.get_ticks_usec()
	app._show_setup("japan_1400")
	app._choose_setup_tag("JASH")
	stats["setup_ms"] = (Time.get_ticks_usec()-start)*.001
	start = Time.get_ticks_usec()
	await app._start_from_setup()
	await RenderingServer.frame_post_draw
	stats["loaded_ms"] = (Time.get_ticks_usec()-start)*.001
	if app.state.is_empty() or app.world_map.data == null:
		printerr("No campaign ",app.notice.text)
		quit(1)
		return
	print("LOAD ", JSON.stringify(stats))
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
	var map = app.world_map
	print("Rendering ",root.size," max fps ", Engine.max_fps, " vsync ", DisplayServer.window_get_vsync_mode(), " zoom cap ",map.maximum_zoom)
	for site in SITES:
		if site[0] == "Table": map.fit_map()
		elif site[0] == "Kyoto": map.focus_province(app.state.countries.JASH.capital,site[3])
		else: map.focus_position(Vector2(site[1],site[2]),site[3])
		await settle(24)
		await capture(site[0])
		if frames == 0: continue
		await settle(10)
		await measure(site[0],site[0]!="Table")
	if map.get("_islands") != null and not inspect_chart():
		printerr("Island integration failure")
		quit(1)
		return
	if "--live" in OS.get_cmdline_user_args(): await live()
	stats["static_mib"] = OS.get_static_memory_usage()/1048576.
	stats["graphics_mib"] = Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)/1048576.
	stats["size"] = str(root.size)
	if not out_dir.is_empty():
		var file := FileAccess.open(out_dir.path_join("results.json"),FileAccess.WRITE)
		file.store_string(JSON.stringify(stats,"\t"))
		file.close()
	print("DONE ",stats.static_mib," MiB static, ",stats.graphics_mib," MiB rendering")
	app.queue_free()
	await settle(4)
	quit(0)
