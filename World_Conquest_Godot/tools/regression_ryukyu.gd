extends SceneTree
## Engine smoke test with disposable native worlds. No user save files.
## --script res://tools/regression_ryukyu.gd -- --smoke [--qa-output=ABSOLUTE_DIRECTORY] [--native-only]
const Native = preload("res://ui/native_campaign.gd")
const FLAGS = preload("res://ui/flag_art.gd")
const REALMS := "res://data/regions/ryukyu/realms.json"
const SEATS := {"JHOK":"JPN-000664","JCHZ":"JPN-000665","JNAZ":"JPN-000666"}
var checks := 0
var failures := 0
var output := ""
var app: Control
var entry: Dictionary
var realms: Dictionary

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):
			output = arg.trim_prefix("--qa-output=")
			if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	create_timer(120).timeout.connect(func(): printerr("Ryukyu test timeout"); quit(1))
	run.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok

func settle() -> void:
	for frame in 10: await process_frame

func capture(label: String) -> void:
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	check(image != null and image.save_png(output.path_join(label + ".png")) == OK, "Save " + label)

func simulate_month(state: Dictionary, tag: String) -> void:
	for step in 90:
		if not check(state.get("ok",false),tag+" January "+str(state.get("message",""))): return
		if int(state.day) >= 32:
			var world: Dictionary = Native.invoke("save").state
			var capital: Dictionary = world.provinces[realms[tag].capital]
			var pop: Dictionary = capital.get("jp_population",{})
			check(int(pop.get("month",0)) == 2 and int(capital.urban + capital.rural) > 0, tag+" February population update")
			check(is_finite(float(pop.get("annual_rate",NAN))) and int(pop.get("capacity",0)) > 0, tag+" growth and carrying capacity")
			print(tag," ",capital.name," population ",int(capital.urban+capital.rural)," natural ",pop.get("natural")," net migration ",int(pop.get("incoming",0)-pop.get("outgoing",0)))
			return
		if not state.get("events",[]).is_empty():
			var event: Dictionary = state.events[0]
			var option := 0
			if event.type == "jp_choice" and not event.options[0].enabled: option = 1
			state = Native.invoke("event",{"option":option})
		else:
			state = Native.invoke("advance",{"days":32-int(state.day),"compact_snapshot":true})
	check(false,tag+" January did not complete")

func campaign(tag: String) -> void:
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(entry.map)
	rules.map_path = entry.map
	rules.japan_events_json = FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	rules.default_reveal_map = true
	rules.country = tag
	rules.seed = 235
	var start := Native.invoke("start",rules)
	if not check(start.get("ok",false),tag+" start "+str(start.get("message",""))): return
	var original := Native.invoke_raw("save")
	var world: Dictionary = JSON.parse_string(original).state
	var realm: Dictionary = world.countries[tag]
	var id: String = realms[tag].capital
	if not check(realm.capital == id and world.provinces.has(id),tag+" capital"): return
	var seat: Dictionary = world.provinces[id]
	check(seat.owner == tag and seat.controller == tag and seat.habitable,tag+" inhabited seat")
	check(realm.primary_culture == "Ryukyuan" and realm.primary_religion == "Ryukyuan traditions",tag+" identity")
	var ruler: Dictionary = world.people.records[realm.household_people.ruler]
	if tag in SEATS:
		check(ruler.name == realms[tag].starting_ruler,tag+" ruler")
	else:
		check(ruler.provenance == "generated" and ruler.name != realms[tag].starting_ruler and not ruler.name.is_empty(),tag+" generated community representative")
	if "--native-only" in OS.get_cmdline_user_args():
		# Raw artwork is available before the editor has populated its texture cache.
		var flag := Image.new()
		check(flag.load_png_from_buffer(FileAccess.get_file_as_bytes(realm.flag_texture)) == OK and flag.get_size() == Vector2i(240,160),tag+" flag source")
	else:
		check(FLAGS.texture(realm.flag_texture) != null,tag+" flag")
	check(seat.y > 2400 and seat.region_pack == "ryukyu",tag+" extended map")
	check(int(seat.buildings.get("Harbor",0)) >= (3 if tag in SEATS else 2),tag+" opening port")
	var inspect := Native.invoke("inspect",{"province":id,"building_previews":true})
	check(inspect.get("harbor_goods",{}).get("fish",0) > 0 and inspect.get("harbor_net",0) > 0,tag+" productive harbor")
	var financial := Native.invoke("finance",{"compact":true})
	var market: Dictionary = financial.get("market",{})
	check(market.get("names",{}).has("naha"),tag+" Naha trade node")
	var target := ""
	if tag == "JCHZ":
		check(market.get("policies",{}).has("naha"),"Chuzan controls Naha")
		var routes: Array = market.get("candidates",{}).keys().filter(func(k): return str(k).begins_with("naha>"))
		for key: String in routes:
			var route: Dictionary = market.candidates[key]
			check(route.get("road_available",false) and route.get("road_sea_length",0)>0 and route.get("road_total_length",0)>0, "Separated paved and sea legs "+key)
		if check(not routes.is_empty(),"Outbound Naha trade route"):
			target = routes[0].get_slice(">",1)
			var result := Native.invoke("trade_policy",{"market":"naha","manual":true,"shares":{target:100}})
			check(result.get("ok",false),"Assign Naha exports to "+target+" "+str(result.get("message","")))
	rules.save_json = original if target.is_empty() else Native.invoke_raw("save")
	var loaded := Native.invoke("load",rules)
	if not check(loaded.get("ok",false),tag+" load "+str(loaded.get("message",""))): return
	var restored: Dictionary = Native.invoke("save").state
	check(restored.player_tag == tag and restored.countries[tag].capital == id,tag+" loaded player and seat")
	check(restored.provinces[id].buildings == seat.buildings and restored.provinces[id].owner == tag,tag+" loaded port")
	check(restored.people.records[restored.countries[tag].household_people.ruler].name == ruler.name,tag+" same ruler after reload")
	if not target.is_empty():
		var policy: Dictionary = restored.economy.preferences.get("naha",{})
		check(policy.get("manual",false) and policy.get("shares",{}).get(target) == 100,"Naha exports to "+target+" survive reload")
		print("Naha exports assigned to ", target)
	simulate_month(loaded,tag)
	if tag == "JHOK" or tag == "JAMA":
		# Fund a disposable copy so a price change does not mask a placement bug.
		restored.countries[tag].treasury = 5000
		rules.save_json = preload("res://tools/native_save_fixture.gd").encode(restored)
		var fixture := Native.invoke("load",rules)
		if not check(fixture.get("ok",false),"Load harbor fixture "+str(fixture.get("message",""))): return
		var dock_count := 0
		for port: String in restored.provinces:
			var site: Dictionary = restored.provinces[port]
			if site.get("owner")!=tag or not site.has("island_survey") or site.buildings.has("Harbor"): continue
			dock_count += 1
			var build := Native.invoke("build",{"province":port,"building":"Harbor"})
			check(build.get("ok",false) and int(build.get("days",0)) == 90, "Build new harbor at " + site.name + " " + str(build.get("message","")))
		check(dock_count == 2,tag+" has two initially undeveloped harbor sites")

func title_flow() -> void:
	root.content_scale_size = Vector2i(1920,1080)
	root.size = root.content_scale_size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	if not app._title_visible(): app._show_title()
	await settle()
	app._title.buttons.NewCampaign.pressed.emit()
	await settle()
	if not check(is_instance_valid(app.setup_window) and app.setup_window.visible,"New Campaign opens setup"): return
	check(app.scenario_menu.get_item_metadata(app.scenario_menu.selected).map == entry.map,"Setup uses registered Japan chart")
	app.setup_window.find_child("OtherNations",true,false).pressed.emit()
	await settle()
	if not check(is_instance_valid(app._nation_picker_dialog),"Other nations opens picker"): return
	var picker = app._nation_picker_dialog.find_child("NationSelectionMap",true,false).get_parent()
	if not check(picker.texture != null and picker.picks != null,"Japan atlas loaded"): return
	picker.find_child("Focus_ryukyu",true,false).pressed.emit()
	await settle()
	for tag: String in realms:
		var seat: Array = picker.preview.country_points[tag]
		var at: Vector2 = picker.map_rect().position + Vector2(seat[0],seat[1]) * picker.map_rect().size
		check(Rect2(Vector2.ZERO,picker.map.size).has_point(at),tag+" visible via region shortcut")
	await capture("Ryukyu-00-region")
	picker.zoom = minf(18.,picker.maximum_zoom)
	for tag: String in ["JHOK","JNAZ","JCHZ"]:
		if not check(tag in picker.country_tags and picker.preview.country_points.has(tag),tag+" picker entry"): return
		var point: Array = picker.preview.country_points[tag]
		picker.center = Vector2(point[0],point[1])
		var rect: Rect2 = picker.map_rect()
		var hit: Vector2 = rect.position + Vector2(point[0],point[1]) * rect.size
		if not check(picker.choose_at(hit) == tag,tag+" atlas hit"): return
	check(app.state.is_empty() and not picker.play.disabled,"Picker has no simulation side effects")
	await settle()
	for tag: String in SEATS:
		check(picker.atlas_labels.labels.any(func(row): return row.tag == tag),tag+" visible on island atlas")
	await capture("Ryukyu-01-picker")
	picker.play.pressed.emit()
	for frame in 1800:
		if not app.state.is_empty(): break
		await process_frame
	if not check(app.state.get("player_tag") == "JCHZ","Play as Chuzan starts campaign"): return
	app._pause_clock()
	await settle()
	var map = app.world_map
	var region: Dictionary = map.data.modules[0]
	var extra_tiles := 0
	var extra_birds := 0
	var extra_whales := 0
	for extension: Dictionary in map.data.modules:
		if extension.id == "ryukyu": continue
		extra_tiles += extension.land_tiles.tiles.size()
		extra_birds += extension.bird_flights.size()
		for pod: Array in extension.whale_pods:
			extra_whales += 2 if pod[6] else 1
	check(map.background_layer._regions.tile_count == region.land_tiles.tiles.size()+extra_tiles and region.land_tiles.tiles.size() > 0,"Every island relief texture decoded")
	for id: String in region.mines:
		check(map.mines.has_site(id),"Island quarry site " + id)
	var quay := Vector2.INF
	for site: Dictionary in map.harbor_layer.records:
		if site.province == SEATS.JCHZ:
			quay = Vector2(site.point[0],site.point[1])
			break
	check(quay.is_finite(),"Urasoe has a shoreline berth")
	for tag: String in SEATS:
		var id: String = SEATS[tag]
		var point: Vector2 = map.data.centers[id]
		map.focus_province(id,12.)
		var screen: Vector2 = map.world_to_screen(point)
		check(map.visible_map_rect().has_point(screen) and map.get_province_at_screen(screen) == id,tag+" map center hit")
		check(int(map.harbor_layer.levels.get(id,0)) >= 3,tag+" map harbor")
	map.focus_province(SEATS.JCHZ,12.)
	await settle()
	check(map.tree_layer.visible_instances > 0,"Live island tree canopy")
	if check(map._passage != null, "Japan bird layer active"):
		var crane_routes := 0
		for flight: Array in map._passage._routes:
			if flight.size() > 7 and flight[7] == "crane": crane_routes += 1
		check(crane_routes == map._passage.Cranes.FLIGHTS.size(), "Mainland crane paths")
		check(map._passage._routes.size() - crane_routes == map._passage.FLIGHTS.size() + 11 + extra_birds, "Island and home gull paths")
	check(map._whales != null and map._whales._routes.size() == map._whales.PODS.size() + 3 + 9 + extra_whales,"Whale pods and calves active")
	var coast_sites := 0
	var active_ports := 0
	for site: Dictionary in region.harbors:
		var island: String = site.province
		var center: Vector2 = map.data.centers[island]
		check(map.data.pick(center)==island,island+" town selects own province")
		coast_sites += 1
		if map.harbor_layer.levels.has(island): active_ports += 1
	check(coast_sites==22 and active_ports==18,"Available and built harbors")
	await capture("Ryukyu-02-campaign")
	app._clear_selection()
	await settle()
	map.set_borders_only(true)
	for z in [8.,12.,22.]:
		map.focus_province(SEATS.JCHZ,z)
		check(is_equal_approx(map.zoom,z),"Camera zoom "+str(z))
		if z == 8.:
			var middle: Vector2 = (map.data.centers[SEATS.JHOK] + map.data.centers[SEATS.JNAZ]) * .5
			map.offset = map.visible_map_rect().get_center() - middle * map.zoom
			map._apply_camera()
		elif quay.is_finite():
			var center: Vector2 = map.data.centers[SEATS.JCHZ]
			map.offset = map.visible_map_rect().get_center() - center.lerp(quay,.45) * map.zoom
			map._apply_camera()
			check(map.visible_map_rect().has_point(map.world_to_screen(quay)), "Urasoe port visible at "+str(z))
		await settle()
		await capture("Ryukyu-03-terrain-%02d" % int(z))
	map.set_borders_only(false)
	map.focus_province(SEATS.JCHZ,22.)
	await settle()
	await capture("Ryukyu-04-capital")
	for tag: String in ["JAMA","JMYK","JYAE"]:
		var id: String = realms[tag].capital
		map.focus_province(id,14.)
		await settle()
		check(map.get_province_at_screen(map.world_to_screen(map.data.centers[id])) == id,tag+" outer island map pick")
		await capture("Ryukyu-05-" + tag)
	map.focus_province("JPN-000667",10.)
	await settle()
	await capture("Ryukyu-06-Tokara")

func run() -> void:
	realms = Native.read_json(REALMS)
	for row: Dictionary in Native.read_json("res://data/scenarios/index.json").scenarios:
		if row.id == "japan_1400" and row.ready: entry = row
	if not check(not entry.is_empty() and realms.size() == 6,"Registered Japan and six Ryukyu polities"):
		quit(1)
		return
	for tag: String in realms: campaign(tag)
	if not "--native-only" in OS.get_cmdline_user_args():
		await title_flow()
		if is_instance_valid(app):
			app._pause_clock()
			app.queue_free()
			await process_frame
	print("Ryukyu ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
