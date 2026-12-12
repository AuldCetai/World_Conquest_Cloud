extends SceneTree
# Test the retained coastal mesh against real shore orientations without a
# campaign, native DLL or user save. Optional --capture writes Kobe previews.
const Harbor := preload("res://map/japan_harbor_layer.gd")
const KOBE := "JPN-000391"
const INLAND := "JPN-000632"
var errors := PackedStringArray()
var checks := 0

class Coast:
	var scenario := {"id":"japan_1400"}
	var visibility := {}
	var provinces := {}
	func _read_json(path: String) -> Dictionary:
		return JSON.parse_string(FileAccess.get_file_as_string(path))

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, why: String) -> void:
	checks += 1
	if not ok:
		errors.append(why)
		printerr(why)

func _capture(level: int, stage := 0) -> void:
	if DisplayServer.get_name()=="headless" or not "--capture" in OS.get_cmdline_user_args():
		return
	await process_frame
	await RenderingServer.frame_post_draw
	var shot := root.get_texture().get_image()
	var names := ["island","outpost","port","town"]
	check(shot.save_png("user://Kobe-%s-%02d.png"%[names[stage],level])==OK,"Save preview")

func _run() -> void:
	var coast := Coast.new()
	var site := {}
	for row: Dictionary in coast._read_json(Harbor.DATA).harbors:
		coast.provinces[row.province] = true
		coast.visibility[row.province] = 2
		if row.province == KOBE:
			site = row
	coast.provinces[INLAND] = true
	coast.visibility[INLAND] = 2
	if site.is_empty():
		printerr("No site at Kobe")
		quit(1)
		return
	root.content_scale_size = Vector2i(640,420)
	root.size = root.content_scale_size
	var sea := ColorRect.new()
	sea.color = Color("#386771")
	sea.size = Vector2(root.size)
	root.add_child(sea)
	var shore := ColorRect.new()
	shore.color = Color("#849460")
	shore.size = Vector2(900,200)
	shore.rotation = site.angle
	shore.position = Vector2(320,120) - Vector2(450,200).rotated(site.angle)
	root.add_child(shore)
	var layer := Harbor.new()
	root.add_child(layer)
	layer.configure(coast)
	layer.set_zoom(16)
	var facing := Transform2D(0.,Vector2(site.point[0],site.point[1]))
	layer.transform = Transform2D(0.,Vector2.ONE*55.,0.,Vector2(320,120))*facing.affine_inverse()
	var island := {"Artificial Island":1}
	var town := {"Artificial Island":1,"Dutch Settlement":1}
	layer.apply_snapshot({"player_tag":"JASH","building_projects":{KOBE:island},"settlement_buildings":{INLAND:island}})
	check(not layer.visible and layer.islands.is_empty(),"No project or inland island")
	layer.apply_snapshot({"settlement_buildings":{KOBE:island}})
	check(layer.visible and layer.levels.is_empty() and layer.islands=={KOBE:1},"Island independent of harbor")
	check(layer._plans[KOBE].island and layer._batch.mesh!=null,"Island mesh present")
	await _capture(0)
	var count := layer.mesh_builds
	layer.set_map_mode("Trade")
	check(not layer.visible,"Hidden in trade view")
	layer.set_map_mode("Terrain")
	layer.set_zoom(1.)
	check(not layer.visible,"Hidden at overview zoom")
	layer.set_zoom(16.)
	layer.apply_snapshot({"day":2})
	layer.apply_snapshot({"settlement_buildings":{KOBE:island,INLAND:{"Farm":1}}})
	check(layer.visible and layer.mesh_builds==count and layer.plan_builds==1,"No rebuild for camera, day, unrelated farm")
	layer.apply_snapshot({"settlement_buildings":{KOBE:town}})
	check(layer.settlements.get(KOBE)==1 and layer._plans[KOBE].stage==1 and layer.levels.is_empty(),"Arrival without harbor")
	check(layer._plans[KOBE].board==Transform2D.IDENTITY and layer.mesh_builds==count+1,"Sign replaced on arrival")
	layer.apply_snapshot({"day":3})
	layer.apply_snapshot({"settlement_buildings":{KOBE:town,INLAND:{"Farm":1}}})
	check(layer.mesh_builds==count+1 and layer.plan_builds==2,"Town mesh retained between updates")
	layer.apply_snapshot({"settlement_buildings":{KOBE:island}})
	check(layer.settlements.is_empty() and layer._plans[KOBE].board!=Transform2D.IDENTITY,"Restore pre-arrival sign")
	for level in range(11):
		layer.apply_snapshot({"settlement_buildings":{KOBE:{"Harbor":level,"Artificial Island":1}}})
		check(layer.levels.get(KOBE,0)==level and layer.islands.has(KOBE),"Combined harbor level %d"%level)
		if level in [1,5,10]:
			await _capture(level)
		var previous := 0
		for stage in range(1,4):
			var buildings := {"Harbor":level,"Artificial Island":1,"Dutch Settlement":stage}
			layer.apply_snapshot({"settlement_buildings":{KOBE:buildings}})
			check(layer.levels.get(KOBE,0)==level and layer.settlements.get(KOBE)==stage,
				"Harbor %d with Dutch stage %d"%[level,stage])
			var current: int = layer._plans[KOBE].vertices.size()
			check(previous<current and layer._plans[KOBE].stage==stage,"Town grows at each investment")
			previous = current
			if level in [0,1,5,10]:
				await _capture(level,stage)
	layer.apply_snapshot({"settlement_buildings":{KOBE:{"Harbor":10}}})
	check(layer.visible and not layer._plans[KOBE].island and layer.islands.is_empty() and layer.settlements.is_empty(),"Demolition preserves harbor")
	layer.apply_snapshot({"settlement_buildings":{KOBE:{"Dutch Settlement":1}}})
	check(not layer.visible and layer.settlements.is_empty(),"Never render town without its island")
	layer.apply_snapshot({"settlement_buildings":{KOBE:town}})
	coast.visibility[KOBE]=1
	layer.apply_snapshot({},true)
	check(not layer.visible and layer._plans.is_empty() and layer.settlements.is_empty() and layer._batch.mesh==null,"Fog removes old mesh")
	coast.visibility[KOBE]=2
	layer.apply_snapshot({},true)
	check(layer.visible and layer.islands.has(KOBE) and layer.settlements.has(KOBE),"Town visible again")
	layer.apply_snapshot({"player_tag":"other"})
	check(not layer.visible and layer.islands.is_empty() and layer.settlements.is_empty(),"No observer leakage")
	var all_sites := {}
	for row: Dictionary in layer.records:
		all_sites[row.province] = {"Harbor":10,"Artificial Island":1}
	layer.apply_snapshot({"settlement_buildings":all_sites})
	check(layer._plans.size()==coast.provinces.size()-1,"Plan per coastal province")
	count = layer.plan_builds
	all_sites = all_sites.duplicate()
	all_sites[KOBE] = town
	layer.apply_snapshot({"settlement_buildings":all_sites})
	check(layer.settlements.size()==1 and layer.plan_builds==count+1,"Only changed island switches to town")
	for stage in [2,3,1]:
		all_sites = all_sites.duplicate()
		all_sites[KOBE] = {"Artificial Island":1,"Dutch Settlement":stage}
		count = layer.plan_builds
		layer.apply_snapshot({"settlement_buildings":all_sites})
		check(layer._plans[KOBE].stage==stage and layer.plan_builds==count+1,"Rebuild only the changed Dutch stage")
	var total := 0
	for row: Dictionary in layer.records:
		var plan: Dictionary = layer._plans[row.province]
		var vertices: PackedVector2Array = plan.vertices
		var valid: bool = vertices.size()>0 and plan.uv.size()==vertices.size() and plan.colors.size()==vertices.size() and plan.base==total
		for i in plan.indices:
			if i<total or i>=total+vertices.size():
				valid = false
				break
		check(valid,"Valid mesh arrays and index offsets in "+str(row.province))
		total += vertices.size()
	# Removing one plan must shift its neighbors' indices without rebuilding them.
	count = layer.plan_builds
	all_sites = all_sites.duplicate()
	all_sites.erase(layer.records[0].province)
	layer.apply_snapshot({"settlement_buildings":all_sites})
	check(layer.plan_builds==count and layer._plans[layer.records[1].province].base==0,"Reuse unaffected plans")
	# Check the actual offshore footprint in the baker's local coordinates.
	# The road and bridge spans run inland and have separate clearances.
	for row: Dictionary in layer.records:
		var offshore := row.duplicate()
		offshore.connector = []
		offshore.spans = []
		var local := Transform2D(row.angle,Vector2.ONE*float(row.scale),0.,Vector2(row.point[0],row.point[1])).affine_inverse()
		for level in [0,10]:
			for stage in 4:
				var plan: Dictionary = layer._plan(offshore,level,true,stage)
				var points: PackedVector2Array = local * plan.vertices
				var inside := true
				var crossing := false
				for p in points:
					if not p.is_finite() or p.y > 4.90 or absf(p.x)>3.35:
						inside = false
						break
					if absf(p.x)<.45 and p.y>.45 and p.y<.85:
						crossing = true
				var where := "%s, Harbor %d, stage %d"%[row.province,level,stage]
				check(inside,"Model fits surveyed basin "+where)
				check(crossing,"Bridge across water "+where)
				if stage>0:
					check(plan.board==Transform2D.IDENTITY,"Sign removed from founded town "+where)
				else:
					var board: Transform2D = local * plan.board
					var extent := absf(board.x.y)*1.99+absf(board.y.y)*.95
					check(absf(board.origin.x)<.002 and board.origin.y-extent>1.0 and board.origin.y+extent<4.55,
						"Centered board clear of the bridge approach "+where)
	coast.scenario = {"id":"world_1400"}
	layer.configure(coast)
	layer.apply_snapshot({"settlement_buildings":{KOBE:island}})
	check(not layer.visible and not layer.active and layer.islands.is_empty(),"Japan only")
	print("Japan island map: %d checks, %d failures"%[checks,errors.size()])
	quit(0 if errors.is_empty() else 1)
