extends SceneTree
# --script res://tools/regression_japan_island.gd -- --smoke [--qa-output=ABS]
# Uses the native campaign and in-memory save fixtures. No campaign files are changed.
const Native = preload("res://ui/native_campaign.gd")
const Fixture = preload("res://tools/native_save_fixture.gd")
const ISLAND = "Artificial Island"
const KOBE = "JPN-000391"
const KYOTO = "JPN-000632"
var app: Control
var button: Button
var checks := 0
var failures := 0
var output := ""

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output=arg.trim_prefix("--qa-output=")
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, message: String) -> bool:
	checks += 1
	if not ok:
		printerr("FAIL ",message)
		failures += 1
	return ok

func settle() -> void:
	for i in 6: await process_frame

func snap(label: String, window: Window) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(window.get_texture().get_image().save_png(output.path_join(label+".png"))==OK,"saved "+label)

func restore(world: Dictionary) -> bool:
	var rules: Dictionary = app.rule_data.duplicate()
	rules.map_json = FileAccess.get_file_as_string(app.current_scenario.map)
	rules.japan_events_json = FileAccess.get_file_as_string(app.JP_EVENTS_PATH)
	rules.save_json = Fixture.encode(world)
	var result := Native.invoke("load",rules)
	if not check(result.get("ok",false),result.get("message","load")): return false
	app._render_state(Native.invoke("snapshot"))
	return true

func open_plan(remove := false) -> Window:
	if remove:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_RIGHT
		event.pressed = true
		button.gui_input.emit(event)
	else:
		button.pressed.emit()
	await settle()
	var dialog := app.get_node_or_null("IslandProject") as Window
	if check(is_instance_valid(dialog),"project opens"):
		check(dialog.visible and dialog.find_child("IslandArt",true,false).texture!=null,"poster shown")
		check(not app._clock_running(),"clock paused")
	return dialog

func click(dialog: Window, key: String) -> void:
	if not is_instance_valid(dialog): return
	var target := dialog.find_child(key,true,false) as Button
	if check(target!=null,key+" button"):
		target.pressed.emit()
		await settle()
		check(not is_instance_valid(dialog),"dismissed")

func negotiate() -> void:
	var deals := 0
	var settled := false
	for i in 64:
		if app.state.events.is_empty():
			var p: Dictionary = Native.invoke("inspect",{"province":KOBE}).get("province",{})
			print("Island day ",app.state.day," owner ",p.get("owner")," controller ",p.get("controller")," ",p.get("dutch_settlement",{}))
			if app.state.day>540 or app.state.get("game_over",false): break
			app._render_state(Native.invoke("advance",{"days":92}))
			continue
		var item: Dictionary = app.state.events[0]
		print("QA event ",app.state.day," ",item.type," ",item.get("title",""))
		if item.has("offer_art"):
			check(int(item.offer_art)==deals,"offers in order")
			if not restore(Native.invoke("save").state): return
			app._show_next_event()
			await settle()
			var card: Window = app.event_dialog
			if not check(is_instance_valid(card),"offer opens"): return
			check(card.find_child("TradeEventArt",true,false).texture!=null,"event illustration")
			var buy := card.find_child("Choice1",true,false) as Button
			if not check(buy!=null and not buy.disabled,"paid choice enabled"): return
			await snap("Deal%d" % deals,card)
			var before: float=app.state.countries.JASH.treasury
			buy.pressed.emit()
			await settle()
			check(is_equal_approx(before-app.state.countries.JASH.treasury,float([300,500,800][deals])),"charge once")
			deals+=1
		elif item.get("settled",false):
			app._show_next_event()
			await settle()
			await snap("Arrival",app.event_dialog)
			app._event_answer(-1)
			await settle()
			settled=true
			break
		else:
			var choice := 0
			for j in item.get("options",[]).size():
				if item.options[j].get("enabled",true):
					choice=j
					break
			app._render_state(Native.invoke("event",{"option":choice}))
	if not check(deals==3 and settled,"all 3 merchant offers and arrival"): return
	var info := Native.invoke("inspect",{"province":KOBE,"building_previews":true})
	check(info.dutch_merchants==160 and info.dutch_residents==1200 and info.dutch_trade==22,"full investment")
	check(info.province.jp_population.dutch_arrivals==1200 and info.province.demographics.cultures.Dutch>0,"culture and census")
	check(app.world_map.harbor_layer.settlements.get(KOBE)==3,"full port")
	var map = app.world_map
	map.focus_province(KOBE,4.)
	var center: Vector2 = map.size*.5
	map.offset=center-Vector2(1120.95,1660.45)*map.zoom
	map.zoom_at(center,1000.)
	app._select_province(KOBE)
	app._province_inspector._tabs.current_tab=1
	await snap("DutchPort",root)
	var charter := await open_plan()
	await snap("Charter",charter)
	await click(charter,"Cancel")
	app._province_inspector._tabs.current_tab=4
	await settle()
	var roster = app._province_roster
	roster._select_group("ranged")
	await settle()
	var row: Dictionary=roster.rows.dutch_musketeers
	check(not row.plus.disabled,"hire at founded town")
	roster.get_parent().get_parent().ensure_control_visible(row.plus)
	await snap("Musketeers",root)
	if not row.plus.disabled:
		row.plus.pressed.emit()
		await settle()
		check(Native.invoke("save").state.countries.JASH.recruitment_queue.any(func(o):return o.unit=="dutch_musketeers"),"order placed")
		if not restore(Native.invoke("save").state): return
		check(not Native.invoke("remove_building",{"province":KOBE,"building":ISLAND}).get("ok",false),"active recruits block demolition")
		app._act("cancel_recruit")
		await settle()

func run() -> void:
	root.content_scale_size = Vector2i(1280,720)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup()
	await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":
			app.scenario_menu.select(i)
			app._setup_map_selected(i)
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	app._pause_clock()
	for i in 8:
		if app.state.events.is_empty(): break
		app._render_state(Native.invoke("event",{"option":0}))
	app._province_inspector._tabs.current_tab=1
	app._select_province(KYOTO)
	var trade := app.find_child("BuildingFilters",true,false).get_node("trade") as Button
	trade.button_pressed=true
	trade.pressed.emit()
	await settle()
	button=app.find_child("Build_Artificial_Island",true,false)
	if not check(button!=null and button.is_visible_in_tree(),"available in trade group"):
		quit(1)
		return
	check("sea coast" in app._province_inspector.building_preview(ISLAND).reason,"Kyoto rejected")
	var dialog := await open_plan()
	if dialog==null:
		quit(1)
		return
	check(dialog.find_child("Confirm",true,false)==null,"no action inland")
	await click(dialog,"Cancel")
	var world: Dictionary=Native.invoke("save").state
	world.countries.JASH.treasury=2500
	if not restore(world):
		quit(1)
		return
	app._select_province(KOBE)
	var map = app.world_map
	map.focus_province(KOBE,4.)
	var center: Vector2 = map.size*.5
	map.offset=center-Vector2(1120.95,1660.45)*map.zoom
	map.zoom_at(center,1000.)
	await settle()
	var preview: Dictionary=app._province_inspector.building_preview(ISLAND)
	check(preview.can_build and preview.cost==2000 and preview.dutch_trade==12 and preview.upkeep==2,"Kobe quote")
	var tip: Control = button._make_custom_tooltip(ISLAND)
	check(tip.find_child("IslandArt",true,false).texture!=null,"tooltip painting")
	tip.free()
	app._run_clock()
	dialog=await open_plan()
	await click(dialog,"Cancel")
	check(app._clock_running(),"cancel resumes clock")
	app._pause_clock()
	check(app.state.countries.JASH.treasury==2500,"cancel costs nothing")
	dialog=await open_plan()
	await snap("Project",dialog)
	await click(dialog,"Confirm")
	check(app.state.countries.JASH.treasury==500,"charged once")
	world=Native.invoke("save").state
	if not check(world.building_projects.get(KOBE,{}).has(ISLAND),"queued"):
		quit(1)
		return
	check(not map.harbor_layer.islands.has(KOBE),"no premature model")
	var project: Dictionary=world.building_projects[KOBE][ISLAND]
	project.progress=project.days-1
	if not restore(world):
		quit(1)
		return
	await app.advance(1)
	await settle()
	check(app.state.events.size()>0 and app.state.events[0].get("island_art",false),"completion event")
	if not restore(Native.invoke("save").state):
		quit(1)
		return
	app._show_next_event()
	await settle()
	if check(is_instance_valid(app.event_dialog),"pending event survives reload"):
		check(app.event_dialog.find_child("IslandArt",true,false)!=null,"completion art")
		await snap("VeryTradeIsland",app.event_dialog)
		app._event_answer(-1)
		await settle()
	check(app.state.events.is_empty(),"event dismissed")
	check(map.harbor_layer.visible and map.harbor_layer.islands.has(KOBE),"coastal model")
	await snap("Kobe",root)
	app._province_inspector._tabs.current_tab=3
	await settle()
	check("+10.00" in app._province_inspector._island_trade.text,"actual local results")
	await snap("Trade",root)
	app._province_inspector._tabs.current_tab=1
	await settle()
	check(not Native.invoke("recruit",{"province":KOBE,"unit":"dutch_musketeers"}).get("ok",false),"no premature training")
	world=Native.invoke("save").state
	# Protect the QA port from conquest for this census run. The native
	# fixture separately verifies occupation and control changes.
	for tag: String in world.countries:
		if tag in ["JASH","Neutral"]: continue
		var pair := "JASH|"+tag if "JASH"<tag else tag+"|JASH"
		var treaty: Dictionary = world.military.relations.get(pair,{})
		treaty.truce_until=600
		treaty.non_aggression_until=600
		world.military.relations[pair]=treaty
	world.countries.JASH.treasury=6000
	if not restore(world):
		quit(1)
		return
	await negotiate()
	if failures>0:
		quit(1)
		return
	app._province_inspector._tabs.current_tab=1
	await settle()
	dialog=await open_plan(true)
	await click(dialog,"Cancel")
	check(map.harbor_layer.islands.has(KOBE),"cancel keeps island")
	dialog=await open_plan(true)
	await click(dialog,"Confirm")
	check(not map.harbor_layer.islands.has(KOBE) and app._province_inspector.building_preview(ISLAND).queued==0,"removed")
	check(not Native.invoke("recruit",{"province":KOBE,"unit":"dutch_musketeers"}).get("ok",false),"no training after demolition")
	print("Artificial Island live: %d checks, %d failures" % [checks,failures])
	quit(0 if failures==0 else 1)
