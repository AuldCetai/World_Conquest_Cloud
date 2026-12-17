extends "res://tools/regression_ryukyu.gd"
## Disposable, in-engine observation of shipping lanes and land caravans.
var map
var traffic
var chart: Image

func focus_at(p: Vector2, scale: float) -> void:
	map._fitted = false
	map.zoom = minf(map.maximum_zoom,scale)
	map.offset = map.size*.5-p*map.zoom
	map._apply_camera()

func target(row: int, progress: float) -> Vector2:
	# Solve for the time at which a real ship reaches the selected bend.
	var index := 0
	var vessels: MultiMesh = traffic.fleet.multimesh
	while index<vessels.instance_count and roundi(vessels.get_instance_custom_data(index).r)!=row: index+=1
	var spec := vessels.get_instance_custom_data(index)
	var seconds := fposmod(progress-spec.g,1.)*3600./spec.a
	for i in 4:
		seconds = fposmod(progress-spec.g,1.)*3600./spec.a-.3312*sin(TAU*(231.*seconds/3600.+spec.g))
	traffic.set_preview_clock(seconds)
	var point := chart.get_pixel(roundi(progress*(chart.get_width()-1)),row)
	return Vector2(point.r,point.g)

func run() -> void:
	root.content_scale_size = Vector2i(1440,900)
	root.size = root.content_scale_size
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	await process_frame
	map.show_preview = false
	for row: Dictionary in Native.read_json("res://data/scenarios/index.json").scenarios:
		if row.id == "japan_1400": entry = row
	if not check(map.load_scenario(entry.map,entry.polygons),"Load map"):
		quit(1)
		return
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(entry.map)
	rules.country = "JJOS"
	rules.seed = 235
	rules.default_reveal_map = true
	var scene := Native.invoke("start",rules)
	if not check(scene.get("ok",false),"Native Korea"):
		quit(1)
		return
	map.apply_state(scene)
	map.set_display_options({"show_country_names":false,"show_locations":true,"show_armies":false,"show_capitals":false})
	map.set_weather_enabled(false)
	map.set_closeup(true)
	map.set_borders_only(true)
	traffic = map._merchant_seas
	if not check(traffic!=null and traffic.visible and traffic.fleet!=null,"Shipping enabled"):
		quit(1)
		return
	chart = traffic.fleet.material.get_shader_parameter("tracks").get_image()
	var voyages: MultiMesh = traffic.fleet.multimesh
	check(traffic.routes.size()==31 and traffic.open_routes==31,"All surveyed voyages operating on day one")
	check(traffic.get_index()<map.fog_layer.get_index() and map._terra_incognita.get_index()>traffic.get_index(),"Fog order")
	check(chart.get_height()==traffic.routes.size()*2,"Two tracks per route")
	print(traffic.open_routes," commercial routes, ",voyages.instance_count," hulls, ",traffic.seas.size()-1," sea cells")
	for r in chart.get_height():
		var origin := chart.get_pixel(0,r)
		check(origin.b<.01 and chart.get_pixel(chart.get_width()-1,r).b<.01,"Fade at chart ends")
		check(chart.get_pixel(chart.get_width()/2,r).b>.9,"Visible mid-lane")
	for pair: Array in [["00-ocean",Vector2(812,1634),.27],["01-strait",Vector2(172,1706),2.65],["02-ryukyu",Vector2(-196,2830),2.15],["03-yellow-sea",Vector2(-684,1513),1.1]]:
		focus_at(pair[1],pair[2])
		await settle()
		await capture(pair[0])
	for setup: Array in [["04-joseon",2,.19],["05-japan",0,.10],["06-ryukyu",8,.13],["07-junk",50,.11],["08-china",50,.88]]:
		var at := target(setup[1],setup[2])
		focus_at(at,22. if setup[0]!="08-china" else 6.)
		await settle()
		await capture(setup[0])
	for village: Array in [["09-hwasun",Vector2(-258,1599)],["10-hanyang",Vector2(-256,1225)],["11-royal",Vector2(-328,1165)],["12-pyongyang",Vector2(-466,1004)]]:
		focus_at(village[1],24.)
		await settle()
		await capture(village[0])
	var korea: Dictionary = map.data.modules[1]
	var members := 0
	for pair: Array in map.carts._route_provinces:
		if pair.size()!=2 or not korea.towns.has(pair[0]): continue
		members+=1
		check(korea.march_routes.has(pair[0]+"|"+pair[1]) and not map.data.provinces[pair[0]].get("ferry_neighbors",{}).has(pair[1]),"Caravan uses a dry road")
	check(map.carts.multimesh.instance_count==map.carts._route_provinces.size() and members>=korea.land_traffic.provinces.size()*2 and members>0,"Caravan members")
	print(korea.land_traffic.provinces.size()," Korean caravan paths, ",members," members")
	check(map._groves.visible and map._groves.get_child_count()>0,"Grove streaming")
	map.set_map_mode("Markets")
	focus_at(Vector2(185,1680),2.1)
	await settle()
	await capture("13-markets")
	focus_at(Vector2(812,1634),.27)
	await settle()
	await capture("14-maritime-chart")
	for mode in ["Terrain","Trade goods","Political","Provinces","Religion"]:
		map.set_map_mode(mode)
		check(traffic.fleet.multimesh==voyages and traffic.visible,"Retained fleet for "+mode)
	map.set_closeup(false)
	check(not traffic.fleet.visible and not map._groves.visible,"Classic view hides detail")
	map.set_closeup(true)
	var current: Dictionary = map.harbor_layer.levels.duplicate()
	current.erase("JPN-000756")
	traffic.refresh(map.data,current,false)
	check(traffic.open_routes<31 and traffic._status.get_pixel(0,1).r==0.,"Dock closure")
	var sid: String = traffic.seas[1]
	map.data.visibility[sid] = 0
	traffic.refresh(map.data,map.harbor_layer.levels,true)
	check(traffic._status.get_pixel(1,0).r==0. and traffic._status.get_pixel(0,0).r==0.,"Hidden water and external routes")
	map.data.visibility[sid] = 2
	traffic.refresh(map.data,map.harbor_layer.levels,true)
	check(traffic.open_routes==31 and traffic._status.get_pixel(1,0).r==1.,"Reopen after sight change")
	map.queue_free()
	await process_frame
	print("Merchant seas ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
