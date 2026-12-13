extends SceneTree
## Run from the game directory using Godot --headless --path . --script
## res://tools/prepare_japan_geometry.gd. Append -- --check for read-only QA.
const Data = preload("res://map/map_data.gd")
const MAP := Data.JAPAN_ROOT + "map.json"
const POLYGONS := Data.JAPAN_ROOT + "polygons.json"
const TRIANGLES := Data.JAPAN_ROOT + "render_triangles.json"

func _initialize() -> void:
	quit(0 if _bake() else 1)

func _bake() -> bool:
	var source := Data.new()
	source.scenario = source._read_json(MAP)
	if source.scenario.get("id","") != "japan_1400": return false
	source.provinces = source.scenario.provinces.duplicate(true)
	if not source._load_json_geometry(POLYGONS, MAP) or source.border_rows.is_empty() \
			or source.render_triangles.size() != source.province_ids.size():
		printerr("The Japanese polygon, border or triangle source is incomplete.")
		return false
	var triangles := {}
	var count := 0
	for id: String in source.province_ids:
		var raw: Array = source.render_triangles.get(id,[])
		if raw.is_empty() or raw.size() % 3 != 0: return false
		var points := PackedVector2Array()
		points.resize(raw.size())
		for i in raw.size():
			var pair: Array = raw[i]
			points[i] = Vector2(float(pair[0]),float(pair[1]))
		triangles[id] = points
		count += points.size()
	if "--check" not in OS.get_cmdline_user_args():
		var bytes := var_to_bytes({"ids":source.province_ids,"rings":source.outlines,
			"fills":source.fill_parts,"triangles":triangles,"bounds":source.bounds,
			"borders":source.border_rows})
		var file := FileAccess.open(Data.JAPAN_CACHE, FileAccess.WRITE)
		if file == null: return false
		file.store_buffer(Data.CACHE_MAGIC.to_ascii_buffer())
		for path: String in [POLYGONS, TRIANGLES]:
			file.store_buffer(FileAccess.get_sha256(path).to_ascii_buffer())
		file.store_buffer(Data.geometry_digest(bytes))
		file.store_buffer(bytes)
		file.close()
	var cached := Data.new()
	if not cached.load_files(MAP,POLYGONS,false,source.scenario) or cached.packed_triangles != triangles \
			or cached.outlines != source.outlines or cached.bounds != source.bounds \
			or cached.fill_parts != source.fill_parts or cached.province_ids != source.province_ids \
			or cached.centers != source.centers or cached.cells != source.cells \
			or cached.border_rows != source.border_rows:
		printerr("Japanese geometry cache is missing, stale or differs from the JSON sources.")
		return false
	print("Verified %d Japanese provinces, %d triangle vertices and %d borders." % [
		cached.province_ids.size(), count, cached.border_rows.size()/6])
	return true
