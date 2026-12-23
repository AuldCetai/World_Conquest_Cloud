extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var failures:=0
var checks:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func _initialize() -> void:run.call_deferred()
func capture(name: String) -> void:
	for i in 5:await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/map_restore_v272/"+name+".png")
func run() -> void:
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED
	root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 30:await process_frame
	check(is_instance_valid(app._title),"Title menu is available")
	if failures:quit(1);return
	var label: Label=app._title.get_node("VersionCounter")
	check(label.text=="v272" and label.visible,"Live menu version comes from project settings")
	for size: Vector2i in [Vector2i(1280,720),Vector2i(1600,900),Vector2i(1920,1080)]:
		root.size=size;root.content_scale_size=size
		for i in 4:await process_frame
		var gap: Vector2=app._title.size-label.position-label.size
		check(absf(gap.x-18.)<=1. and absf(gap.y-12.)<=1.,"Version stays bottom-right at "+str(size)+" gap="+str(gap))
	root.size=Vector2i(1600,900);root.content_scale_size=root.size
	await capture("menu_version")
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"JMNG"),"Restored campaign starts in actual UI")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();app._clear_selection()
	var map=app.world_map
	check(map.data.province_ids.size()==8067 and map.data.errors.is_empty(),"All restored geometry loads without errors")
	var fills=map.political_layer
	map.set_map_mode("Political")
	check(fills._chinese_owner("JMNG") and not fills._chinese_owner("JASH"),"Chinese tint uses owner geography")
	var home: String=app.state.countries.JMNG.capital
	check(is_equal_approx(fills.province_meshes[home].modulate.a,.62),"Stronger Chinese Political opacity")
	var japanese: String=app.state.countries.JASH.capital
	check(is_equal_approx(fills.province_meshes[japanese].modulate.a,.38),"Other national Political opacity retained")
	map.set_weather_enabled(false);map.focus_province(home,1.3)
	# Controlled colour-only comparison on the same restored geometry/camera.
	for id: String in fills.province_meshes:
		if map.data.owner(id)=="JMNG":
			var tint: Color=fills.province_meshes[id].modulate;tint.a=.38
			fills.province_meshes[id].modulate=tint
	await capture("political_before")
	fills.refresh()
	await capture("political_after")
	map.set_map_mode("Provinces")
	check(is_equal_approx(fills.province_meshes[home].modulate.a,.72),"Province mapmode unchanged")
	map.set_map_mode("Political")
	print("Actual restored-map UI counters: draw_calls=",Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)," texture_bytes=",Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED))
	print("v272 live UI: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
