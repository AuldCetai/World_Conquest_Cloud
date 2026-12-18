extends "res://tools/regression_ryukyu.gd"
## Disposable engine probe. Uses native simulation, the actual title and map.
const KING := "JJOS"
const CAPITAL := "JPN-000697"

func run() -> void:
	realms = Native.read_json("res://data/regions/korea/realms.json")
	for row: Dictionary in Native.read_json("res://data/scenarios/index.json").scenarios:
		if row.id == "japan_1400": entry = row
	if not check(entry.has("ryukyu_map"),"Registered three charts"):
		quit(1)
		return
	if "--screens-only" not in OS.get_cmdline_user_args(): probe()
	if "--native-only" not in OS.get_cmdline_user_args():
		await play_korea()
		if is_instance_valid(app):
			app._pause_clock()
			app.queue_free()
			await process_frame
	print("Korea ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)

func probe() -> void:
	var rules := Native.rules()
	rules.seed = 235
	rules.japan_events_json = FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	rules.default_reveal_map = false
	for path: String in [entry.legacy_map,entry.ryukyu_map,entry.korea_map]:
		rules.map_json = FileAccess.get_file_as_string(path)
		rules.map_path = path
		rules.country = KING if path == entry.korea_map else "JASH"
		var result := Native.invoke("start",rules)
		if not check(result.get("ok",false),path+" start "+str(result.get("message",""))): return
		var copy := Native.invoke_raw("save")
		var w: Dictionary = JSON.parse_string(copy).state
		check(w.provinces.size() == (663 if path==entry.legacy_map else 696 if path==entry.ryukyu_map else 991),path+" province count")
		check(w.countries.has(KING)==(path==entry.korea_map),path+" installed regions")
		var payload := rules.duplicate()
		payload.save_json = copy
		var loaded := Native.invoke("load",payload)
		if not check(loaded.get("ok",false),path+" load "+str(loaded.get("message",""))): return
		print("Roundtrip ",w.provinces.size()," regions ",w.get("region_modules",[]).size())
		if path != entry.korea_map: continue
		var realm: Dictionary = w.countries[KING]
		check(realm.manpower > 0 and realm.manpower <= result.military.manpower_capacity and realm.manpower_capacity == result.military.manpower_capacity,"Opening reserve after authority")
		var ruler: Dictionary = w.people.records[realm.household_people.ruler]
		check(ruler.dynasty=="Yi","Royal house")
		check(not w.economy.get("frozen",{}).get(KING,{}).has("shogun_tag"),"Independent treasury")
		check(realm.capital == CAPITAL and ruler.name == "Jeongjong" and realm.primary_culture == "Korean","Korean crown")
		var count := 0
		for id: String in w.provinces:
			var p: Dictionary = w.provinces[id]
			if p.get("region_pack")!="korea": continue
			count += 1
			check(p.owner==KING and p.controller==KING and p.cores.has(KING) and p.habitable and not p.water and p.rural+p.urban>0,id+" census")
			for other: String in p.neighbors:
				check(id in w.provinces[other].neighbors,id+" symmetric edge "+other)
		check(count==295,"Korean counties")
		var port := Native.invoke("inspect",{"province":"JPN-000756","building_previews":true})
		check(port.get("harbor_goods",{}).get("fish",0)>0 and port.get("harbor_net",0)>0,"Dongnae productive")
		var finance := Native.invoke("finance",{"compact":true})
		var market: Dictionary = finance.get("market",{})
		check(market.get("policies",{}).has("dongnae"),"Joseon controls trade")
		var routes: Array = market.get("candidates",{}).keys().filter(func(k): return str(k).begins_with("dongnae>"))
		if check(not routes.is_empty(),"Outbound Korean route"):
			var first: Dictionary = market.candidates["dongnae>hakata"]
			check(first.get("road_available",false) and first.road_sea_length>0,"Dry and sea trade legs")
			var inland: Dictionary = market.candidates.get("dongnae>kaesong",{})
			check(inland.get("road_available",false) and inland.road_sea_length==0 and inland.road_total_length>500,"Overland royal highway")
			var dest := str(routes[0]).get_slice(">",1)
			var assigned := Native.invoke("trade_policy",{"market":"dongnae","manual":true,"shares":{dest:100}})
			check(assigned.get("ok",false),"Merchant assigned to "+dest)
		print("Korea: ",routes.size()," export choices, ruler ",ruler.name," dynasty ",ruler.dynasty," port ",port.get("harbor_net"))
		simulate_month(loaded,KING)
		payload.save_json = Native.invoke_raw("save")
		var month := Native.invoke("load",payload)
		check(month.get("ok",false),"February save load "+str(month.get("message","")))
		# Fund only a disposable world. Exercise the real order handlers.
		w.countries[KING].treasury = 40000
		payload.save_json = preload("res://tools/native_save_fixture.gd").encode(w)
		var prepared := Native.invoke("load",payload)
		if not check(prepared.get("ok",false),"Building fixture "+str(prepared.get("message",""))): return
		check(w.provinces["JPN-000698"].get("jp_irrigation_limit",0)>0,"Han irrigation plan")
		var dam := Native.invoke("build",{"province":"JPN-000698","building":"River Dam"})
		check(dam.get("ok",false),"Han dam order "+str(dam.get("message","")))
		var blocked := Native.invoke("build",{"province":"JPN-000790","building":"Harbor"})
		check(not blocked.get("ok",false),"Inland harbor prohibited")
		for i in [1,2]:
			var upgrade := Native.invoke("upgrade_road",{"province":CAPITAL,"level":i})
			check(upgrade.get("ok",false),"Road upgrade "+str(i)+" "+str(upgrade.get("message","")))
		var harbor := ""
		for county: String in w.provinces:
			var site: Dictionary = w.provinces[county]
			if site.get("region_pack","")=="korea" and site.has("sea_id") and not site.buildings.has("Harbor"):
				harbor=county
				break
		var docks := Native.invoke("build",{"province":harbor,"building":"Harbor"})
		check(docks.get("ok",false),"Open a new port "+harbor+" "+str(docks.get("message","")))
		test_transport(w,payload)

func test_transport(w: Dictionary, payload: Dictionary) -> void:
	var seen := {CAPITAL:true}
	var queue := [CAPITAL]
	while not queue.is_empty():
		var id: String = queue.pop_back()
		if not check(w.provinces[id].has("travel_neighbors"),"Travel links "+id): return
		for other: String in w.provinces[id].travel_neighbors:
			var neighbor: Dictionary = w.provinces[other]
			check(other in w.provinces[id].neighbors and id in neighbor.get("travel_neighbors",neighbor.neighbors),"Reciprocal travel "+id+" "+other)
			if seen.has(other) or neighbor.get("region_pack")!="korea": continue
			seen[other] = true
			queue.append(other)
	check(seen.size()==295,"All counties reachable from Kaesong")
	var army := ""
	for key: String in w.military.armies:
		if w.military.armies[key].owner==KING:
			army=key
			break
	if not check(not army.is_empty(),"Joseon army"): return
	var soldier: Dictionary = w.military.armies[army]
	soldier.province=CAPITAL
	soldier.status="stationed"
	soldier.erase("movement")
	# Pre-network saves have geographic neighbors only.
	for p: Dictionary in w.provinces.values(): p.erase("travel_neighbors")
	payload.save_json=preload("res://tools/native_save_fixture.gd").encode(w)
	var old := Native.invoke("load",payload)
	if not check(old.get("ok",false),"Upgrade old road graph "+str(old.get("message",""))): return
	var order := Native.invoke("move",{"army":army,"province":"JPN-000812"})
	if not check(order.get("ok",false),"Issue cross-border detour "+str(order.get("message",""))): return
	var moved: Dictionary = JSON.parse_string(Native.invoke_raw("save")).state
	var move: Dictionary = moved.military.armies[army].movement
	check(move.target=="JPN-000984" and move.route==["JPN-000812"],"Army follows retained roads")
	# Simulate a pre-update army already marching across a retired connection.
	var arrival: int = move.arrival_day
	move.target="JPN-000812"
	move.route=[CAPITAL]
	for p: Dictionary in moved.provinces.values(): p.erase("travel_neighbors")
	payload.save_json=preload("res://tools/native_save_fixture.gd").encode(moved)
	var restored := Native.invoke("load",payload)
	if not check(restored.get("ok",false),"Load legacy march "+str(restored.get("message",""))): return
	var upgraded: Dictionary = JSON.parse_string(Native.invoke_raw("save")).state.military.armies[army].movement
	check(upgraded.target==move.target and upgraded.arrival_day==arrival and upgraded.route==["JPN-000984",CAPITAL],"Keep arrival and reroute queued march")

func play_korea() -> void:
	root.content_scale_size = Vector2i(1920,1080)
	root.size = root.content_scale_size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	if not output.is_empty(): app._files.folder = output
	if not app._title_visible(): app._show_title()
	await settle()
	app._title.buttons.NewCampaign.pressed.emit()
	await settle()
	app.setup_window.find_child("OtherNations",true,false).pressed.emit()
	await settle()
	var picker = app._nation_picker_dialog.find_child("NationSelectionMap",true,false).get_parent()
	if not check(picker.find_child("Focus_korea",true,false)!=null,"Korea shortcut"): return
	picker.find_child("Focus_korea",true,false).pressed.emit()
	await settle()
	if not check(picker.preview.get("country_points",{}).has(KING),"Korea picker data"):return
	var p: Array = picker.preview.country_points[KING]
	var hit: Vector2 = picker.map_rect().position + Vector2(p[0],p[1])*picker.map_rect().size
	check(Rect2(Vector2.ZERO,picker.map.size).has_point(hit),"Joseon visible")
	check(picker.choose_at(hit)==KING,"Joseon picker hit")
	await settle()
	await capture("00-selection")
	picker.play.pressed.emit()
	for frame in 1800:
		if not app.state.is_empty():break
		await process_frame
	if not check(app.state.get("player_tag")==KING,"Play as Joseon"):return
	check(app.state.military.manpower <= app.state.military.manpower_capacity,"Opening reserve on HUD")
	app._pause_clock()
	app._clear_selection()
	await settle()
	var map = app.world_map
	if not check(map.data.modules.size()==3,"All live regions"): return
	var pack: Dictionary = map.data.modules[1]
	check(is_instance_valid(map._terra_incognita) and map._terra_incognita.visible,"Permanent fog above the map")
	for point: Vector2 in [Vector2(-574,541),Vector2(200,377),Vector2(1000,117)]:
		check(map.data.is_uncharted(point) and map.data.pick(point)=="","Uncharted mainland is not a sea province")
	var sea := Vector2(102,1039)
	check(not map.data.is_uncharted(sea) and map.data.is_water(map.data.pick(sea)),"Sea zone remains in the geographic data")
	check(map.get_province_at_screen(map.world_to_screen(sea)).is_empty(),"Open sea cannot select a province")
	check(not app._imperial_button.visible,"Independent court")
	check(pack.march_routes.size()==393+8 and pack.retired_roads.size()==350,"Sparse network and eight ferries")
	for key: String in pack.retired_roads:
		var a := key.get_slice("|",0)
		var b := key.get_slice("|",1)
		var via: String = pack.retired_roads[key]
		var left: Dictionary = map.data.provinces[a]
		var right: Dictionary = map.data.provinces[b]
		check(b in left.neighbors and b not in left.travel_neighbors and via in left.travel_neighbors and via in right.travel_neighbors,"One intermediate county "+key)
		var path: PackedVector2Array = map.overlay_layer.marches.between(a,b)
		var back: PackedVector2Array = map.overlay_layer.marches.between(b,a)
		back.reverse()
		var join: PackedVector2Array = map.overlay_layer.marches.between(a,via)
		join.append_array(map.overlay_layer.marches.between(via,b).slice(1))
		check(path.size()>2 and path==back and path==join,"Legacy march follows the bypass "+key)
	for key: String in pack.march_routes:
		var a := key.get_slice("|",0)
		var b := key.get_slice("|",1)
		var path: PackedVector2Array = map.overlay_layer.marches.between(a,b)
		var back: PackedVector2Array = map.overlay_layer.marches.between(b,a)
		back.reverse()
		check(path.size()>=2 and path==back and a in map.data.provinces[b].neighbors,"Reversible road "+key)
		for side: Array in [[a,b],[b,a]]:
			if side[0] in pack.towns: check(side[1] in map.data.provinces[side[0]].travel_neighbors,"Simulation uses painted road "+key)
		if a in pack.towns: check(path[0].distance_to(map.data.centers[a])<.001,"March start "+key)
		if b in pack.towns: check(path[-1].distance_to(map.data.centers[b])<.001,"March end "+key)
	var crossing: PackedVector2Array = map.overlay_layer.marches.between(CAPITAL,"JPN-000361")
	check(crossing.size()>10,"Continuous path to Sasebo through both Tsushima districts")
	var tiles := 0
	for module: Dictionary in map.data.modules:
		if module.id!="ming": tiles+=module.land_tiles.tiles.size()
	check(map.background_layer._regions.tile_count==tiles,"All terrain decoded")
	check(pack.towns.size()==295 and pack.fort_sites.size()==295,"Architecture")
	check(map._korean_rivers.river_count==10,"Watercourses")
	for id: String in pack.towns:
		check(map.data.pick(map.data.centers[id])==id,id+" town hit")
		check(map.forts.has_site(id),id+" fort")
		if pack.mines.has(id): check(map.mines.has_site(id),id+" mine limits")
	for row: Dictionary in pack.harbors:
		check(map.harbor_layer.records.any(func(h):return h.province==row.province),row.province+" port")
		check(map.harbor_layer._fishing.spots.get(row.province,[]).size()==3 and map.harbor_layer._fishing._track_offsets.has(row.province),row.province+" fishing tracks for all levels")
	check(map.harbor_layer.levels.get("JPN-000756",0)>=3,"Dongnae dock")
	map.focus_province(CAPITAL,13.)
	await settle()
	await capture("01-kaesong")
	map.set_borders_only(true)
	map.fit_map()
	await settle()
	await capture("15-chart")
	map._fitted = false
	map.zoom = 1.65
	map.offset = map.visible_map_rect().get_center()-Vector2(-163,647)*map.zoom
	map._apply_camera()
	await settle()
	await capture("16-frontier")
	var initial_fog := bool(app._fog_button.button_pressed)
	for pass_index in 2:
		app._fog_button.pressed.emit()
		await settle()
		check(app._fog_button.button_pressed == (not initial_fog if pass_index==0 else initial_fog),"Campaign fog toggled")
		check(map._terra_incognita.is_visible_in_tree(),"Frontier remains visible with either fog setting")
		if DisplayServer.get_name() != "headless":
			await RenderingServer.frame_post_draw
			var frame := root.get_texture().get_image()
			var pixel := Vector2i(map.global_position + map.world_to_screen(Vector2(-574,541)))
			check(frame.get_used_rect().has_point(pixel) and frame.get_pixelv(pixel).v < .08,"Mainland stays black")
	if "--north-only" in OS.get_cmdline_user_args(): return
	for location: Array in [["02-peninsula",Vector2(-164,1105),.59],["03-strait",Vector2(95,1641),3.4],
			["04-royal",CAPITAL,25.],["05-han","JPN-000698",18.],["06-dongnae","JPN-000756",21.],
			["07-jeju","JPN-000740",12.],["08-north",Vector2(-39,670),4.4],["09-silla","JPN-000741",26.],
			["10-ulleung","JPN-000771",25.],["11-delta","JPN-000700",17.],["12-mountain","JPN-000789",23.]]:
		var target: Vector2 = map.data.centers[location[1]] if location[1] is String else location[1]
		map._fitted = false
		map.zoom = minf(map.maximum_zoom,location[2])
		map.offset = map.visible_map_rect().get_center()-target*map.zoom
		map._apply_camera()
		await settle()
		await capture(location[0])
	map.set_borders_only(false)
	check(map.carts.multimesh != null and map.carts._route_provinces.size()==map.carts.multimesh.instance_count,"Korean wagon routes")
	var river := "JPN-000698"
	check(map.waterworks.has_site(river),"Han dam site")
	map.waterworks.preview(river)
	map.show_waterworks(river)
	await settle()
	await capture("13-irrigation")
	map.waterworks.preview("")
	map.focus_province("JPN-000756",13.)
	await settle()
	await capture("14-port")
	map.focus_province("JPN-000665",13.)
	await settle()
	check(map.get_province_at_screen(map.world_to_screen(map.data.centers["JPN-000665"]))=="JPN-000665","Ryukyu pick")
	map.focus_province("JPN-000632",13.)
	await settle()
	check(map.get_province_at_screen(map.world_to_screen(map.data.centers["JPN-000632"]))=="JPN-000632","Japan pick")
	if output.is_empty(): return
	# Pre-expansion saves store the original campaign.json path. Make sure
	# the real Continue flow resolves it to the correct historical chart.
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(entry.ryukyu_map)
	rules.map_path = entry.korea_map
	rules.country = "JCHZ"
	rules.japan_events_json = FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	rules.seed = 235
	if not check(Native.invoke("start",rules).get("ok",false),"Legacy fixture"):return
	var path := output.path_join("legacy.json")
	var fixture := FileAccess.open(path,FileAccess.WRITE)
	fixture.store_string(Native.invoke_raw("save"))
	fixture.close()
	app._load_saved(path)
	await settle()
	check(app.state.get("player_tag")=="JCHZ" and app.world_map.data.provinces.size()==696 and app.world_map._korea==null and app.world_map._terra_incognita==null,"Legacy chart via actual load flow")
	check(app.scenarios.any(func(item):return item.id=="japan_1400" and item.map==entry.map),"Continue does not mutate setup")
