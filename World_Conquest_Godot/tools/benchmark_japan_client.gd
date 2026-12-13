extends SceneTree
# Deterministic UI, renderer and daily simulation benchmark. Always run in an isolated profile.
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var rows := {}
func _initialize():
	if not "--smoke" in OS.get_cmdline_user_args(): quit(2); return
	run.call_deferred()

func add(key: String,t: int):
	if not rows.has(key): rows[key]=[]
	rows[key].append((Time.get_ticks_usec()-t)*.001)

func flush():
	for key: String in rows:
		var times: Array=rows[key]
		times.sort()
		var total := 0.0
		for v in times: total += v
		print("PERF ",key," n=",times.size()," mean=%.3f median=%.3f p95=%.3f ms" % [total/times.size(),times[times.size()/2],times[floori(.95*(times.size()-1))]])
	rows.clear()

func settle(n:=4):
	for i in n: await process_frame

func drain():
	for i in 30:
		if app.state.events.is_empty(): return
		var next:=Native.invoke("event",{"option":0})
		if not next.get("ok",false): printerr("Event failure ",next.get("message")); quit(1);return
		app._render_state(next)
	printerr("Event limit");quit(1)

func run():
	root.content_scale_size=Vector2i(1400,900)
	root.size=root.content_scale_size
	var started:=Time.get_ticks_usec()
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	if not app.has_method("_show_setup"):quit(1);return
	add("app_init",started)
	Engine.max_fps=0
	if DisplayServer.get_name()!="headless": DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await settle()
	started=Time.get_ticks_usec()
	app._show_setup("japan_1400")
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":
			if app.scenario_menu.selected!=i:
				app.scenario_menu.select(i)
				app._setup_map_selected(i)
			break
	app._choose_setup_tag("JASH")
	add("setup",started)
	started=Time.get_ticks_usec()
	await app._start_from_setup()
	add("start",started)
	drain()
	app._pause_clock()
	await settle()
	flush()
	var cap: String = app.state.countries.JASH.capital
	if DisplayServer.get_name()!="headless":
		if "--performance" in OS.get_cmdline_user_args():
			app.world_map.set_closeup(false)
			app.world_map.set_japan_canopy(false)
		app.world_map.focus_province(cap,12.0 if "--close-zoom" in OS.get_cmdline_user_args() else 4.5)
		await settle(18)
		for i in 110:
			started=Time.get_ticks_usec()
			app.world_map._pan(Vector2(4,1) if i%40<20 else Vector2(-4,-1))
			await process_frame
			if i>=10: add("moving_frame",started)
		flush()
	if "--short-load" in OS.get_cmdline_user_args():
		print("MEM static_peak_mib=", snappedf(OS.get_static_memory_peak_usage()/1048576.0,0.1)," current_mib=", snappedf(OS.get_static_memory_usage()/1048576.0,0.1))
		quit()
		return
	for i in 12:
		for call in [["diplomacy",{"country":"JHOS"}],["actors",{"target":"JHOS"}],["inspect",{"province":cap,"building_previews":true}],["marriage_options",{"country":"JHOS"}]]:
			started=Time.get_ticks_usec()
			Native.invoke(call[0],call[1])
			add("query_"+call[0],started)
	flush()
	for action: String in ["no_panel","details","buildings","army","diplomacy"]:
		match action:
			"no_panel":app._clear_selection()
			"details":app._select_province(cap)
			"buildings":app._show_building_site(cap)
			"army":app._quick_bar._next_army()
			"diplomacy":
				app.world_map.province_selected.emit("JPN-000599")
				app._open_province_diplomacy()
		await settle()
		for i in 18:
			started=Time.get_ticks_usec()
			var snapshot:=Native.invoke("advance",{"days":1,"compact_snapshot":true})
			add("sim_one_day",started)
			started=Time.get_ticks_usec()
			app._render_state(snapshot)
			add(action+"_render",started)
			drain()
			if i%5==0:await process_frame
	flush()
	if is_instance_valid(app._diplomacy_dock):
		var panel = app._diplomacy_dock
		for i in 12:
			started=Time.get_ticks_usec()
			Native.invoke("diplomacy",{"country":"JHOS","province":"JPN-000599","with_actions":true})
			add("query_panel",started)
			started=Time.get_ticks_usec()
			panel.refresh()
			add("repeat_panel",started)
		for i in 20:
			started=Time.get_ticks_usec()
			app.world_map.province_selected.emit("JPN-000519" if i%2==0 else "JPN-000599")
			add("switch_clan",started)
			await process_frame
		app._close_diplomacy_dock()
	app._select_province(cap)
	for i in 14:
		started=Time.get_ticks_usec()
		var d:=Native.invoke("advance",{"days":8,"compact_snapshot":true})
		add("sim_batch_8",started)
		app._render_state(d)
		add("sim_batch_8_with_display",started)
		drain()
	flush()
	print("MEM static_peak_mib=", snappedf(OS.get_static_memory_peak_usage()/1048576.0,0.1)," current_mib=", snappedf(OS.get_static_memory_usage()/1048576.0,0.1))
	print("BENCH END day=",app.state.day," save_sha=",Native.invoke_raw("save").sha256_text())
	quit()
