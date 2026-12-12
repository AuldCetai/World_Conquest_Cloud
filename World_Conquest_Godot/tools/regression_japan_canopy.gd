extends SceneTree
## Same-camera comparison of the two Japan canopy styles and reversible
## crop clearance on already uploaded trees. -- --smoke --qa-output=folder
const CELL := Vector2i(700,342)
const IDS := ["JPN-000160","JPN-000476","JPN-000358"]
const Forest = preload("res://map/japan_tree_layer.gd")
var output := ""
var checks := 0
var failures := 0
var view: SubViewport
var map: Control
var frames := Control.new()

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args(): quit(2); return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output=arg.trim_prefix("--qa-output=")
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	render.call_deferred()

func check(ok: bool, msg: String) -> void:
	checks+=1
	if not ok:
		failures+=1
		printerr("FAIL ",msg)

func capture(row: int,col: int,title: String) -> void:
	for f in 3: await process_frame
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	var cell := TextureRect.new()
	cell.texture = ImageTexture.create_from_image(view.get_texture().get_image())
	cell.position = Vector2(4,4)+Vector2(CELL+Vector2i(4,4))*Vector2(col,row)
	frames.add_child(cell)
	var label := Label.new()
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color("0d191bde")
	bg.set_content_margin_all(7)
	bg.set_corner_radius_all(3)
	label.add_theme_stylebox_override("normal",bg)
	label.add_theme_color_override("font_color",Color("ffeaad"))
	label.text=title
	label.position=Vector2(9,9)
	cell.add_child(label)

func snapshot(title: String) -> void:
	if output.is_empty() or DisplayServer.get_name()=="headless":return
	await process_frame
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output+"/"+title+".png")==OK,"Save "+title)
	for item in frames.get_children():item.queue_free()

func aim(center: Vector2, factor: float) -> void:
	map.zoom=factor
	map.offset=Vector2(CELL)*.5-center*map.zoom
	map._apply_camera()

func render() -> void:
	root.content_scale_size=Vector2i((CELL.x+4)*2+4,(CELL.y+4)*3+4)
	root.size=root.content_scale_size
	RenderingServer.set_default_clear_color(Color("0d191b"))
	view=SubViewport.new()
	view.size=CELL
	view.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	root.add_child(frames)
	map=preload("res://map/WorldMap.tscn").instantiate()
	view.add_child(map)
	await process_frame
	var path := "res://data/scenarios/japan_1400/"
	if not map.load_scenario(path+"map.json",path+"polygons.json"):
		quit(1)
		return
	map.overlay_layer.hide()
	var seen := {}
	for id in map.data.province_ids: seen[id]=2
	var counts := preload("res://map/japan_waterworks.gd").capacities()
	var b := {}
	for id in IDS:b[id]={"River Dam":1,"Irrigated Rice":counts[id]}
	var state := {"visibility":seen,"settlement_buildings":b,"player_tag":"JASH","armies":[]}
	map.apply_state(state)
	var areas := [Vector2(1738,1472.9), Vector2(651.67,1670.84),map.waterworks.site_bounds(IDS[2]).get_center()]
	for row in areas.size():
		aim(areas[row],24.)
		var uploads: int = map.tree_layer.mesh_builds
		for col in 2:
			var enabled := col==1
			map.set_japan_canopy(enabled)
			await capture(row,col,"New canopy" if enabled else "Classic")
			var shader = Forest.SHADER if enabled else Forest.CLASSIC
			var path_used := Forest.PROFILE if enabled else Forest.ORIGINAL
			check(map.tree_layer._shader.shader==shader and map.countryside._trees.shader==shader,"Both layers use selected art")
			check(map.tree_layer._texture.resource_path==path_used and map.countryside._atlas.resource_path==path_used,"Tree texture selected")
			check(map.tree_layer.mesh_builds==uploads,"Switch retains existing batches")
			check(map.tree_layer.visible_instances>0,"Visible stand")
			for node in map.tree_layer.get_children():
				check(node.texture==map.tree_layer._texture,"Forest material updated")
			for child in map.countryside.get_children():
				if child.material==map.countryside._trees:
					check(child.texture==map.countryside._atlas,"Riverside material updated")
	await snapshot("Trees")
	for row in IDS.size():
		var id: String=IDS[row]
		var bounds: Rect2=map.waterworks.site_bounds(id)
		aim(bounds.get_center(),minf(24.,minf(CELL.x/bounds.size.x,(CELL.y-36)/bounds.size.y)))
		var caption: String=map.data.provinces[id].name
		map.apply_state({"settlement_buildings":{}})
		await capture(row,0,caption+"   ·   Before")
		map.apply_state(state)
		await capture(row,1,caption+"   ·   "+str(counts[id])+" paddies")
	await snapshot("Clearance")
	print("Canopy ",checks," checks, ",failures," errors")
	quit(1 if failures else 0)
