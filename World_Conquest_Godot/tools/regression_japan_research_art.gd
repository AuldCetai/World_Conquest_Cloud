extends SceneTree
## --script res://tools/regression_japan_research_art.gd -- --smoke [--qa-output=<folder>]
const Art := preload("res://ui/japan_technology_art.gd")
const CATEGORIES := ["military","agriculture","industry","economy","administration"]
var output := ""
var checks := 0
var failures := 0


func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	verify.call_deferred()


func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ",label)


func verify() -> void:
	var entries: Array = JSON.parse_string(FileAccess.get_file_as_string("res://data/content/japan_technologies.json")).entries
	root.content_scale_size = Vector2i(1050,960)
	root.size = root.content_scale_size
	var pictures := {}
	var regions := {}
	var images := {}
	check(Art._sheets.is_empty() and Art._paintings.is_empty(),"No atlas work before the first selection")
	for entry: Dictionary in entries:
		if entry.type != "technology": continue
		var id: String = entry.id
		var row := int(id.right(2))-1
		var col := CATEGORIES.find(entry.category)
		var sheet := 0 if row < 4 else 1
		var picture := Art.research(entry) as AtlasTexture
		check(picture != null and picture.filter_clip,"Filtered painting "+id)
		if picture == null: continue
		if pictures.is_empty(): check(Art._sheets.size() == 1,"First selection loads only its own sheet")
		check(picture == Art.research(entry),"Cached texture "+id)
		check(picture.atlas == Art._sheets[sheet],"Correct sheet "+id)
		var origin := Vector2(col*307.2,(row%4)*256)
		var cell := Rect2(origin,Vector2(307.2,256))
		check(cell.grow(-2).encloses(picture.region) and picture.region.encloses(cell.grow(-6)),"Cell bounds and bleed guard "+id)
		var region_key := str(sheet) + str(picture.region)
		check(not regions.has(region_key),"Unique artwork "+id)
		regions[region_key] = true
		pictures[id] = picture
		if not images.has(sheet): images[sheet] = picture.atlas.get_image()
		var view := TextureRect.new()
		view.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		view.texture = picture
		view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		view.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		view.size = Vector2(210,120)
		view.position = Vector2(col,row) * view.size
		root.add_child(view)
	var innovations := 0
	for entry: Dictionary in entries:
		if entry.type != "innovation": continue
		innovations += 1
		check(pictures.has(entry.parent_technology_id) and Art.research(entry) == pictures[entry.parent_technology_id],"Parent illustration "+entry.id)
	check(innovations == 80 and pictures.size() == 40 and regions.size() == 40,"40 technologies and 80 innovations")
	check(Art._sheets.size() == 2 and Art._paintings.size() == 40,"Bounded cache")
	check(Art.research({"id":"JP_MIL_09","category":"military"}) == Art.scene("military"),"Unmapped entry falls back to original woodcut")
	if DisplayServer.get_name() != "headless":
		for frame in 6: await process_frame
		await RenderingServer.frame_post_draw
		var result := root.get_texture().get_image()
		check(result.get_size() == root.content_scale_size,"Full contact sheet rendered")
		if not output.is_empty():
			DirAccess.make_dir_recursive_absolute(output)
			check(result.save_png(output.path_join("research-art.png")) == OK,"Save contact sheet")
		for view: Node in root.get_children():
			if not view is TextureRect: continue
			var rect := view as TextureRect
			var tex := rect.texture as AtlasTexture
			var src: Image = images[0 if tex.atlas == Art._sheets[0] else 1]
			var screen_center := Vector2i(rect.position + rect.size * .5)
			var atlas_center := Vector2i(tex.region.get_center())
			var error := 0.
			for y in range(-6,7):
				for x in range(-6,7):
					var delta := Vector2i(x,y)
					var a := result.get_pixelv(screen_center + delta)
					var b := src.get_pixelv(atlas_center + Vector2i(Vector2(delta) * tex.region.size.x / rect.size.x))
					error += absf(a.r-b.r)+absf(a.g-b.g)+absf(a.b-b.b)
			check(error / (13*13*3) < .15,"Rendered artwork matches correct atlas region at "+str(screen_center))
	print("Japanese research paintings ",checks," checks, ",failures," failures")
	quit(0 if failures == 0 else 1)
