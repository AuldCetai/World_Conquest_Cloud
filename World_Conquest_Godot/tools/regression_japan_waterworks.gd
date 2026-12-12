extends SceneTree
## Run with --script res://tools/regression_japan_waterworks.gd -- --smoke [--qa-output=<folder>].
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
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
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
	const ID := "JPN-000356"
	const DAM := "River Dam"
	const RICE := "Irrigated Rice"
	var world: Dictionary = Native.invoke("save").state
	var plans: Dictionary = preload("res://map/japan_waterworks.gd").capacities()
	check(world.provinces[ID].get("jp_irrigation_limit")==plans[ID],"New Japan campaign uses installed survey")
	world.countries.JASH.treasury = 40000
	world.military.ai_war_enabled = false
	for p: Dictionary in world.provinces.values(): p.erase("jp_irrigation_limit")
	world.provinces[ID].buildings.Farm = 10
	world.provinces[ID].rural = 10000
	if not restore(world): quit(1);return
	app._show_building_site(ID)
	await settle()
	var panel = app._province_inspector
	var strip = app._irrigation
	var layer = app.world_map.waterworks
	var limit := int(plans[ID])
	var grid = app.find_child("BuildingIcons",true,false)
	var dam = grid.get_node("Build_River_Dam")
	var rice = grid.get_node("Build_Irrigated_Rice")
	check(strip.is_visible_in_tree() and not strip._show.disabled,"River controls on Buildings")
	check(panel.building_preview(DAM).irrigation_limit==limit and panel.building_preview(DAM).can_build,"Old save rebound to survey")
	check(not panel.building_preview(RICE).can_build,"Dam required")
	check(not layer.drawings.has(ID),"No structures before order")
	strip._next.pressed.emit()
	check(app.selected_province!=ID and plans.has(app.selected_province) and app.state.territory_owner.get(app.selected_province)=="JASH","Cycle owned sites")
	app._show_building_site(ID)
	strip._show.pressed.emit()
	await settle()
	check(layer.is_previewing(ID) and layer.drawings.has(ID) and layer.visible,"Survey preview")
	await snap("Koka-Plan")
	strip._show.pressed.emit()
	check(not layer.drawings.has(ID),"Close plan")
	dam.pressed.emit()
	await settle()
	check(app.state.building_projects.get(ID,{}).has(DAM),"Dam ordered from building tile")
	if not app.state.building_projects.get(ID,{}).has(DAM): quit(1);return
	check(not layer.drawings.has(ID),"Dam withheld during construction")
	app.world_map.focus_province(ID,18)
	await snap("Koka-Project")
	if not await finish_job(ID,DAM): quit(1);return
	check(layer.drawings.has(ID) and layer.drawings[ID]._dam,"Reservoir on completion")
	app.world_map.zoom = app.world_map.maximum_zoom
	app.world_map.show_waterworks(ID)
	layer.preview("")
	await snap("Koka-Dam")
	var info: Dictionary=panel.building_preview(RICE)
	check(info.can_build and info.converts_farm and info.food == 3,"Offer conversion for fully employed labour")
	rice.pressed.emit()
	await settle()
	var confirm = app.get_node_or_null("ConvertFarm")
	if confirm==null:
		printerr("No conversion ",info)
		quit(1);return
	await snap("Koka-Conversion")
	confirm.canceled.emit()
	await settle()
	check(not app.state.building_projects.has(ID) and app.state.settlement_buildings[ID].Farm==10,"Cancel leaves crops intact")
	rice.pressed.emit()
	await settle()
	app.get_node("ConvertFarm").confirmed.emit()
	await settle()
	check(app.state.settlement_buildings[ID].Farm==10 and app.state.building_projects[ID].has(RICE),"Conversion queued")
	if not await finish_job(ID,RICE): quit(1);return
	check(app.state.settlement_buildings[ID].Farm==9 and layer.drawings[ID]._rice==1,"Field replaces farm only on completion")
	info=panel.building_preview(RICE)
	check(info.food==4 and not info.converts_farm,"Freed workers for next parcel")
	check(not Native.invoke("remove_building",{"province":ID,"building":DAM}).get("ok",false),"Dam is required while fields exist")
	rice.pressed.emit()
	await settle()
	check(not app.has_node("ConvertFarm") and app.state.building_projects[ID].has(RICE),"Free workers avoid conversion")
	if not await finish_job(ID,RICE): quit(1);return
	check(app.state.settlement_buildings[ID].Farm==9 and layer.drawings[ID]._rice==2,"Second field is additional")
	check(panel._last_view.get("irrigation",{}).get("food")==8 and "8.00 food" in panel._rice_yield.text,"Live harvest in Goods")
	world = Native.invoke("save").state
	world.provinces[ID].rural=30000
	world.provinces[ID].buildings[RICE]=limit
	if not restore(world): quit(1);return
	await settle()
	check(not panel.building_preview(RICE).can_build and layer.drawings[ID]._rice==limit,"Capacity enforced after reload")
	check(not Native.invoke("build",{"province":ID,"building":RICE}).get("ok",false),"Reject overbuilding")
	app.world_map.show_waterworks(ID)
	layer.preview("")
	var bounds: Rect2 = layer.site_bounds(ID)
	var camera := Rect2(bounds.position*app.world_map.zoom+app.world_map.offset,bounds.size*app.world_map.zoom)
	check(app.world_map.visible_map_rect().encloses(camera),"Show site frames the connected fields")
	await snap("Koka-Rice")
	app._building_action(RICE,true)
	await settle()
	check(layer.drawings[ID]._rice==limit-1,"Removal rolls back last plot")
	strip._show.pressed.emit()
	panel._tabs.current_tab=0
	await settle()
	check(not layer.is_previewing(ID),"Closing Buildings clears proposal")
	for other: String in ["JPN-000358","JPN-000632"]:
		if not plans.has(other):continue
		world.provinces[other].buildings[DAM]=1
		world.provinces[other].buildings[RICE]=plans[other]
		world.provinces[other].rural=70000
		if not restore(world):quit(1);return
		app._show_building_site(other)
		app.world_map.show_waterworks(other)
		layer.preview("")
		await snap(world.provinces[other].name+"-Rice")
	# Exercise every retained mesh, including the fog transition, without
	# altering the campaign or advancing the economy.
	var sight: Dictionary = app.world_map.data.visibility.duplicate()
	var all_levels := {}
	for id: String in plans:
		app.world_map.data.visibility[id] = 2
		all_levels[id] = {"River Dam":1,"Irrigated Rice":plans[id]}
	var all_sites := {"settlement_buildings":all_levels,"player_tag":"JASH"}
	layer.apply_snapshot(all_sites,true)
	await settle()
	check(layer.drawings.size()==plans.size(),"Every surveyed reach renders")
	for id: String in plans:
		check(layer.drawings.has(id) and layer.drawings[id]._rice == plans[id],"Complete surveyed site "+id)
		app.world_map.data.visibility[id] = 1
	layer.apply_snapshot(all_sites,true)
	check(layer.drawings.is_empty(),"Fog hides completed works")
	app.world_map.data.visibility = sight
	layer.apply_snapshot(app.state,true)
	await settle()
	print("Japan waterworks ",checks," checks, ",errors," errors")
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
