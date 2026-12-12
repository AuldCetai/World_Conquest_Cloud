extends SceneTree
## Same paused save and camera, toggle only the close-up artwork.
const Preview = preload("res://map/japan_closeup.gd")
const Native = preload("res://ui/native_campaign.gd")
var out := ""
var errors := 0

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): out = arg.trim_prefix("--qa-output=")
	if not out.is_empty(): DirAccess.make_dir_recursive_absolute(out)
	verify.call_deferred()

func check(ok: bool, test: String) -> void:
	if not ok:
		printerr("FAIL ", test)
		errors += 1

func settle() -> void:
	for i in 5: await process_frame
	if DisplayServer.get_name() != "headless": await RenderingServer.frame_post_draw

func verify() -> void:
	root.content_scale_size = Vector2i(1400, 850)
	root.size = root.content_scale_size
	var map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	await process_frame
	var path := "res://data/scenarios/japan_1400/"
	check(map.load_scenario(path+"map.json",path+"polygons.json"), "Japan map")
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(path+"map.json")
	rules.country = "JASH"
	rules.seed = 235
	check(Native.invoke("start", rules).get("ok",false), "Japanese campaign")
	Native.invoke("developer_option", {"option":"reveal_map","enabled":true})
	var snapshot := Native.invoke("snapshot")
	map.apply_state(snapshot)
	map.show_preview = false
	var cap: String = snapshot.countries.JASH.capital
	var sites := Native.read_json(path+"settlement_sites.json")
	for shot in [["Kyoto",cap,19.0],["Valley",cap,10.5],["Overview",cap,4.0]]:
		var where: Array = sites[shot[1]]
		map.zoom = shot[2]
		map.offset = map.size*0.5 - Vector2(where[2], where[3])*map.zoom
		map._apply_camera()
		await settle()
		var base := []
		for active in [false,true]:
			if active != Preview.enabled: map.toggle_closeup()
			await settle()
			var near: bool = active and map.zoom > 7.0
			check(map.countryside.is_visible_in_tree() == near, "Landscape detail gating")
			if near: check(map.countryside.get_child_count() > 0, "Countryside batches present")
			var ids := []
			for item in map.overlay_layer.army_markers.records:
				ids.append(item.id)
				check(item.closeup == (active and map.zoom >= 7.5), "Badge detail gating")
			if not active: base = ids
			else: check(ids == base and not ids.is_empty(), "Same army identities")
			if out.is_empty() or DisplayServer.get_name() == "headless": continue
			var file: String = shot[0] + ("-preview.png" if active else "-original.png")
			check(root.get_texture().get_image().save_png(out.path_join(file)) == OK, "Save " + file)
	print("Japan close-up preview errors ", errors)
	quit(1 if errors else 0)
