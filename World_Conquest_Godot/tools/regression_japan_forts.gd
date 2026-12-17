extends "res://tools/regression_ryukyu_scenery.gd"
## Use -- --smoke --ryukyu. Does not read or write user saves.
const Survey = preload("res://map/japan_terrain_clearance.gd")
const SAVE = preload("res://tools/native_save_fixture.gd")
const HOME := "JPN-000632"
const ISLE := "JPN-000664"

func run() -> void:
	await open()
	if not is_instance_valid(bar): return
	bar.hide()
	map.set_weather_enabled(false)
	map.set_display_options({"show_borders":false,"show_country_names":false,"show_armies":false})
	map.atmosphere_layer.set_wave_preview(true,17.)
	var forts = map.forts
	var base: Dictionary = Native.invoke("snapshot")
	var buildings: Dictionary = base.settlement_buildings.duplicate(true)
	var sight := {}
	var dev := {}
	var land := 0
	var usable := 0
	for id: String in map.data.province_ids:
		var dry: bool = not map.data.is_water(id)
		check(forts.has_site(id)==dry,id+" pad matches land")
		sight[id] = 2
		if not dry: continue
		land += 1
		var point: Vector2 = forts.center(id)
		var fits := false
		for ring: PackedVector2Array in map.data.outlines.get(id,[]):
			if Geometry2D.is_point_in_polygon(point,ring): fits = true
		check(fits,id+" center inside province")
		if not map.data.provinces[id].get("habitable",true): continue
		usable += 1
		if not buildings.has(id): buildings[id]={}
		buildings[id].Fort=1
		dev[id]=10
	check(land==518 and usable==516,"Japan and Ryukyu dry and habitable counts")
	var fixture := {"settlement_buildings":buildings,"settlement_development":dev,"visibility":sight}
	map.apply_state(fixture)
	await aim(forts.center(HOME),24.)
	check(forts.completed.size()==usable,"All built forts visible")
	check(forts.mesh!=null and forts.mesh.get_surface_count()==1,"Single batch")
	check(forts.lanes.mesh!=null and forts.lanes.visible,"Approaches available")
	for id: String in forts.completed:
		check(not map.building_layer.placed_counts.get(id,{}).has("Fort"),id+" no duplicate")
		check(forts.completed[id]==3,id+" mature")
	var old: int = forts.mesh_builds
	map.apply_state(fixture)
	check(forts.mesh_builds==old,"No redraw for repeated snapshot")
	var fog := sight.duplicate()
	fog[HOME]=1
	fog[ISLE]=0
	map.apply_state({"visibility":fog})
	check(forts.completed.size()==usable-2 and not forts.completed.has(HOME) and not forts.completed.has(ISLE),"Conceal in fog")
	map.apply_state({"visibility":sight})
	check(forts.completed.size()==usable,"Restore in sight")
	map.set_display_options({"show_locations":false})
	check(not forts.visible,"Location option")
	map.set_display_options({"show_locations":true})
	for sample in [["FortKyoto",HOME],["FortHimeji","JPN-000313"],["FortKagoshima","JPN-000546"],
			["FortIsland",ISLE],["FortUrasoe","JPN-000665"],["FortSmall","JPN-000656"],["FortSmallWest","JPN-000500"]]:
		await capture(sample[0],forts.center(sample[1]),24.)
	for i in 4:
		var growth = {HOME:[0,3,6,10][i],ISLE:[0,3,6,10][i]}
		map.apply_state({"settlement_development":growth})
		check(forts.completed[HOME]==i and forts.completed[ISLE]==i,"Development tier "+str(i))
		await capture("KyotoTier"+str(i),forts.center(HOME),24.)
		await capture("NagoTier"+str(i),forts.center(ISLE),24.)
	var claims: Dictionary = map.waterworks.clearance._stages
	check(claims.has("fort:"+HOME) and claims.has("fort:"+ISLE),"Both types clear vegetation")
	map.apply_state({"settlement_buildings":{}})
	check(forts.completed.is_empty() and not forts.visible and forts.mesh==null,"Clear forts")
	check(not forts.lanes.visible and forts.lanes.mesh==null,"Remove approaches")
	check(map.overlay_layer.compact_towns.is_empty(),"Undo island compaction")
	check(not claims.keys().any(func(k): return k.begins_with("fort:")),"Release all clearings")
	for group: Dictionary in map.waterworks.clearance._groups.values():
		check(group.values().all(func(b):return b.covers==0),"No pending tree or field cover after removal")
	await check_campaign()
	print("Fort pads ",land,", playable ",usable,", ",checks," checks, ",faults," failures")
	quit(1 if faults else 0)

func check_campaign() -> void:
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign.json")
	rules.country = "JASH"
	rules.seed = 235
	rules.default_reveal_map = true
	var init := Native.invoke("start",rules)
	if not check(init.get("ok",false),"Native start"): return
	for _event in 16:
		if init.get("events",[]).is_empty(): break
		init=Native.invoke("event",{"option":0})
	var id: String = init.countries[init.player_tag].capital
	var world: Dictionary = Native.invoke("save").state
	world.provinces[id].buildings.erase("Fort")
	world.countries[init.player_tag].treasury = 100000
	world.military.ai_war_enabled = false
	rules.save_json = SAVE.encode(world)
	if not check(Native.invoke("load",rules).get("ok",false),"Native load before fort"): return
	var command := {"province":id,"building":"Fort"}
	var result := Native.invoke("build",command)
	if not check(result.get("ok",false),"Place fort "+str(result.get("message",""))): return
	map.apply_state(Native.invoke("snapshot"))
	check(not map.forts.completed.has(id),"No fort while queued")
	world = Native.invoke("save").state
	var job: Dictionary = world.building_projects[id].Fort
	job.progress=job.days-1
	rules.save_json=SAVE.encode(world)
	if not check(Native.invoke("load",rules).get("ok",false),"Load project"): return
	var tick := Native.invoke("advance",{"days":1,"compact_snapshot":true})
	check(not tick.get("building_projects",{}).get(id,{}).has("Fort"),"Native project completed")
	map.apply_state(tick)
	check(map.forts.completed.has(id),"Native completion")
	var original: Vector2 = map.forts.center(id)
	rules.save_json=Native.invoke_raw("save")
	if not check(Native.invoke("load",rules).get("ok",false),"Reload completed fort"): return
	map.apply_state(Native.invoke("snapshot"))
	check(map.forts.completed.has(id) and map.forts.center(id)==original,"Unchanged on load")
	check(not Native.invoke("build",command).get("ok",false),"No second fort")
	check(Native.invoke("remove_building",command).get("ok",false),"Native removal")
	map.apply_state(Native.invoke("snapshot"))
	check(not map.forts.completed.has(id),"Removed from map")
