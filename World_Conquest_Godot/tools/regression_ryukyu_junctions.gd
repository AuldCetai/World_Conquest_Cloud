extends "res://tools/regression_ryukyu_scenery.gd"
## Run with -- --smoke --ryukyu and an optional --qa-output=ABSOLUTE_DIRECTORY.
## Stress the visible island network independently of campaign build costs.

func point(xy: Array) -> Vector2:
	return Vector2(xy[0], xy[1])

func run() -> void:
	await open()
	if not is_instance_valid(bar): return
	bar.hide()
	map.set_display_options({"show_borders":false,"show_country_names":false,"show_armies":false})
	var pack: Dictionary = map.data.modules.filter(func(m): return m.id=="ryukyu")[0]
	var geometry: Dictionary = pack.road_mesh
	check(FileAccess.get_sha256(geometry.path) == geometry.sha256, "Clipped road surfaces installed")
	check(pack.towns.size() == 22,"All towns surveyed")
	await capture("Nago",Vector2(-82.,2864.),24.)
	await capture("Urasoe",Vector2(-130.,2916.),24.)
	await capture("Amami",map.data.centers["JPN-000668"],24.)
	await capture("Iriomote",map.data.centers["JPN-000684"],24.)
	var levels := {}
	var manual := {}
	var limits := {}
	for id: String in pack.towns:
		var plan: Dictionary = pack.towns[id]
		var at: Vector2 = map.data.centers[id]
		check(map.overlay_layer.army_location(id).distance_to(map.world_to_screen(at))<.01,id+" army remains at hub")
		check(map.road_layer.road_at(point(plan.spur[0]),.002) == id,id+" town path starts on public road")
		check(map.road_layer.road_at(point(plan.district),.002) == id,id+" district starts on public road")
		levels[id] = {"Harbor":10,"Smithy":20,"Fort":20,"Farm":20,"Courthouse":20,"Academy":1}
		manual[id] = 2
		if id in pack.mines:
			levels[id].Mine = 5
			limits[id] = 5
	for castle: Dictionary in pack.scenery.sites:
		var gate := point(castle.point)+Vector2(0.,castle["size"]*.275).rotated(castle.angle)
		check(gate.distance_to(point(castle.path[0]))<.001,castle.name+" gate")
		check(map.road_layer.road_at(point(castle.path[-1]),.002)==castle.province,castle.name+" access")
	var scene := {"settlement_buildings":levels, "mine_limits":limits,"road_upgrades":manual}
	map._apply_scenery(scene,true,true,true)
	await process_frame
	for id: String in pack.towns:
		var town: Dictionary = pack.towns[id]
		var layout: Dictionary = map.building_layer._plan(id)
		var lane: PackedVector2Array = layout.lanes[0]
		check(lane.size()>1 and lane[0].distance_to(point(town.district))<.001 and lane[1].distance_to(point(town.entry))<.001,id+" first lane connected")
		check(map.road_layer.upgrade_level(id)==2,id+" road upgrade")
		check(map.harbor_layer.levels.get(id)==10,id+" full harbor")
		if id in pack.mines:
			var mine: Dictionary = pack.mines[id]
			await aim(point(mine.center),24.)
			var model: Node2D = map.mines.drawings[id]
			var gate := model.transform * Vector2(-.15,.72)
			check(gate.distance_to(point(mine.road[0]))<.001,id+" mine gate")
			check(map.road_layer.road_at(point(mine.road[-1]),.002)==id,id+" mine connects to road")
			check(not map.building_layer.placed_counts[id].has("Mine"),id+" no duplicate town mine")
	check(map.road_layer.mesh_builds==1,"Road mesh retained while upgrading")
	await capture("Imperial",Vector2(-83.,2864.),24.)
	await capture("Southern",Vector2(-131.,2927.),24.)
	await capture("Iheya",map.data.centers["JPN-000673"],24.)
	await capture("Katsuren",map.data.centers["JPN-000678"],24.)
	await capture("Kume",map.data.centers["JPN-000681"],24.)
	print("Ryukyu junctions ",checks," checks, ",faults," failures")
	quit(1 if faults else 0)
