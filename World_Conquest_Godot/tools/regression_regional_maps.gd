extends SceneTree
## Focused real renderer evidence; --before captures the unmodified map path.
const MapData = preload("res://map/map_data.gd")
var failures := 0
var checks := 0
var output := "res://reports/regional_v251"
var baseline := false

func _initialize() -> void:
	baseline = "--before" in OS.get_cmdline_user_args()
	DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL: ", message)

func settle() -> void:
	for i in 5: await process_frame

func run() -> void:
	root.size = Vector2i(1400,900)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	var records := {}
	for mid: String in ["world_1400", "north_america"]:
		var data := MapData.new()
		check(data.load_files("res://data/scenarios/%s/map.json" % mid,"res://data/scenarios/%s/polygons.json" % mid,true),mid+" loads")
		var view = load("res://map/WorldMap.tscn").instantiate()
		root.add_child(view)
		view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		view._begin_scenario(data)
		if baseline:
			# Exercise the exact original non-Japan layer configuration.
			view.landscape_layer.configure(null)
			view.tree_layer.configure(null)
			view.regional_scenery.configure(null)
			data.load_background()
			view.background_layer.configure(data)
			view.political_layer.natural_background = null
		view.political_layer.configure(data)
		view.border_layer.configure(data)
		view.highlight_layer.configure(data,view.border_layer)
		view.fog_layer.configure(data)
		# Geography audit view: all locations deliberately revealed; no campaign.
		for id: String in data.province_ids: data.visibility[id] = 2
		view._finish_scenario()
		view.regional_scenery.apply_snapshot({},true)
		view.show_country_names = false
		view.show_locations = false
		view.overlay_layer.visible = false
		var pid := "WLD-003602" if mid == "world_1400" else "NAM-000380"
		view.focus_province(pid,8.0)
		await settle()
		var times: Array[float] = []
		for i in 40:
			var started := Time.get_ticks_usec()
			view._pan(Vector2(.75 if i%2==0 else -.75,0))
			await process_frame
			times.append((Time.get_ticks_usec()-started)/1000.0)
		times.sort()
		if not baseline:
			check(view.landscape_layer.active,mid+" landscape active")
			check(view.tree_layer.active,mid+" tree pack active")
			check(view.regional_scenery.active,mid+" retained objects active")
			check(view.landscape_layer.river_count>0,mid+" measured rivers")
			var builds: int=view.regional_scenery.mesh_builds
			var trees: int=view.tree_layer.mesh_builds
			view._pan(Vector2(8,0))
			view._pan(Vector2(-8,0))
			await settle()
			check(view.regional_scenery.mesh_builds==builds,mid+" pan retains meshes")
			check(view.tree_layer.mesh_builds==trees,mid+" short pan reuses forest uploads")
			view.set_map_mode("Religion")
			check(not view.regional_scenery.visible and not view.landscape_layer.visible and not view.tree_layer.visible,mid+" thematic map unobstructed")
			view.set_map_mode("Political")
		if DisplayServer.get_name()!="headless":
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png(output.path_join(mid+("_before.png" if baseline else "_after.png")))
		records[mid] = view.get_debug_stats()
		records[mid]["frame_ms"] = {"median":times[20],"p95":times[37],"max":times[39],"samples":times.size()}
		if not baseline: records[mid]["scenery"] = view.regional_scenery.get_debug_stats()
		view.queue_free()
		await settle()
	FileAccess.open(output.path_join("before.json" if baseline else "after.json"),FileAccess.WRITE).store_string(JSON.stringify(records,"\t"))
	print("REGIONAL MAPS ","BEFORE" if baseline else "AFTER"," ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
