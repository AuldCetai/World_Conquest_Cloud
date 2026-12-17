extends SceneTree
## No campaign or file writes. Check both direct and multi-leg routes, retained
## road batches, manual paving, local picking and legacy geometry isolation.
const Data = preload("res://map/map_data.gd")
const Roads = preload("res://map/intercity_roads_layer.gd")
const Marches = preload("res://map/japan_march_routes.gd")
const JAPAN := "res://data/scenarios/japan_1400/"
var checks := 0
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok

func run() -> void:
	var data := Data.new()
	if not check(data.load_files(JAPAN+"campaign.json", JAPAN+"polygons.json", false) and not data.modules.is_empty(), "Combined Japan geometry"):
		quit(1)
		return
	var roads := Roads.new()
	root.add_child(roads)
	var marches := Marches.new()
	marches.configure(data)
	roads.configure(data)
	roads.set_zoom(14.)
	var region: Dictionary = data.modules[0]
	var strips: Dictionary = region.get("road_paths", {})
	var routes: Dictionary = region.get("march_routes", {})
	check(not strips.is_empty() and strips.size() == region.harbors.size(), "All ports have dry roads")
	var visible := {}
	var upgrades := {}
	for id: String in strips:
		data.visibility[id] = 2
		visible[id] = 1
		upgrades[id] = 2
		for target: String in data.provinces[id].neighbors:
			if not data.is_water(target):
				var key := id+"|"+target if id < target else target+"|"+id
				check(routes.has(key), "Adjacent town pair "+key)
	for key: String in routes:
		var a := key.get_slice("|", 0)
		var b := key.get_slice("|", 1)
		var ab := marches.between(a,b)
		var ba := marches.between(b,a)
		ba.reverse()
		check(ab.size() == routes[key].size() and ab == ba, "Reversible "+key)
		if a in strips: check(ab[0].distance_to(data.centers[a]) < .001, "Town "+a)
		if b in strips: check(ab[-1].distance_to(data.centers[b]) < .001, "Town "+b)
	check(marches.between("JPN-000602","JPN-000666").size() > 2, "Mainland landing to Nanzan")
	roads.apply_snapshot({"settlement_development":visible,"road_upgrades":upgrades}, true)
	for id: String in strips:
		check(roads.is_paved(id) and roads.upgrade_level(id) == 2, "Manual paving "+id)
		for strip: Array in strips[id]:
			var mid: Array = strip[strip.size()/2]
			check(roads.road_at(Vector2(mid[0],mid[1]),.01) == id, "Pick "+id)
	data.visibility.clear()
	roads.apply_snapshot({}, true)
	for id: String in strips:
		check(not roads.is_paved(id) and roads.road_at(data.centers[id],.01).is_empty(), "No hidden roads "+id)
	check(roads.mesh_builds == 1 and roads.get_child_count() == 2, "Two retained batches")
	var legacy := Data.new()
	if check(legacy.load_files(JAPAN+"map.json", JAPAN+"polygons.json", false), "Legacy Japan"):
		var count := roads.vertex_count
		marches.configure(legacy)
		roads.configure(legacy)
		check(roads.active and roads.vertex_count < count, "Legacy mesh excludes new roads")
		check(marches.between("JPN-000602","JPN-000666").is_empty(), "Legacy route isolation")
	print("Ryukyu roads ", routes.size(), " routes, ", checks, " checks, ", failures," failures")
	quit(1 if failures else 0)
