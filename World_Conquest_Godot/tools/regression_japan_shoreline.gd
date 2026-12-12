extends SceneTree
## OpenGL native campaign shore QA; no source or save edits.
## engine/Godot.exe --path . --script res://tools/regression_japan_shoreline.gd -- --smoke
var directory := "user://shoreline_qa"
var prefix := "control"
var paired := true
var app: Control
var checks := 0
var failures: Array[String] = []
func check(value:bool,message:String)->void:
	checks+=1
	if not value:failures.append(message);printerr("FAIL ",message)
func _initialize()->void:
	if DisplayServer.get_name()=="headless" or "--smoke" not in OS.get_cmdline_user_args():
		printerr("Requires OpenGL and --smoke user argument.");quit(2);return
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--directory="):directory=argument.trim_prefix("--directory=")
		if argument.begins_with("--prefix="):prefix=argument.trim_prefix("--prefix=")
		if argument=="--paired":paired=true
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(directory))
	run.call_deferred()
func settle()->void:
	for i in 5:await process_frame
	await RenderingServer.frame_post_draw
func run()->void:
	root.content_scale_size=Vector2i(1280,760);root.size=Vector2i(1280,760)
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i);break
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	app._pause_clock();app._clear_selection();app._choose_map_mode("Political")
	var map:Control=app.world_map
	check(map.atmosphere_layer.has_natural_shoreline(),"precision shore cache is available")
	check(map.atmosphere_layer.get_index()<map.fog_layer.get_index(),"shore is below observer fog")
	app._choose_map_mode("Trade goods");check(not map.atmosphere_layer.visible,"analysis hides natural shore")
	app._choose_map_mode("Political")
	# Presentation-only diagnostic reveal; native campaign/save is untouched.
	var snapshot:Dictionary=app.state.duplicate(true)
	for id:String in map.data.province_ids:snapshot.visibility[id]=2
	map.apply_state(snapshot)
	map.set_display_options({"show_country_names":false,"show_armies":false,"show_locations":false,"show_capitals":false})
	var centers:Dictionary={"sea":Vector2(1168,1668),"lake":Vector2(1253,1586)}
	for kind:String in centers:
		for level:float in [8.0,16.0]:
			map.zoom=level;map.offset=map.size/2-centers[kind]*level;map._apply_camera();await settle()
			if paired:
				for enabled:bool in [false,true]:
					map.atmosphere_layer.set_shoreline_enabled(enabled);map._set_scenery_mode("Political");await settle()
					check(map.atmosphere_layer.has_natural_shoreline()==enabled,"natural shoreline gate follows on/off control")
					root.get_texture().get_image().save_png(directory.path_join(("after" if enabled else "before")+"-"+kind+"-"+str(int(level))+"x.png"))
			root.get_texture().get_image().save_png(directory.path_join(prefix+"-"+kind+"-"+str(int(level))+"x.png"))
	var viewport:=SubViewport.new();viewport.size=Vector2i(320,220);viewport.transparent_bg=true;viewport.render_target_update_mode=SubViewport.UPDATE_ALWAYS;root.add_child(viewport)
	var scene:=Node2D.new();scene.position=Vector2(viewport.size)*.5-Vector2(1168,1668)*16;scene.scale=Vector2.ONE*16;viewport.add_child(scene)
	var shore=load("res://map/japan_shoreline.gd").new();scene.add_child(shore);shore.configure(map.data);shore.set_zoom(16);await settle()
	var a:Image=viewport.get_texture().get_image();await create_timer(.4).timeout;await settle();var b:Image=viewport.get_texture().get_image()
	check(a.get_data()==b.get_data(),"shore and land bank are exactly static across time")
	var visible:=0
	for y in range(0,a.get_height(),3):
		for x in range(0,a.get_width(),3):
			if a.get_pixel(x,y).a>.001:visible+=1
	check(visible>50,"shore proof samples actual visible bank pixels")
	viewport.queue_free()
	var report:Dictionary={"checks":checks,"passed":failures.is_empty(),"failures":failures,"cache":map.atmosphere_layer._natural_shore.get_debug_stats(),"presentation_reveal_only":true,"gameplay_geometry_modified":false,"gpu":RenderingServer.get_video_adapter_name()}
	FileAccess.open(directory.path_join("shoreline-qa.json"),FileAccess.WRITE).store_string(JSON.stringify(report,"\t"))
	print("SHORE_QA ",JSON.stringify(report))
	quit(0 if failures.is_empty() else 1)
