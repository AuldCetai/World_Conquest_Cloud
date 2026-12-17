extends "res://tools/japan_atlas_view.gd"
## Inspect the island scenery in a disposable, fully surveyed Japan campaign.
## Run with -- --smoke --ryukyu --qa-output=ABSOLUTE_DIRECTORY for the eight captures.
const SCENERY := "res://data/regions/ryukyu/scenery.json"
const CASTLES := ["Nakijin","Urasoe","Ozato","Katsuren"]
var output := ""
var faults := 0
var checks := 0

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if DisplayServer.get_name() == "headless" or not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	if not output.is_empty():
		if not output.is_absolute_path() or DirAccess.make_dir_recursive_absolute(output) != OK:
			printerr("Cannot open scenery capture directory ",output)
			quit(2)
			return
	create_timer(90.).timeout.connect(func(): printerr("Ryukyu scenery timeout"); quit(1))
	run.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		faults += 1
		printerr("FAIL ",label)
	return ok

func check_layer(expected: bool, label: String) -> void:
	var layer: CanvasItem = map.get("_ryukyu")
	check(is_instance_valid(layer) and layer.is_visible_in_tree() == expected,label)

func aim(center: Vector2, z: float) -> void:
	map._fitted = false
	map.zoom = z
	map.offset = map.size*.5 - center*z
	map._apply_camera()
	await process_frame

func capture(label: String, center: Vector2, z: float) -> void:
	await aim(center,z)
	for i in 3: await process_frame
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	if not check(frame != null and not frame.is_empty(),label+" rendered"): return
	if not output.is_empty():
		check(frame.save_png(output.path_join(label+".png")) == OK,label+" screenshot written")
	print(label," center ",center," zoom ",z)

func run() -> void:
	await open()
	if not is_instance_valid(bar): return
	if not check(int(map.harbor_layer.levels.get("JPN-000665",0)) >= 3, "Urasoe harbor is present in the island viewer (--ryukyu)"):
		quit(1)
		return
	bar.hide()
	map.set_display_options({"show_borders":false,"show_country_names":false,"show_armies":false})
	if not check(not map.data.modules.is_empty() and is_instance_valid(map.get("_ryukyu")),"Island module and scenery layer loaded"):
		quit(1)
		return
	var sites := {}
	for site: Dictionary in Native.read_json(SCENERY).get("sites",[]):
		sites[site.name] = site
	check(sites.size() == CASTLES.size(),"Four unique landmark sites")
	# Match wave and reef lighting across samples, including the old chart edge.
	map.atmosphere_layer.set_wave_preview(true,17.)
	for surface in [map.background_layer._regions._ocean,map.background_layer._regions._terrain]:
		surface.set_shader_parameter("preview_clock",17.)
	for label: String in CASTLES:
		if not check(sites.has(label),label+" landmark"): continue
		var site: Dictionary = sites[label]
		var id: String = site.province
		if not check(map.data.centers.has(id) and site.point.size() == 2,label+" province and coordinates"): continue
		var fort := Vector2(site.point[0],site.point[1])
		var town: Vector2 = map.data.centers[id]
		await capture(label,fort.lerp(town,.32),24.)
		check_layer(true,label+" scenery at close zoom")
		var hit: Vector2 = map.world_to_screen(fort)
		check(map.visible_map_rect().has_point(hit) and map.get_province_at_screen(hit) == id,label+" landmark picks its province")
		check(map.data.provinces[id].name == label and map.data.owner(id) != "Neutral",label+" populated province")

	var centers: Dictionary = map.data.centers
	var ishigaki: Vector2 = centers["JPN-000683"]
	var iriomote: Vector2 = centers["JPN-000684"]
	var amami: Vector2 = centers["JPN-000668"]
	var kerama: Vector2 = centers["JPN-000680"]
	await capture("Sekisei",ishigaki.lerp(iriomote,.46),24.)
	await capture("Amami",amami+Vector2(10.,-3.),16.)
	await capture("Iriomote",iriomote,16.)
	await capture("Kerama",kerama,24.)
	var layer = map._ryukyu
	check(layer._wildlife.visible and layer._wildlife.get_child_count() == 6,"Turtles in close view")
	check(layer.get_node("JPN-000684").multimesh.instance_count > 0,"Iriomote grove uploaded")
	await aim(kerama,6.)
	check(not layer._wildlife.visible and layer.visible,"Wildlife fades before the landmarks")
	check(island_stops.size()==7,"Island tour available")
	for stop: Array in island_stops:
		shortcut(KEY_R)
		await process_frame
		check(map.world_to_screen(stop[1]).distance_to(map.size*.5)<.2 and is_equal_approx(map.zoom,stop[2]),"Tour centers on "+str(stop[0]))
	check(stop_index == 0,"Island tour wraps")
	await aim(Vector2(1400.,1200.),22.)
	check_layer(false,"Offscreen on Honshu")

	var urasoe: Vector2 = centers["JPN-000665"]
	await aim(urasoe,.35)
	check_layer(false,"Hidden at regional scale")
	await aim(urasoe,24.)
	check_layer(true,"Restored on zoom in")
	map.set_map_mode("Trade goods")
	await process_frame
	check_layer(false,"Hidden on analytical map")
	map.set_map_mode("Political")
	await process_frame
	check_layer(true,"Restored on political map")
	map.set_closeup(false)
	await process_frame
	check_layer(false,"Hidden in classic view")
	map.set_closeup(true)
	await process_frame
	check_layer(true,"Restored after classic view")
	print("Ryukyu scenery ",checks," checks, ",faults," failures")
	quit(1 if faults else 0)
