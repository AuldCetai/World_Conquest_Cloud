extends SceneTree
## After importing assets, run with a disposable profile:
## Godot --headless --script res://tools/regression_region_compatibility.gd -- --smoke --qa-output=<absolute temporary directory>
## For a cross-build test run this script in a disposable v258 project with
## --write-v258 first. Pass the printed --v258-save=... to the current build.
## Exercise the same Main and WorldMap instances throughout, including their caches.
const Native = preload("res://ui/native_campaign.gd")
const HOME := "JPN-000632"
const SEAT := "JPN-000665"
const ORIGINAL := Rect2(0,0,3000,2400)
var app
var output := ""
var faults := 0
var checks := 0
var index_entry: Dictionary
var original_layers: Dictionary
var snapshots := {}
var baseline_path := ""

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=").simplify_path()
		if arg.begins_with("--v258-save="): baseline_path = arg.trim_prefix("--v258-save=")
	if "--smoke" not in OS.get_cmdline_user_args() or not output.is_absolute_path():
		printerr("Require --smoke --qa-output=<absolute temporary directory>")
		quit(2)
		return
	output = output.path_join("save-switch-%s" % OS.get_process_id())
	if "--write-v258" in OS.get_cmdline_user_args():
		write_baseline.call_deferred()
	else:
		run.call_deferred()

func write_baseline() -> void:
	const CHART := "res://data/scenarios/japan_1400/map.json"
	var manifest := Native.read_json("res://BASELINE_V258.json")
	check(FileAccess.get_sha256("res://bin/world_conquest.dll") == manifest.native_dll_sha256,"Original v258 DLL")
	check(FileAccess.get_sha256(CHART) == manifest.scenario_sha256.japan_1400["map.json"],"Original v258 map")
	if faults == 0:
		var payload := Native.rules()
		payload.map_path = CHART
		payload.map_json = FileAccess.get_file_as_string(CHART)
		payload.japan_events_json = FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
		payload.country = "JASH"
		payload.seed = 235
		if check(Native.invoke("start",payload).get("ok",false),"v258 start"):
			var files = preload("res://ui/campaign_files.gd").new()
			files.folder = output
			var path := output.path_join("v258.wcport")
			if check(files.write(path,Native.invoke_raw("save")) == OK,"v258 save"):
				print("--v258-save=",path)
	quit(1 if faults else 0)

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		faults += 1
		printerr("FAIL ",label)
	return ok

func settle() -> void:
	for frame in 3: await process_frame

func save_fixture(filename: String, raw: String) -> String:
	var path := output.path_join(filename + ".wcport")
	if not check(app._files.write(path,raw) == OK,"Write " + filename): return ""
	check(FileAccess.get_file_as_string(path) == raw,"Preserve native save bytes " + filename)
	return path

func inspect_map(expanded: bool, label: String) -> void:
	app._pause_clock()
	await settle()
	var map = app.world_map
	var data = map.data
	var tag := "JCHZ" if expanded else "JASH"
	var count := 8067 if expanded else 663
	var chart := "campaign_frontier.json" if expanded else "map.json"
	var state: Dictionary = Native.invoke("save").state
	check(app.current_scenario.map.get_file() == chart and app.scenarios[0].map == index_entry.map,label + " chart and untouched index")
	check(app.state.player_tag == tag and state.player_tag == tag,label + " player")
	check(data.provinces.size() == count and data.province_ids.size() == count and state.provinces.size() == count,label + " locations")
	check(data.map_size == ORIGINAL.size and (data.world_rect != ORIGINAL) == expanded,label + " camera bounds and base extent")
	check(data.modules.size() == (4 if expanded else 0) and data.centers.has(SEAT) == expanded and data.centers.has("JPN-000697") == expanded and data.centers.has("JPN-000992")==expanded,label + " geometry")
	check(data.visibility.has(SEAT) == expanded and state.countries.has("JCHZ") == expanded,label + " visibility and countries")
	check(map.harbor_layer.levels.has(SEAT) == expanded,label + " visible port")
	var fishing = map.harbor_layer._fishing
	check((is_instance_valid(fishing) and fishing.spots.has(SEAT)) == expanded,label + " fishing tracks")
	if expanded and check(data.centers.has(SEAT) and state.provinces.has(SEAT),label + " Urasoe"):
		var seat: Dictionary = state.provinces[SEAT]
		var port := int(seat.buildings.get("Harbor",0))
		check(data.world_rect.has_point(data.centers[SEAT]) and data.pick(data.centers[SEAT]) == SEAT,label + " Urasoe geometry")
		check(seat.owner == tag and seat.controller == tag and int(data.visibility.get(SEAT,0)) == 2,label + " capital control and sight")
		check(port >= 3 and port == int(map.harbor_layer.levels.get(SEAT,0)),label + " port level")
	var territory := {}
	for id: String in state.provinces:
		var province: Dictionary = state.provinces[id]
		territory[id] = [province.get("owner"),province.get("controller"),province.get("buildings",{}).get("Harbor",0)]
	var snapshot := [territory,data.visibility.duplicate(),map.harbor_layer.levels.duplicate()]
	if not snapshots.has(tag): snapshots[tag] = snapshot
	check(snapshot == snapshots[tag],label + " unchanged territory, sight and ports")
	map.set_map_mode("Political")
	map.focus_province(HOME,1.5)
	await settle()
	var roads = map.road_layer
	var ground = map.background_layer
	var terrain = map.landscape_layer
	var stats: Dictionary = roads.debug_stats()
	check(ground.landscape != null and ground.landscape == terrain.base_texture and ground.data == data,label + " home terrain binding")
	check(terrain.data == data and terrain.active and terrain.river_count > 0 and terrain.river_mesh_builds == 1,label + " home river mesh")
	check(ground.atlas_weight > 0.99 and is_instance_valid(roads._atlas) and roads._atlas.visible,label + " atlas terrain and roads")
	check(roads.active and stats.data_loads == 1 and stats.draw_calls == 2 and stats.triangles > 0,label + " road meshes")
	check(roads._road_state.indices.has(SEAT) == expanded,label + " road visibility index")
	map.focus_province(HOME,12.0)
	await settle()
	check(roads.visible and is_instance_valid(roads._atlas) and not roads._atlas.visible and ground.atlas_weight == 0.0,label + " home detailed view")
	var home := [stats.source_sha256,data.centers[HOME],terrain.river_count,terrain.river_triangles,terrain.texture_loads]
	var layers := {"home":home,"triangles":stats.triangles,"ports":map.harbor_layer.records.size()}
	if original_layers.is_empty(): original_layers = layers
	check(layers.home == original_layers.home,label + " original terrain and road source")
	check(layers.ports == original_layers.ports + (22+107+291+465 if expanded else 0),label + " harbor count")
	check(layers.triangles > original_layers.triangles if expanded else layers.triangles == original_layers.triangles,label + " regional road triangles")
	print(label," locations=",data.provinces.size()," road triangles=",stats.triangles," ports=",layers.ports," faults=",faults)

func restore(path: String, expanded: bool, label: String) -> void:
	var generation: int = app._campaign_generation
	app._load_saved(path)
	if not check(app._campaign_generation == generation + 1 and app._files.recent() == path,label + " through Main._load_saved"): return
	await inspect_map(expanded,label)

func exercise() -> void:
	index_entry = app.scenarios[0].duplicate(true)
	if not check(index_entry.id == "japan_1400" and index_entry.map.get_file() == "campaign_frontier.json" and index_entry.ming_map.get_file()=="campaign_ming.json" and index_entry.korea_map.get_file()=="campaign.json" and index_entry.legacy_map.get_file() == "map.json","Japan index"): return
	var original := index_entry.duplicate(true)
	original.map = original.legacy_map
	original.locations = 663
	if not check(app.start_campaign(original,"JASH"),"Original Japan start"): return
	await inspect_map(false,"Original start")
	var raw := Native.invoke_raw("save")
	if not baseline_path.is_empty():
		if not check(FileAccess.file_exists(baseline_path),"v258 save input"): return
		raw = FileAccess.get_file_as_string(baseline_path)
		print("Original v258 save SHA256=",FileAccess.get_sha256(baseline_path))
	var legacy := save_fixture("legacy-map",raw)
	# Change only this field. Encoding the whole state in Godot would round 64-bit RNG values.
	var blank := raw.replace('"map_path":' + JSON.stringify(original.map),'"map_path":""')
	if not check(raw != blank and not JSON.parse_string(blank).state.has("region_modules"),"Legacy fixture without module metadata"): return
	await restore(legacy,false,"Legacy explicit path")
	await restore(save_fixture("legacy-empty",blank),false,"Legacy empty path")
	if not check(app.start_campaign(app.scenarios[0],"JCHZ"),"Index Japan start"): return
	await inspect_map(true,"Extended start")
	var current := save_fixture("campaign",Native.invoke_raw("save"))
	var ming := index_entry.duplicate()
	ming.map = ming.ming_map
	ming.locations = 6062
	if not check(app.start_campaign(ming,"JMNG"),"Ming standalone chart"): return
	var earlier := Native.invoke_raw("save")
	for suffix: String in ["explicit","inferred"]:
		var save_text := earlier if suffix=="explicit" else earlier.replace('"map_path":' + JSON.stringify(ming.map),'"map_path":""')
		app._load_saved(save_fixture("ming-"+suffix,save_text))
		await settle()
		check(app.state.player_tag == "JMNG" and app.world_map.data.provinces.size()==6062 and app.world_map._frontier_relief==null and app.world_map._ming_relief!=null,"Ming restore "+suffix)
	var korean := index_entry.duplicate()
	korean.map = korean.korea_map
	korean.locations = 991
	if not check(app.start_campaign(korean,"JJOS"),"Korea standalone chart"): return
	var saved := save_fixture("korea",Native.invoke_raw("save"))
	app._load_saved(saved)
	await settle()
	check(app.state.player_tag == "JJOS" and app.world_map.data.provinces.size()==991 and app.world_map._ming_relief==null and app.world_map._korea!=null, "Korea continues without Ming expansion")
	await restore(legacy,false,"Return to legacy")
	await restore(current,true,"Extended restore")
	await restore(legacy,false,"Final legacy restore")

func run() -> void:
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._files.folder = output
	await settle()
	await exercise()
	app.queue_free()
	await settle()
	print("Region compatibility checks=",checks," faults=",faults)
	quit(1 if faults else 0)
