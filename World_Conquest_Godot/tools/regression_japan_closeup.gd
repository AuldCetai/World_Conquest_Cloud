extends SceneTree
## Same paused save and camera, toggle only the close-up artwork.
const Detail = preload("res://map/japan_closeup.gd")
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
	check(not map.countryside._ready_data and map.carts.multimesh == null, "Strategic view skips close-up assets")
	var cap: String = snapshot.countries.JASH.capital
	var sites := Native.read_json(path+"settlement_sites.json")
	for shot in [["Kyoto",cap,20.0], ["Valley",cap,11.0], ["Kobe","JPN-000391",24.0], ["Chino","JPN-000575",19.0], ["Kofu","JPN-000403",22.0], ["Matsumoto","JPN-000571",15.5], ["Himeji","JPN-000313",22.0], ["Sapporo","JPN-000238",16.5], ["Overview",cap,4.0]]:
		var where: Array = sites[shot[1]]
		map.zoom = shot[2]
		map.offset = map.size*0.5 - Vector2(where[2], where[3])*map.zoom
		map._apply_camera()
		await settle()
		var base := []
		for active in [false,true]:
			if active != Detail.enabled: map.toggle_closeup()
			await settle()
			var near: bool = active and map.zoom > 3.43
			check(map.countryside.is_visible_in_tree() == near, "Landscape detail gating")
			if near:
				check(not map.countryside._active.is_empty(), "Visible countryside batches")
				check(map.background_layer._elevations != null, "Ground uses elevation grid")
			var traffic: bool = active and map.zoom > 4.9
			check(map.carts.is_visible_in_tree() == traffic, "Carts only at close zoom")
			if traffic:
				check(map.carts.multimesh != null and map.carts.multimesh.instance_count > 0, "Road paths loaded")
			var ids := []
			for item in map.overlay_layer.army_markers.records:
				ids.append(item.id)
				check(item.closeup == (active and map.zoom >= 7.5), "Badge detail gating")
			if not active: base = ids
			else: check(ids == base and not ids.is_empty(), "Same army identities")
			if out.is_empty() or DisplayServer.get_name() == "headless": continue
			var file: String = shot[0] + ("-detail.png" if active else "-original.png")
			check(root.get_texture().get_image().save_png(out.path_join(file)) == OK, "Save " + file)
	map.zoom=3.1
	map.offset=map.size*.5-Vector2(1973,804)*map.zoom
	map._apply_camera()
	check(map._passage.visible and map._passage._blossom.visible,"Sakura in Hirosaki at intermediate zoom")
	check(not map.countryside.visible,"Countryside still hidden below 3.43")
	map.zoom=4.1
	map.offset=map.size*.5-Vector2(1973,804)*map.zoom
	map._apply_camera()
	check(map.countryside.visible and map.background_layer._elevations != null,"Farms at intermediate zoom")
	check(not map.carts.visible,"Carts stay hidden below 4.9")
	map.zoom=5.8
	map.offset=map.size*.5-Vector2(1973,804)*map.zoom
	map._apply_camera()
	check(map.carts.visible,"Road traffic remains visible after zooming out")
	map.zoom=22.
	map.offset=map.size*.5-Vector2(1309.8,1771.4)*map.zoom
	map._apply_camera()
	check(map._whales.visible and map._whales._live.size()==2,"Kumano adult and calf")
	check(not map._passage._blossom.visible,"No distant petal batch in Kumano")
	map.set_map_mode("Population")
	check(map._whales.visible and map._passage.visible,"Ambient wildlife survives analytical mode as of v257")
	map.set_map_mode("Political")
	map.set_closeup(false)
	check(not map._whales.visible and not map._passage.visible,"Classic mode hides wildlife")
	map.set_closeup(true)
	check(map._whales.visible and map._passage.visible,"Restored coastal detail")
	map.focus_province(cap, 21.)
	await settle()
	var count: int = map.countryside.get_child_count()
	var batch: MultiMesh = map.carts.multimesh
	map.set_map_mode("Population")
	check(map.countryside.visible and map.carts.visible and map.carts.multimesh == batch,"Analytical maps retain the live landscape and existing traffic")
	map.set_map_mode("Political")
	map.set_closeup(false)
	check(not map.countryside.visible and not map.carts.visible,"Disabled detail")
	map.set_closeup(true)
	check(map.carts.multimesh == batch and map.countryside.get_child_count() == count,"Detail cache retained")
	# Test cart motion in isolation, independent of atmospheric effects.
	if DisplayServer.get_name() != "headless":
		for item in map.world.get_children():
			if item != map.carts: item.hide()
		map.overlay_layer.hide()
		await settle()
		var first := root.get_texture().get_image().get_data()
		await create_timer(.48).timeout
		await settle()
		check(first != root.get_texture().get_image().get_data(),"Cart motion")
	print("Japan close-up errors ", errors)
	quit(1 if errors else 0)
