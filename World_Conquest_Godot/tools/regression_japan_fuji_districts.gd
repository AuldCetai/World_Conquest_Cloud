extends SceneTree
## Exercise both sides of Mt Fuji at full build-out, with all quarter templates.
const Districts = preload("res://map/building_district_layer.gd")
const MapData = preload("res://map/map_data.gd")
const FOLDER := "res://data/scenarios/japan_1400/"
const SCALE := Vector2(1.,1.24)
var checks := 0
var failures := 0
var nearest := INF

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		if failures < 10: printerr("FAIL ",label)
		failures += 1

func plot(point: Vector2, width: float, site: Array) -> void:
	# Circumscribe the full quad, including any rotation of the roof.
	var margin := width * sqrt(.5)
	var distance := ((point - Districts.FUJI) * SCALE).length() - margin * SCALE.y
	nearest = minf(nearest,distance)
	check(distance >= 10., "snow clearance at "+str(point))
	check(point.distance_to(Vector2(site[2],site[3])) + margin <= site[4] + .001,
			"existing terrain reservation at "+str(point))

func run() -> void:
	var data := MapData.new()
	if not data.load_files(FOLDER+"map.json",FOLDER+"polygons.json",false):
		quit(1)
		return
	var layer := Districts.new()
	root.add_child(layer)
	layer.configure(data)
	var sites: Dictionary = data._read_json(FOLDER+"building_districts.json")
	var near := {}
	var levels := {"Academy":1}
	for kind: String in layer._kinds + Districts.QuarterAtlas.TYPES: levels[kind] = 20
	for id: String in sites:
		var site: Array = sites[id]
		var town := Vector2(site[0],site[1])
		var center := Vector2(site[2],site[3])
		check(town.distance_to(Districts.FUJI) > 17.,id+" town core clears summit")
		if center.distance_to(Districts.FUJI) < site[4] + 10.:
			near[id] = levels
			data.visibility[id] = 2
	check(near.size()==2 and near.has("JPN-000405") and near.has("JPN-000663"),"both slopes covered")
	layer.apply_snapshot({"settlement_buildings":near},true)
	var layouts: Array = layer._layouts
	for layout: Dictionary in layouts:
		layer._layouts = [layout]
		var orientations := {}
		for seed_value in range(1,65):
			layer.apply_snapshot({"settlement_buildings":near,"settlement_layout_seed":seed_value},false)
			for id: String in near:
				var site: Array = sites[id]
				var town := Vector2(site[0],site[1])
				var plan := layer._plan(id)
				check(not plan.is_empty(),id+" generated a plan")
				if plan.is_empty(): continue
				var lane: PackedVector2Array = plan.lanes[0]
				var side := signf((Vector2(site[2],site[3])-town).cross(lane[-1]-town))
				var key := id+str(side)
				if orientations.has(key): continue
				orientations[key] = true
				check(lane[0].distance_to(town)<.0003,id+" road terminal")
				check(layer.placements[id].size()==56,id+" full expansion capacity")
				for street: PackedVector2Array in plan.lanes:
					for i in range(1,street.size()):
						var a := (street[i-1]-Districts.FUJI)*SCALE
						var b := (street[i]-Districts.FUJI)*SCALE
						var closest := Geometry2D.get_closest_point_to_segment(Vector2.ZERO,a,b)
						check(closest.length() >= 10.+plan.radius*.014*SCALE.y,id+" local lane")
				for i in plan.points.size():
					plot(plan.points[i],plan.widths[i],site)
					for cottage: Dictionary in plan.cottages[i]: plot(cottage.point,cottage.width,site)
			if orientations.size()==2*near.size(): break
		check(orientations.size()==2*near.size(),"both mirrors of each layout")
	print("Mt Fuji districts: ",checks," checks, ",failures," failures, ",layouts.size(),
			" layouts, nearest building bound ",nearest)
	quit(1 if failures else 0)
