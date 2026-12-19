extends SceneTree
## --script res://tools/regression_ming.gd -- --smoke [--qa-output=ABSOLUTE_DIRECTORY]
## Uses a paused, disposable Japan campaign. No saves or preferences are written.
const SIZE := Vector2i(1600, 900)
var output := ""
var checks := 0
var failures := 0
var map


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if "--smoke" not in args:
		printerr("Run with -- --smoke")
		quit(2)
		return
	for arg in args:
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if not output.is_empty() and (not output.is_absolute_path() or DirAccess.make_dir_recursive_absolute(output) != OK):
		printerr("Cannot open screenshot directory ", output)
		quit(2)
		return
	create_timer(150).timeout.connect(func(): printerr("Ming timeout"); quit(1))
	run.call_deferred()


func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok


func settle() -> void:
	for i in 8: await process_frame


func capture(label: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	var path := output.path_join(label + ".png")
	check(image != null and image.get_size() == SIZE and image.save_png(path) == OK, "Save " + path)


func run() -> void:
	root.gui_embed_subwindows = true
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en", "dark_theme":true, "muted":true}, false)
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = SIZE
	root.size = SIZE
	await settle()
	var entry: Dictionary = {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	app._show_setup(entry.map)
	await settle()
	check(app.scenario_menu.get_item_metadata(app.scenario_menu.selected).id=="japan_1400","correct campaign")
	check(is_instance_valid(app.recommended_flags.get_node_or_null("Recommended_JMNG")),"Ming quick start")
	app._choose_setup_tag("JMNG")
	await capture("select")
	app._open_nation_picker()
	await settle()
	var picker = app._nation_picker_dialog.find_child("NationSelectionMap",true,false).get_parent()
	check(not picker.preview.is_empty() and picker.picks!=null,"selector assets")
	for i in 17:
		var pid := "JPN-%06d" % (992+i)
		var province: Dictionary = picker.catalog.provinces[pid]
		var uv: Vector2 = picker._province_uv(province)
		check(picker._province_at(uv*picker.map.size,Rect2(Vector2.ZERO,picker.map.size)).get("province","")==pid,"pick "+pid)
	picker.find_child("Focus_ming",true,false).pressed.emit()
	await capture("choose")
	picker.find_child("Focus_japan",true,false).pressed.emit()
	await capture("choose-japan")
	app._close_nation_picker()
	await settle()
	var begin := Time.get_ticks_msec()
	if not check(not entry.is_empty() and app.start_campaign(entry, "JMNG"),"Ming start"):
		quit(1)
		return
	print("Ming synchronous start ms ",Time.get_ticks_msec()-begin)
	app._pause_clock()
	app._clear_selection()
	await settle()
	map = app.world_map
	print("Loaded ",map.data.province_ids.size()," ",app.state.get("mandate",{}))
	check(map.data.province_ids.size()==entry.locations,"Complete chart")
	check(app.state.get("mandate",{}).get("vassals",[]).size()==16,"16 vassals")
	check(app._imperial_button.text=="Mandate","Imperial UI active")
	check(map.data.modules.size()==(4 if entry.has("ming_map") else 3),"all packs")
	check(map._ming_water.river_count>=54,"water loaded")
	check(map._ming_towns!=null,"town layer")
	check(map._ming_relief!=null,"relief layer")
	check(map._ming_heritage.gates.size()==14,"14 frontier gates")
	check(map._ming_heritage.monuments.size()==33,"33 landmarks")
	var engineering = map._ming_heritage.engineering
	if not check(engineering!=null,"Engineering layer initialized"):
		quit(1)
		return
	check(engineering.sites.size()==8 and not engineering.locks_open,"Eight imperial works, before the 1415 opening")
	for s: Dictionary in engineering.sites.values():
		check(map.data.pick(Vector2(s.at[0],s.at[1]))==s.province,"Imperial site "+s.title)
	print("Labels enabled ",map.show_country_names," records ",map.overlay_layer.country_centers.get("JMNG",[]).size()," cost ",map.overlay_layer.country_label_layout_us)
	var hits := 0
	for i in 5071:
		var id := "JPN-%06d" % (992+i)
		if map.data.pick(map.data.centers[id])==id: hits+=1
	check(hits==5071,"Every district center picks its own polygon")
	print("Pickable seats ",hits)
	map.fit_map()
	await capture("00-overview")
	app._open_imperial_court()
	await capture("01-court")
	var menu = app.get_node("MingCourt").find_child("GreatWall",true,false).get_popup()
	check(menu.item_count==14,"frontier list")
	menu.index_pressed.emit(0)
	await settle()
	check(map.zoom>=13.9,"focus gate")
	app._open_imperial_court()
	await settle()
	var second = app.get_node("MingCourt").find_child("Landmarks",true,false).get_popup()
	check(second.item_count>=30,"monument list")
	second.index_pressed.emit(0)
	await settle()
	map.focus_province("JPN-000992",.49)
	await capture("02-east")
	app._toggle_borders_only()
	if map.weather_enabled:app._toggle_weather()
	for s: Dictionary in engineering.sites.values():
		app._open_imperial_court()
		await settle()
		var court := app.get_node("MingCourt") as AcceptDialog
		var switch := court.find_child("ImperialWorks",true,false) as Button
		switch.button_pressed = true
		await settle()
		var visit := court.find_child("Visit_"+s.kind,true,false) as Button
		if not check(visit!=null and visit.is_visible_in_tree(),"Visible "+s.title):
			quit(1)
			return
		if s.kind=="yard":
			await capture("Imperial Works")
			switch.button_pressed = false
			check(not visit.is_visible_in_tree(),"Return to vassal list")
			switch.button_pressed = true
		visit.pressed.emit()
		await settle()
		var point := Vector2(s.at[0],s.at[1])
		check(map.zoom>=23.9 and map.world_to_screen(point).distance_to(map.visible_map_rect().get_center())<1.,"Focus "+s.title)
		check(engineering.local_sites.has(s),"Render "+s.title)
		await capture("works-"+s.kind)
		if s.kind=="grain":
			# Exercise the renderer alone, leaving the actual campaign date alone.
			var later: Dictionary = app.state.duplicate()
			later.date = {"year":1415}
			map._apply_scenery(later,false,false,false)
			check(engineering.locks_open and engineering.description(s).contains("Twin locks"),"Qingjiangpu locks")
			await capture("works-1415")
			map._apply_scenery(app.state,false,false,false)
			check(not engineering.locks_open,"Clear later structures on return to 1400")
	map.focus_province("JPN-000992",.33)
	await capture("03-coast")
	map.focus_province("JPN-001000",.245)
	await capture("04-ming")
	for group in [map._ming_heritage.gates,map._ming_heritage.monuments]:
		for title: String in group:
			if title not in ["Jiayu Pass","Juyong Pass","Yanmen Pass","Ming Imperial Palace","Three Pagodas of Chongsheng"]: continue
			var at: Array = group[title].at
			var spot := Vector2(at[0],at[1])
			map.focus_position(spot,18.)
			for j in 35: await process_frame
			await capture(title)
			if title=="Juyong Pass":
				await capture("Juyong B")
			print(title, " - ",spot," district ",map.data.pick(spot))
	for target in [["Bamboo",117.88,27.56,20.0],["Dunes",100.45,38.93,16.0],["Canopy",110.0,19.0,15.0],["West",103.,32.,6.0]]:
		map.focus_position(Vector2((target[1]-128.5)*3000./17.8,(45.8-target[2])*2400./16.1),target[3])
		for j in 35: await process_frame
		await capture(target[0])
	for s in [["05-nanjing",992,10],["06-hexi",997,2.7],["07-shu",1001,4.7],["08-yalu",1099,4.7],["09-hainan",1047,3.8],["10-hangzhou",1008,8.5]]:
		map.focus_province("JPN-%06d" % s[1],s[2])
		for j in 35: await process_frame
		await capture(s[0])
	app._toggle_borders_only()
	map.focus_province("JPN-000992",9.5)
	await capture("11-imperial")
	app._select_province("JPN-000992")
	await capture("12-inspect")
	app._clear_selection()
	var at: Array = map._ming_heritage.gates["Juyong Pass"].at
	var spot := Vector2(at[0],at[1])
	map.focus_position(spot,13.)
	await settle()
	map._preview.show_at(map.data.pick(spot),map.world_to_screen(spot))
	await capture("13-guard")
	check(map._preview._works.visible and map._preview._works.text.contains("Juyong"),"Wall inspector")
	map._preview.cancel()
	for i in 12:
		if app.state.get("events",[]).is_empty(): break
		app._show_next_event()
		await settle()
		if not check(is_instance_valid(app.event_dialog),"Open notice"):break
		app._event_answer(0)
		await settle()
	var day := int(app.state.day)
	await app.advance(1)
	await settle()
	check(int(app.state.day)==day+1,"Advance day from actual interface")
	check(app.state.get("mandate",{}).get("vassals",[]).size()==16,"vassals retained after advance")
	print("Advanced day ",day," to ",app.state.day)
	map.focus_province("JPN-000992",10.)
	await settle()
	var path_rows: Dictionary = map.data.modules[-1].march_routes
	var picked := ""
	var spot_click := Vector2.ZERO
	for key: String in path_rows:
		if not key.begins_with("JPN-000992|"): continue
		var path: Array = path_rows[key]
		var a := Vector2(path[0][0],path[0][1])
		var b := Vector2(path[1][0],path[1][1])
		for step in range(10,21):
			spot_click=a.lerp(b,step*.05)
			picked=map.road_layer.road_at(spot_click,.55)
			if picked=="JPN-000992":break
		if picked=="JPN-000992":break
	check(picked=="JPN-000992","Precise road hit on a streamed Ming road")
	if picked=="JPN-000992":
		app._map_context(picked,false,picked)
		await settle()
		if check(is_instance_valid(app._road_menu) and app._road_menu.dialog.visible,"Open a Ming road offer"):
			var offer: Dictionary = app._road_menu._offer
			print("Nanjing road ",offer.get("level")," can upgrade ",offer.get("can_upgrade")," reason ",offer.get("reason"))
			await capture("14-roads")
			if check(offer.get("can_upgrade",false),"Purchase is available in Nanjing"):
				app._road_menu._purchase()
				await settle()
				check(map.road_layer.upgrade_level(picked)==int(offer.next_level),"Ming road upgrade reflected")
				await capture("15-upgraded")
	print("Memory allocated ",OS.get_static_memory_usage()," Video ",Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED))
	app.queue_free()
	await settle()
	print("Ming ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
