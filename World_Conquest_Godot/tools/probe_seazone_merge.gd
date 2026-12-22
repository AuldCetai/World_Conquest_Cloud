extends SceneTree
## Actual paused UI evidence for a data-only sea consolidation.
const Native=preload("res://ui/native_campaign.gd")
var output:=""
var phase:="before"
var failures:=0
var checks:=0
func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--output="):output=arg.trim_prefix("--output=")
		if arg.begins_with("--phase="):phase=arg.trim_prefix("--phase=")
	if not output.is_absolute_path() or DisplayServer.get_name()=="headless":quit(2);return
	run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func run() -> void:
	DirAccess.make_dir_recursive_absolute(output)
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED
	root.size=Vector2i(1600,900);root.content_scale_size=root.size
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED);Engine.max_fps=0
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 12:await process_frame
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JASH"),"Current map starts through actual UI")
	if failures:printerr(app.notice.text);quit(1);return
	app._pause_clock()
	for window: Window in app.get_viewport().get_embedded_subwindows():window.hide()
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	# Close opening notices through the normal event path, not by hiding only
	# native windows (the current event panel can be embedded in the main UI).
	app._resume_after_event=false
	for i in 20:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();app._clear_selection()
	var map=app.world_map
	map.set_weather_enabled(false);app._sync_weather_button()
	map.focus_province(map.data.countries.JASH.capital,1.25)
	for i in 60:await process_frame
	var intervals:=[]
	var prior:=Time.get_ticks_usec()
	for i in 300:
		await RenderingServer.frame_post_draw
		var now:=Time.get_ticks_usec();intervals.append((now-prior)*.001);prior=now
	intervals.sort()
	root.get_texture().get_image().save_png(output.path_join(phase+"_japan.png"))
	var sea_count:=0
	var picked:=0
	for id: String in map.data.province_ids:
		if not map.data.is_water(id):continue
		sea_count+=1
		if picked<12 and map.data.pick(map.data.centers[id])==id:picked+=1
	check(picked>=12,"Water locations can be selected")
	check(map._merchant_seas!=null and map._merchant_seas.routes.size()==75,"All 75 shipping routes remain available")
	var metrics={"scope":"Actual paused 1600x900 UI, same Kyoto camera at 1.25x, revealed Political map, weather off; 60 warmup + 300 presented intervals, vsync off. Not pan/turn or GT510 acceptance.","locations":map.data.province_ids.size(),"water":sea_count,"draw_calls":Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),"texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),"median_ms":(intervals[149]+intervals[150])*.5,"p95_ms":intervals[284]}
	var file:=FileAccess.open(output.path_join(phase+"_metrics.json"),FileAccess.WRITE);file.store_string(JSON.stringify(metrics,"  "))
	print("PASS " if failures==0 else "FAIL ",checks," sea merge UI checks; ",failures," failures")
	quit(0 if failures==0 else 1)
