extends SceneTree
## Real scenario, same-zoom panning, F10 and pack integrity. Run with -- --smoke.
var checks := 0
var failures := 0
var dest := ""
const FUJI := Vector2(1724.0,1555.91)
const ALPS := Vector2(1639.53,1513.46)
const HIDA := Vector2(1541.38,1410.93)
const Native = preload("res://ui/native_campaign.gd")
const FOLDER := "res://data/scenarios/japan_1400/"
var view: Control

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): dest = arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	verify.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		if failures < 10: printerr("FAIL ",label)
		failures += 1

func camera(where: Vector2, zoom: float) -> void:
	view.zoom = zoom
	view.offset = view.size*.5 - where*zoom
	view._apply_camera()

func capture(label: String, center: Vector2, zoom: float) -> void:
	camera(center,zoom)
	var m = view.mountains
	for i in 45:
		await process_frame
		if m._pending.is_empty(): break
	check(m.visible and not m.is_processing(),label+" settled")
	check(m._textures.has(Vector2i((center/16).floor())),label+" loaded")
	for key in m._visible_tiles:
		check(m._textures.has(key),label+" visible tile")
	if DisplayServer.get_name() != "headless" and not dest.is_empty():
		await RenderingServer.frame_post_draw
		check(root.get_texture().get_image().save_png(dest.path_join(label+".png"))==OK,label+" frame")

func verify() -> void:
	root.content_scale_size = Vector2i(1260,810)
	root.size = root.content_scale_size
	view = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(view)
	await process_frame
	check(view.load_scenario(FOLDER+"map.json",FOLDER+"polygons.json"),"Japan")
	var m = view.mountains
	view.overlay_layer.hide()
	var seen := {}
	for id in view.data.province_ids: seen[id]=2
	view.apply_state({"visibility":seen,"player_tag":"JTAK","armies":[]})
	check(not m.visible and not m._opened,"Strategic view skips mountain data")
	check(m.get_index()>view.political_layer.get_index() and m.get_index()<view.landscape_layer.get_index(),"Layer order")
	view.set_map_mode("Population")
	camera(FUJI,24.)
	check(not m.visible and not m._opened,"Population map at close zoom")
	view.set_map_mode("Political")
	await capture("Fuji",FUJI,24.)
	await capture("Alps",ALPS,24.)
	await capture("Hida",HIDA,24.)
	await capture("Central-Japan",ALPS,9.)
	view.toggle_closeup()
	check(not m.visible and not m.is_processing(),"F10 hides relief")
	view.toggle_closeup()
	view.set_map_mode("Terrain")
	check(m.visible,"Terrain map")
	view.set_map_mode("Provinces")
	check(m.visible,"Provinces map")
	view.set_map_mode("Political")
	for x in range(1440,1841,28):
		camera(Vector2(x,1490),16.)
		await process_frame
	check(m._textures.size()<=m.KEEP,"Bounded cache")
	check(m._index.size()>300,"National coverage")
	for tile in m._index:
		var record: Vector2i = m._index[tile]
		m._file.seek(record.x)
		check(m._file.get_buffer(record.y).decompress(m.MIP_BYTES, FileAccess.COMPRESSION_ZSTD).size()==m.MIP_BYTES,"Tile payload")
	print(m._index.size()," indexed mountain tiles")
	m.configure({"scenario":{"id":"world_1400"}})
	m.set_camera(24.,view.offset,view.size,"Political")
	check(not m.visible and m._file==null and not m._opened and m._textures.is_empty(),"Unload for World")
	m.configure({"scenario":{"id":"north_america"}})
	m.set_camera(24.,view.offset,view.size,"Political")
	check(not m.visible and not m._opened and m._index.is_empty(),"No US map data")
	test_tooltips()
	print("Japan highlands ",checks," checks, ",failures," errors")
	quit(0 if failures==0 else 1)

func test_tooltips() -> void:
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(FOLDER+"map.json")
	rules.country = "JTAK"
	rules.seed = 235
	check(Native.invoke("start",rules).get("ok",false),"Start near Fuji")
	var preview: Dictionary = Native.invoke("inspect",{"province":"JPN-000405","building_previews":true}).building_previews
	check(preview.Mine.secondary_deposit=="stone" and preview.Mine.max_level==12,"Fuji quarry")
	check(preview.Mine.built==3 and preview.Mine.free_workers==1000,"Free opening crew")
	print("Fuji farms ", preview.Farm.built, " / ", preview.Farm.max_level)
	check(int(preview.Farm.built) in [16,17] and preview.Farm.max_level==preview.Farm.built+1,"Fuji farms")
	for key in ["Farm","Mine","Wineyard"]:
		var button = preload("res://ui/building_button.gd").new()
		button.building = key
		button.set_japan_style(true)
		button.get_preview = func(id): return preview[id]
		var tip = button._make_custom_tooltip(key)
		var words := ""
		for row in tip.get_children(): words+=row.text+" "
		check("High mountains" in words and (" / %d" % preview[key].max_level) in words,"Capacity tooltip "+key)
		if key=="Mine": check("Exposed stone" in words and "Wood" in words,"Local stone, original trade good")
		tip.free()
		button.free()
