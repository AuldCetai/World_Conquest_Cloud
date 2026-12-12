extends SceneTree
## Run with --script res://tools/regression_japan_mines.gd -- --smoke [--qa-output=<folder>].
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var output := ""
var errors:=0
var checks:=0
func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):output=arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():quit(2);return
	if not output.is_empty():DirAccess.make_dir_recursive_absolute(output)
	verify.call_deferred()
func check(value:bool,message:String):
	checks+=1
	if not value:
		printerr("FAIL ",message)
		errors+=1
func settle():
	for i in 7:await process_frame
func snap(name:String):
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output+"/"+name+".png")
func verify():
	root.content_scale_size=Vector2i(1400,900)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	if not app.has_method("_show_setup"):quit(1);return
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JTAK");await app._start_from_setup();await settle()
	for i in 18:
		if app.state.events.is_empty():break
		if is_instance_valid(app.event_dialog):app._event_answer(0)
		else:app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	app._pause_clock()
	while app._advancing: await app.day_advanced
	# Keep the fixture independent of real keyboard input during capture.
	app.set_process_input(false)
	app.set_process_unhandled_input(false)
	const ID := "JPN-000405"
	var map = app.world_map
	var layer = map.mines
	var strip = app._mine_sites
	var world: Dictionary = Native.invoke("save").state
	world.countries.JTAK.treasury=40000
	world.military.ai_war_enabled=false
	if not restore(world): quit(1);return
	app._show_building_site(ID)
	await settle()
	check(strip.is_visible_in_tree() and not strip._show.disabled,"Mine control on Buildings")
	check(layer.has_site(ID) and layer.limits[ID]==12,"Local quarry")
	var button = app.find_child("BuildingIcons",true,false).get_node("Build_Mine")
	strip._show.pressed.emit()
	await snap("Mine-plan")
	check(layer.is_previewing(ID) and layer.visible and layer.drawings.has(ID),"Preview on mapped hillside")
	check(map.visible_map_rect().get_center().distance_to(layer.center(ID)*map.zoom+map.offset)<2,"Mine framed in play area")
	check(not map.building_layer.placed_counts[ID].has("Mine"),"No duplicate mine in town")
	check(layer.drawings[ID]._built==3,"Starting inventory")
	check(layer.lanes.has(ID) and layer.lanes[ID].mesh!=null,"Camp connects to a haul road")
	var loc: Vector2 = layer.drawings[ID].position
	strip._show.pressed.emit()
	await snap("Mine-start")
	check(not layer.is_previewing(ID) and layer.drawings[ID]._built==3,"Close plan")
	strip._next.pressed.emit()
	await settle()
	check(app.selected_province!=ID and layer.is_previewing(app.selected_province) and map.data.owner(app.selected_province)=="JTAK","Next local mine")
	app._show_building_site(ID)
	await settle()
	check(not layer.is_previewing(ID),"Province change closes plan")
	strip._show.pressed.emit()
	button.pressed.emit()
	await settle()
	check(app.state.building_projects.get(ID,{}).has("Mine"),"First extra level ordered")
	check(layer.drawings[ID]._built==3,"Paid project has not advanced art yet")
	if not await finish_job(ID,"Mine"): quit(1);return
	check(layer.drawings[ID]._built==4 and layer.drawings[ID].position==loc,"Completion adds on same plot")
	var full: Dictionary = Native.invoke("save").state
	full.provinces[ID].buildings.Mine=12
	full.provinces[ID].buildings.Farm=7
	if not restore(full): quit(1);return
	app._show_building_site(ID)
	await settle()
	if not layer.is_previewing(ID):strip._show.pressed.emit()
	await snap("Mine-max-plan")
	strip._show.pressed.emit()
	await snap("Mine-max")
	check(layer.drawings[ID]._built==12 and layer.drawings[ID].position==loc,"Maximum mine on same plot")
	var levels: Dictionary = app.state.settlement_buildings.duplicate(true)
	var fog: Dictionary = app.state.visibility.duplicate()
	fog[ID]=1
	map.apply_state({"visibility":fog})
	check(not layer.drawings.has(ID) and not layer.lanes.has(ID),"Fog covers both mine and road")
	var key := "mine:"+ID
	check(not map.waterworks.clearance._stages.has(key),"Release hidden crown transforms")
	map.apply_state(app.state)
	check(layer.drawings.has(ID) and layer.drawings[ID].position==loc,"Same site returns")
	levels[ID].erase("Mine")
	map.apply_state({"settlement_buildings":levels})
	check(not layer.drawings.has(ID) and not layer.lanes.has(ID) and not map.waterworks.clearance._stages.has(key),"Restore terrain on demolition")
	map.show_mine(ID)
	check(layer.drawings[ID]._built==0 and not map.waterworks.clearance._stages.has(key),"Preview alone clears no vegetation")
	map.set_map_mode("Population")
	check(not layer.visible and not layer._roads.visible,"Analytical mode")
	map.set_map_mode("Political")
	layer.preview("")
	map.apply_state(app.state)
	var reveal=Native.invoke("developer_option",{"option":"reveal_map","enabled":true})
	check(reveal.get("ok",false),"Test survey visibility")
	var all_seen=Native.invoke("snapshot")
	map.apply_state(all_seen)
	check(layer.limits.size()==266,"Survey and deposit eligibility")
	var mines := {}
	for pid: String in layer.limits:
		check(layer.has_site(pid),"Valid location "+pid)
		mines[pid]={"Mine":layer.limits[pid]}
	# Confirm every camp and road can be streamed in, including deposits
	# which do not have a mine at game start. Leave the actual save untouched.
	layer.apply_snapshot({"settlement_buildings":mines},true)
	var plans := preload("res://map/japan_terrain_clearance.gd").mine_sites
	for pid: String in mines:
		layer.set_camera(24.,Vector2(350,240)-24.*layer.center(pid),Vector2(700,480),"Political")
		check(layer.drawings.has(pid) and layer.drawings[pid]._built==mines[pid].Mine,"Complete site "+pid)
		check(layer.lanes.has(pid) and layer.lanes[pid].mesh!=null,"Working lane "+pid)
		if layer.lanes.has(pid):
			var first: Array = plans[pid].road[0]
			var mouth: Vector2 = layer.drawings[pid].transform * Vector2(-.15,.72)
			check(mouth.distance_to(Vector2(first[0],first[1]))<.01,"Yard gate "+pid)
	await settle()
	layer.apply_snapshot({"settlement_buildings":{}},true)
	check(layer.lanes.is_empty() and layer.drawings.is_empty(),"Reclaim all mine sites")
	for stage: String in map.waterworks.clearance._stages:
		check(not stage.begins_with("mine:"),"All road cover released")
	layer.apply_snapshot(all_seen,true)
	print("Japan mine survey ",layer.limits.size()," eligible, ",checks," checks, ",errors," errors")
	quit(1 if errors else 0)

func restore(world: Dictionary) -> bool:
	var rules: Dictionary = app.rule_data.duplicate()
	rules.map_json = FileAccess.get_file_as_string(app.current_scenario.map)
	rules.japan_events_json = FileAccess.get_file_as_string(app.JP_EVENTS_PATH)
	rules.save_json = preload("res://tools/native_save_fixture.gd").encode(world)
	var result := Native.invoke("load",rules)
	check(result.get("ok",false),"Reload " + str(result.get("message","")))
	if not result.get("ok",false): return false
	app._render_state(Native.invoke("snapshot"))
	return true

func finish_job(id: String, kind: String) -> bool:
	# Jump to the final day in the test save, then use the real daily simulation.
	app._pause_clock()
	while app._advancing: await app.day_advanced
	var saved := Native.invoke("save")
	if not saved.has("state"):
		printerr("Cannot save active project ",saved.get("message",""))
		return false
	var world: Dictionary = saved.state
	if not world.building_projects.get(id,{}).has(kind):return false
	var job: Dictionary = world.building_projects[id][kind]
	job.progress=job.days-1
	if not restore(world):return false
	await app.advance(1)
	await settle()
	check(not app.state.building_projects.get(id,{}).has(kind),"Complete "+kind)
	return true
