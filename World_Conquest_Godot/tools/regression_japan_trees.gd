extends SceneTree
## Real campaign/OpenGL tree retention, LOD, relative scale and screenshots.
## --qa-output=<external directory>; no simulation or production state edits.
const Native = preload("res://ui/native_campaign.gd")
const Layer = preload("res://map/japan_tree_layer.gd")
var checks := 0
var failures: Array[String] = []
var output_dir := "user://japan_tree_qa"
var app
var report := {}

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--qa-output="): output_dir=argument.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	run.call_deferred()

func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ",message)

func settle() -> void:
	for frame in 4: await process_frame
	if DisplayServer.get_name() != "headless": await RenderingServer.frame_post_draw

func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless": return
	RenderingServer.force_draw(false)
	var image := root.get_texture().get_image()
	check(image.save_png(output_dir.path_join(name))==OK,"actual GL screenshot saves "+name)

func run() -> void:
	root.size=Vector2i(1400,900)
	app=preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	app.rule_data.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
	var entry: Dictionary=app.scenarios.filter(func(row):return row.id=="japan_1400")[0]
	check(app.start_campaign(entry,"JASH"),"real Japan JASH campaign starts with integrated tree layer")
	await settle()
	if is_instance_valid(app.setup_window): app.setup_window.hide()
	await settle()
	var map=app.world_map
	var layer=map.tree_layer
	app._clear_selection()
	app.minimap.hide()
	map.set_display_options({"show_armies":false})
	check(layer!=null and layer.get_parent()==map.world,"tree layer inherits the actual World camera transform")
	check(layer is Node2D,"tree layer is retained Node2D")
	var config:=Native.read_json("res://data/scenarios/japan_1400/trees.json")
	check(layer.instance_count==int(config.count) and layer.instance_count>10000,"compact tree record count matches manifest")
	check(layer.get_debug_stats().per_tree_nodes==0,"no per-tree scene nodes")
	map.focus_province("JPN-000632",1.0)
	await settle()
	check(not layer.visible and layer.get_debug_stats().tree_alpha==0,"zoom1 has zero object trees")
	check(layer.mesh_builds==0,"zoomed-out opening never uploads tree chunks")
	await capture("Japan-trees-1x.png")
	var camera_builds:=0
	for zoom_value: float in [2.695,3.3,3.92,8.,16.]:
		map.focus_province("JPN-000632",zoom_value)
		await settle()
		var stats: Dictionary=layer.get_debug_stats()
		check(is_equal_approx(float(stats.tree_alpha),smoothstep(2.695,3.92,zoom_value)),"tree fade mirrors canopy at zoom"+str(zoom_value))
		if zoom_value>=8.:
			check(layer.visible and stats.visible_instances>0,"object trees visible at zoom"+str(zoom_value))
			var landscape_material: ShaderMaterial=map.landscape_layer._surface_material
			check(landscape_material!=null and is_equal_approx(float(landscape_material.get_shader_parameter("view_zoom")),zoom_value),"canopy shader receives same high-zoom fade endpoint")
			check(stats.visible_chunks<stats.chunks,"only viewport-intersecting chunks drawn at zoom"+str(zoom_value))
			check(stats.mesh_builds==layer.get_child_count(),"one retained node per uploaded chunk")
			for child: Node in layer.get_children():
				check(child is MultiMeshInstance2D,"retained tree chunk uses MultiMesh")
				var batch: MultiMesh=child.multimesh
				check(batch.instance_count>0 and batch.use_colors and batch.use_custom_data,"tree batch has color/species data")
				if DisplayServer.get_name()!="headless":
					var t:=batch.get_instance_transform_2d(0)
					check(t.origin.x>0 and t.origin.x<3000 and t.origin.y>0 and t.origin.y<2400,"batched transform places crowns in world coordinates")
					check(t.x.length()>.1 and t.x.length()<.7,"batched crown diameter remains modest")
			camera_builds=layer.mesh_builds
			for repeat in 3: layer.set_camera(map.zoom,map.offset,map.size)
			check(layer.mesh_builds==camera_builds,"unchanged camera never rebuilds retained tree batches")
			var frame_us: Array[int]=[]
			for frame in 20:
				var before:=Time.get_ticks_usec()
				await process_frame
				frame_us.append(Time.get_ticks_usec()-before)
			frame_us.sort()
			report[str(int(zoom_value))+"x"]={"stats":stats,"median_frame_ms":frame_us[frame_us.size()/2]/1000.}
			await capture("Japan-trees-"+str(int(zoom_value))+"x.png")
	map.set_map_mode("Goods")
	check(not layer.visible,"analytical Goods mode hides trees")
	map.set_map_mode("Terrain")
	check(layer.visible,"Terrain mode restores object trees")
	map.focus_province("JPN-000632",16.)
	await settle()
	await capture("Japan-trees-terrain-16x.png")
	var visible_buildings: Array[Dictionary]=[]
	var view_bounds: Rect2=Rect2(-map.offset/map.zoom,map.size/map.zoom)
	for objects: Array in map.building_layer.placements.values():
		for object: Dictionary in objects:
			if view_bounds.has_point(object.point):
				visible_buildings.append({"kind":object.kind,"tile":object.tile,"quad_width_world":object.width})
	report["actual_16x_view_buildings"]=visible_buildings
	map.set_map_mode("Political")
	map.focus_province("JPN-000632",1.)
	check(not layer.visible,"zoom out hides object trees immediately")
	var isolated:=Layer.new()
	root.add_child(isolated)
	var other=preload("res://map/map_data.gd").new()
	other.scenario={"id":"world_1400"}
	isolated.configure(other)
	check(not isolated.active and isolated.instance_count==0 and isolated.get_child_count()==0,"World scenario does not load Japan tree instances or atlas")
	isolated.queue_free()
	var widths: Array[float]=[]
	for objects: Array in map.building_layer.placements.values():
		for object: Dictionary in objects: widths.append(float(object.width))
	widths.sort()
	var crown_median:=float(config.crown_opaque_diameter_quantiles[1])
	var crown_q3:=float(config.crown_opaque_diameter_quantiles[2])
	report["relative_scale"]={"typical_visible_crown_world":crown_median,"q3_visible_crown_world":crown_q3,
		"crown_pixels_8x":crown_median*8,"crown_pixels_16x":crown_median*16,
		"building_quad_median_world":widths[widths.size()/2] if not widths.is_empty() else 0,
		"note":"Opaque crown diameter measured per atlas cell, then applied to actual instances. Roof opaque pixels are a subset of building quad."}
	check(crown_median>=.45 and crown_median<=.60 and crown_q3<=.80,"visible tree crowns meet agreed small scale")
	# Japan-only builds omit World from the campaign menu. Exercise unloading
	# on the real map directly in that case, without changing the menu filter.
	var worlds: Array=app.scenarios.filter(func(row):return row.id=="world_1400")
	if worlds.is_empty():
		var catalog:=Native.read_json("res://data/scenarios/index.json")
		var entry_world: Dictionary=catalog.scenarios.filter(func(row):return row.id=="world_1400")[0]
		check(map.load_scenario(entry_world.map,entry_world.polygons),"World map loads after Japan")
	else:
		check(app.start_campaign(worlds[0],"SWED"),"actual World campaign starts after Japan")
	await settle()
	check(not map.tree_layer.active and map.tree_layer.instance_count==0,"actual non-Japan campaign has no Japan trees")
	check(map.tree_layer.get_child_count()==0 and map.tree_layer.get_debug_stats().record_bytes==0,"changing campaign releases retained Japan tree buffers and chunk nodes")
	report["checks"]=checks;report["failures"]=failures
	var log:=FileAccess.open(output_dir.path_join("report.json"),FileAccess.WRITE)
	log.store_string(JSON.stringify(report,"  "))
	print("JAPAN TREE QA ",checks-failures.size(),"/",checks," PASS ",JSON.stringify(failures))
	quit(0 if failures.is_empty() else 1)
