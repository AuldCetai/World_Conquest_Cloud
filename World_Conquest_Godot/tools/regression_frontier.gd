extends SceneTree
## --script res://tools/regression_frontier.gd -- --smoke [--qa-output=ABSOLUTE_DIRECTORY]
## Uses a paused, disposable East Asia campaign. No saves or preferences are written.
const SIZE := Vector2i(1600, 900)
const Native := preload("res://ui/native_campaign.gd")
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
	create_timer(150).timeout.connect(func(): printerr("Frontier timeout"); quit(1))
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
	root.set_disable_input(true)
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
	picker.find_child("Focus_philippines",true,false).pressed.emit()
	await capture("choose-islands")
	picker.find_child("Focus_taiwan",true,false).pressed.emit()
	await capture("choose-taiwan")
	picker.find_child("Focus_vietnam",true,false).pressed.emit()
	await capture("choose-vietnam")
	picker.find_child("Focus_north",true,false).pressed.emit()
	await capture("choose-north")
	var tag := "PTON"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--country="): tag=arg.trim_prefix("--country=")
	picker._filter_countries("Dai Viet")
	check(picker.country_list.item_count==1 and picker.country_list.get_item_metadata(0)=="VDAI","Unaccented search")
	picker._filter_countries("")
	var picked := 0
	for key: String in picker.catalog.countries:
		var country: Dictionary = picker.catalog.countries[key]
		if country.get("region_pack","")!="frontier": continue
		var province: Dictionary = picker.catalog.provinces[country.capital]
		var uv: Vector2 = picker._province_uv(province)
		if picker._province_at(uv*picker.map.size,Rect2(Vector2.ZERO,picker.map.size)).get("province","")==country.capital:
			picked+=1
		else: printerr("Imprecise picker ",key)
	check(picked==44,"44 capital picks")
	app._close_nation_picker()
	await settle()
	var begin := Time.get_ticks_msec()
	if not check(app.start_campaign(entry, tag),"New start "+tag):
		print("START FAILED ",app.state.keys())
		quit(1)
		return
	print("Start ms ",Time.get_ticks_msec()-begin)
	app._pause_clock()
	app._clear_selection()
	await settle()
	map = app.world_map
	check(map.data.province_ids.size()==8067,"8,067 locations")
	check(map.data.modules.size()==4,"all packs")
	check(not app._imperial_button.visible,"No Japanese court")
	check(map._frontier_relief!=null and map._frontier_relief.sheets==4,"regional landscape")
	check(map._frontier_towns!=null,"hamlet layer")
	check(map._merchant_seas.routes.size()==75 and map._merchant_seas.open_routes>=30,"Shipping network")
	check(map._frontier_life!=null,"Local activities")
	check(map.data.modules[-1].bridges.size()==429,"River crossings")
	check(app.agent_buttons.adventurer.text.begins_with("Scout"),"Local agent labels")
	var hits:=0
	var dark:=0
	for i in range(6063,8068):
		var id := "JPN-%06d" % i
		var point: Vector2=map.data.centers[id]
		if map.data.pick(point)==id:hits+=1
		if map.data.is_uncharted(point):dark+=1
	print("Centers ",hits," uncharted overlaps ",dark)
	check(hits==2005 and dark==0,"every new district available")
	var capital: String = map.data.countries[tag].capital
	map.focus_province(capital,10.)
	await settle()
	var road_hits:=0
	var frontier: Dictionary=map.data.modules[-1]
	for strip: Array in frontier.road_paths.get(capital,[]):
		var at: Array = strip[1]
		if map.road_layer.road_at(Vector2(at[0],at[1]),.32)==capital: road_hits+=1
	check(road_hits>0,"Road hit at "+capital)
	print("Harbors ",map.harbor_layer.levels.size()," live routes ",map._merchant_seas.open_routes," bridges ",map.bridge_layer.bridge_count," roads ",road_hits)
	await capture("start")
	app._choose_map_mode("Markets")
	map.focus_province(map.data.countries["VDAI"].capital,2.7)
	await capture("trade-inland")
	check(map._frontier_trade.visible and not map._frontier_trade._shown.is_empty(),"Overland routes")
	app._choose_map_mode("Political")
	map.focus_province(capital,10.)
	await settle()
	check(not map._frontier_trade.visible,"Trade routes hidden in political view")
	map.fit_map()
	await capture("all-regions")
	var party: Dictionary=app.state.countries[tag]
	check(int(party.get("manpower",0))>=0,"Initial reserves")
	await capture("00-overview")
	if map.weather_enabled:app._toggle_weather()
	for key: String in ["PTON","VDAI","XNYU","XCHK","VCHA","XSAK","PSUG","XODO","XOIR"]:
		var id: String=map.data.countries[key].capital
		map.focus_province(id, .72 if key.begins_with("X") else 1.8)
		await capture(key+"-political")
	app._toggle_borders_only()
	for key: String in ["PTON","VDAI","XNYU","XCHK","VCHA","XSAK","PSUG","XODO","XOIR"]:
		var id: String=map.data.countries[key].capital
		map.focus_province(id,15.)
		await capture(key+"-near")
		map.focus_province(id,3.8)
		await capture(key+"-medium")
	for item: Array in [["indo",Vector2(-2100,4600),.21],["baik",Vector2(-3440,-1100),.75],["tundra",Vector2(2800,-3710),.32],["amur",Vector2(402,-34),.6],["central",Vector2(-904,-500),.121]]:
		map.focus_position(item[1],item[2])
		await capture(item[0])
	map.focus_province(map.data.countries["XSAK"].capital,11.5)
	await capture("Sakha")
	map.focus_province(map.data.countries["XSAK"].capital,24.)
	await capture("deep-winter")
	map._frontier_relief.set_month(7)
	await capture("deep-summer")
	map._frontier_relief.set_month(1)
	map.focus_position(Vector2(-1330,4700),.46)
	await capture("islands")
	if not map.weather_enabled: app._toggle_weather()
	for item: Array in [["Anadyr","XCHK",11.],["Lena","XSAK",14.],["Orkhon","XNYU",9.],["Red-River","VDAI",11.],["Vijaya","VCHA",10.],["Manila","PTON",10.],["Cebu","PSUG",8.],["Taiwan","TSIR",9.]]:
		map.focus_province(map.data.countries[item[1]].capital,item[2])
		await capture(item[0])
	map.focus_position(Vector2(-1324.,4699.),2.9)
	await capture("trade-sea")
	map.focus_province(capital,9.)
	app._select_province(capital)
	await capture("province")
	check(app._province_inspector._image.texture is AtlasTexture,"Local scenery in province details")
	var book: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://data/events/frontier_events.json"))
	var art_ids: Dictionary={}
	for story: Dictionary in book.stories:
		if art_ids.has(story.art): continue
		art_ids[story.art]=true
		var frame := HBoxContainer.new()
		preload("res://ui/japan_event_panel.gd")._art(frame,story.category,false,"",-1,-1,int(story.art))
		var picture = frame.find_child("EventArt",true,false)
		check(picture!=null and picture.texture is AtlasTexture and picture.texture.region.size.x>460,"Regional art "+story.id)
		frame.free()
	check(art_ids.size()==36,"All scenes")
	# Force a draw only in this isolated test, keeping real weights,
	# prerequisites, local effects, art, campaign clock and save format.
	var payload: Dictionary = app.rule_data.duplicate()
	payload.map_json = FileAccess.get_file_as_string(entry.map)
	payload.map_path = entry.map
	payload.frontier_events_json = FileAccess.get_file_as_string("res://data/events/frontier_events.json")
	var choices: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(app.JP_EVENTS_PATH))
	choices.selection_rules.monthly_gate_pct.peace=100
	payload.japan_events_json = JSON.stringify(choices)
	payload.save_json = Native.invoke_raw("save")
	var restored := Native.invoke("load",payload)
	if check(restored.get("ok",false),"Regional story setup"):
		# Opening objectives and global notices precede the first local draw.
		for i in 8:
			if restored.get("events",[]).is_empty() or restored.events.front().get("type","")=="jp_choice": break
			restored=Native.invoke("event",{"option":0})
		var frame := Native.invoke("advance",{"days":38,"prime_map":true})
		if check(frame.get("ok",false) and not frame.get("events",[]).is_empty() and frame.events[0].has("regional_art"),"Player story draw"):
			payload.save_json = Native.invoke_raw("save")
			restored=Native.invoke("load",payload)
			check(restored.events.front().id==frame.events.front().id,"Pending story after reload")
			app._render_frame(restored)
			await settle()
			app._show_next_event()
			await capture("event")
			if check(is_instance_valid(app.event_dialog),"Regional story window"):
				var picture = app.event_dialog.find_child("EventArt",true,false)
				check(picture!=null and picture.texture is AtlasTexture,"Regional story scene")
				print("Regional story ",restored.events.front().id)
				app._event_answer(1)
				await settle()
				check(app.state.events.is_empty() or app.state.events.front().id!=frame.events.front().id,"Resolve story")
	print("Memory allocated ",OS.get_static_memory_usage()," Video ",Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED))
	app.queue_free()
	await settle()
	print("Frontier ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
