class_name WCMapData
extends RefCounted
## Read-only scenario geometry plus mutable presentation metadata.

const GRID_SIZE := 128.0
const JAPAN_PALETTE := "res://Assets/campaign_previews/japan_1400/country_colors.json"
const JAPAN_ROOT := "res://data/scenarios/japan_1400/"
const JAPAN_CACHE := JAPAN_ROOT + "geometry_cache.bin"
const CACHE_MAGIC := "WJPG0001"
var _political_colors: Dictionary = {}
var scenario: Dictionary = {}
var provinces: Dictionary = {}
var countries: Dictionary = {}
var province_ids: Array[String] = []
var outlines: Dictionary = {}
var fill_parts: Dictionary = {}
var render_triangles: Dictionary = {}
var packed_triangles: Dictionary = {}
var precise_outlines: Dictionary = {}
var border_rows := PackedFloat32Array()
var binary_geometry := false
var outline_point_count := 0
var triangle_vertex_count := 0
var meshes: Dictionary = {}
var bounds: Dictionary = {}
var centers: Dictionary = {}
var cells: Dictionary = {}
var edges: Array = []
var map_size := Vector2(3000.0, 2400.0)
## Original raster size stays constant. Additive charts have their own
## coordinates and can expand the camera to the west or north of (0,0).
var world_rect := Rect2(Vector2.ZERO, map_size)
var modules: Array[Dictionary] = []
var _pending_region_edges: Array = []
var uncharted_rings: Array[PackedVector2Array] = []
var uncharted_vertices := PackedVector2Array()
var uncharted_bounds := Rect2()
var _uncharted_cells := {}
var visibility: Dictionary = {}
var _deferred_background := ""
var background: Texture2D:
	get:
		if not _deferred_background.is_empty():
			background = load_texture(_deferred_background)
			_deferred_background = ""
		return background
	set(value):
		_deferred_background = ""
		background = value
var flag_cache: Dictionary = {}
var errors: Array[String] = []
var scenery_warnings: Array[String] = []
var scenery_check = preload("res://map/scenery_cache_validator.gd").new()

static func max_zoom_for(scenario_id: String, base: float = 16.0) -> float:
	return base * 1.5 if scenario_id == "japan_1400" else base

func load_files(map_path: String, polygon_path: String, with_background: bool = true, catalog: Dictionary = {}, allow_scenery_warnings: bool = false) -> bool:
	# Own the top-level keys so dropping redundant geometry never mutates
	# a caller's catalog (including the editor and setup picker).
	scenario = _read_json(map_path) if catalog.is_empty() else catalog.duplicate()
	if scenario.is_empty():
		return false
	errors.clear()
	scenery_check.hashes.clear()
	scenery_warnings.clear()
	if scenery_check.applies(scenario):
		if not scenario.has("configuration"): scenery_check.prepared_source = scenario
		errors.append_array(scenery_check.validate_files())
		if not errors.is_empty(): return false
		if scenario.has("configuration"):
			scenery_warnings = scenery_check.configuration_issues(scenario, scenery_check.authored_document())
			if not allow_scenery_warnings and not scenery_warnings.is_empty():
				errors.append_array(scenery_warnings)
				return false
	# Most rows stay unchanged. Share them until set_province_control writes
	# an owner/controller. Nested metadata remains read-only in the renderer.
	provinces = scenario.get("provinces", {}).duplicate()
	_political_colors.clear()
	if scenario.get("id") == "japan_1400" and FileAccess.file_exists(JAPAN_PALETTE):
		var palette: Dictionary = _read_json(JAPAN_PALETTE).get("colors", {})
		for tag: String in palette:
			_political_colors[tag] = Color(palette[tag])
	var country_source: Variant = scenario.get("countries", {})
	if country_source is Array:
		for country: Dictionary in country_source:
			countries[str(country.get("tag", ""))] = country.duplicate()
	elif country_source is Dictionary:
		# Names and capitals are mutable scalar presentation fields.
		for tag: String in country_source:
			countries[tag] = country_source[tag].duplicate()
	map_size = Vector2(float(scenario.get("width", 3000)), float(scenario.get("height", 2400)))
	world_rect = Rect2(Vector2.ZERO, map_size)
	var view: Array = scenario.get("world_rect", [])
	if view.size() == 4:
		world_rect = Rect2(view[0],view[1],view[2],view[3])
	var geometry_path := str(scenario.get("geometry_binary", ""))
	if not geometry_path.is_empty():
		if not _load_binary_geometry(geometry_path):
			return false
	else:
		if not _load_cached_japan(polygon_path, map_path) and not _load_json_geometry(polygon_path, map_path):
			return false
	var border_path := str(scenario.get("borders_binary", ""))
	if not border_path.is_empty():
		if not _load_binary_borders(border_path):
			return false
	if border_rows.is_empty():
		# Regional rows can be appended here. Keep the source array intact.
		edges = scenario.get("render_edges", []).duplicate()
	elif scenario.get("id") == "japan_1400":
		# BorderLayer uses the packed rows exclusively when present.
		scenario.erase("render_edges")
	_pending_region_edges.clear()
	for pack: Dictionary in scenario.get("region_modules", []):
		if not _append_region(pack):
			errors.append("Invalid region data: " + str(pack.get("id","")))
			return false
	# Cross-pack edges can refer to a later region (including new coastal seas).
	# Resolve once every region's immutable geometry IDs have been registered.
	var authoritative: bool = scenario.get("authoritative_region_borders", false)
	if authoritative:
		# Discard the original Japan cache: the final region owns one globally
		# noded edge table, including interfaces between geometry generations.
		border_rows.clear()
		edges.clear()
		border_rows.resize(_pending_region_edges.size() * 6)
	var all_indices := {}
	for index in province_ids.size():all_indices[province_ids[index]]=index
	var edge_cursor := 0
	for row: Array in _pending_region_edges:
		if not all_indices.has(row[4]) or (not str(row[5]).is_empty() and not all_indices.has(row[5])):
			errors.append("Unknown shared border province");return false
		if authoritative:
			for column in 4: border_rows[edge_cursor + column] = float(row[column])
			border_rows[edge_cursor + 4] = all_indices[row[4]]
			border_rows[edge_cursor + 5] = all_indices.get(row[5], -1)
			edge_cursor += 6
		elif border_rows.is_empty():edges.append(row)
		else:border_rows.append_array(PackedFloat32Array([row[0],row[1],row[2],row[3],all_indices[row[4]],all_indices.get(row[5],-1)]))
	_pending_region_edges.clear()
	if with_background:
		if scenario.get("id") == "japan_1400":
			# The landscape normally supplies a better base before anyone reads
			# this texture. Keep the original fallback available on first access.
			background = null
			_deferred_background = str(scenario.get("background_texture",""))
		else:
			load_background()
	return not bounds.is_empty()

func _append_region(pack: Dictionary) -> bool:
	var path: String = pack.get("geometry", "")
	if not path.begins_with("res://data/regions/") or path.contains(".."): return false
	if not FileAccess.file_exists(path) or scenery_check.file_hash(path) != pack.get("sha256"): return false
	var module := _read_json(path)
	if module.get("schema") != 1 or module.get("id") != pack.get("id"): return false
	if module.id == "korea" and not _load_uncharted(): return false
	if module.has("sea_cutouts"):
		var cut: Dictionary = module.sea_cutouts
		if not cut.path.begins_with("res://data/regions/") or cut.path.contains(".."): return false
		if int(cut.size) <= 0 or int(cut.size) > 16000000 or FileAccess.get_sha256(cut.path) != cut.sha256: return false
		var raw := FileAccess.get_file_as_bytes(cut.path).decompress(int(cut.size),FileAccess.COMPRESSION_DEFLATE)
		if raw.size() != int(cut.size): return false
		for sea_id: String in cut.parts:
			if not outlines.has(sea_id) or not is_water(sea_id): return false
			var bounds_bytes: Array = cut.parts[sea_id]
			var bytes := raw.slice(int(bounds_bytes[0]),int(bounds_bytes[1]))
			if bytes.is_empty() or bytes.size()%24 != 0: return false
			var values := bytes.to_float32_array()
			var clipped := PackedVector2Array()
			clipped.resize(values.size() >> 1)
			for j in clipped.size(): clipped[j] = Vector2(values[2*j],values[2*j+1])
			packed_triangles[sea_id] = clipped
	if module.id == "frontier":
		var spans := _read_json("res://data/regions/frontier/bridges.json")
		if spans.get("bridges",[]).is_empty(): return false
		module.bridges = spans.bridges
	if module.id == "ryukyu":
		module.scenery = _read_json("res://data/regions/ryukyu/scenery.json")
		module.towns = module.scenery.get("towns",{})
	if str(scenario.get("id", "")) == "japan_1400" and scenario.get("province_setup_revision", 0) >= 273:
		var scenery_path := "res://data/regions/visual_scenery.json"
		if FileAccess.file_exists(scenery_path):
			var finishing: Dictionary = _read_json(scenery_path).get("packs", {}).get(str(module.id), {})
			if not finishing.is_empty():
				if finishing.get("geometry_sha256", "") != pack.get("sha256", ""):
					push_error("Stale visual scenery for " + str(module.id) + ". Run tools/rebuild_visual_scenery.py.")
					return false
				for field: String in ["towns", "fort_sites", "harbors", "road_paths", "land_traffic"]:
					if finishing.has(field): module[field] = finishing[field]
	var shapes: Dictionary = module.get("polygons", {})
	var ordered := shapes.keys()
	ordered.sort()
	var indices := {}
	for index in province_ids.size():
		indices[province_ids[index]] = index
	for pid: String in ordered:
		if not provinces.has(pid) or indices.has(pid) or provinces[pid].get("region_pack") != module.id:
			return false
		var parts := _packed_parts(shapes[pid])
		if parts.is_empty(): return false
		var rect := Rect2(parts[0][0],Vector2.ZERO)
		for ring in parts:
			for point in ring:
				rect = rect.expand(point)
		if not world_rect.grow(.01).encloses(rect): return false
		var vertices := PackedVector2Array()
		for point: Array in module.triangles[pid]:
			vertices.append(Vector2(point[0],point[1]))
		if vertices.is_empty() or vertices.size() % 3 != 0: return false
		indices[pid] = province_ids.size()
		province_ids.append(pid)
		outlines[pid] = parts
		fill_parts[pid] = parts
		packed_triangles[pid] = vertices
		_register_bounds(pid,rect)
	# Match the mainland packed border indices without rebuilding the mainland.
	_pending_region_edges.append_array(module.render_edges)
	module.erase("triangles")
	module.erase("polygons")
	module.erase("render_edges")
	modules.append(module)
	return true

func load_background() -> void:
	background = load_texture(str(scenario.get("background_texture", "")))

static func geometry_digest(bytes: PackedByteArray) -> PackedByteArray:
	var hasher := HashingContext.new()
	hasher.start(HashingContext.HASH_SHA256)
	hasher.update(bytes)
	return hasher.finish()

# Baked by tools/prepare_japan_geometry.gd. Keep JSON authoritative for
# custom scenarios, editor changes, older installations and failed checks.
func _load_cached_japan(polygon_path: String, map_path: String) -> bool:
	if map_path not in [JAPAN_ROOT + "map.json", JAPAN_ROOT + "campaign.json", JAPAN_ROOT + "campaign_ryukyu.json", JAPAN_ROOT + "campaign_ming.json", JAPAN_ROOT + "campaign_frontier.json"] or polygon_path != JAPAN_ROOT + "polygons.json" \
			or scenario.get("id") != "japan_1400" or scenario.has("render_triangles") \
			or scenario.has("render_triangles_path") or not FileAccess.file_exists(JAPAN_CACHE):
		return false
	var file := FileAccess.open(JAPAN_CACHE, FileAccess.READ)
	if file == null or file.get_length() <= 168 or file.get_length() > 16777216: return false
	if file.get_buffer(8).get_string_from_ascii() != CACHE_MAGIC: return false
	for path: String in [polygon_path, JAPAN_ROOT + "render_triangles.json"]:
		if file.get_buffer(64).get_string_from_ascii() != FileAccess.get_sha256(path): return false
	var digest := file.get_buffer(32)
	var payload := file.get_buffer(file.get_length() - file.get_position())
	if payload.is_empty() or geometry_digest(payload) != digest: return false
	var baked: Variant = bytes_to_var(payload)
	if not baked is Dictionary or not baked.get("borders") is PackedFloat32Array \
			or baked.borders.is_empty() or baked.borders.size() % 6 != 0: return false
	var ids: Array[String] = []
	for id: String in provinces:
		if not provinces[id].has("region_pack"): ids.append(id)
	ids.sort()
	if baked.get("ids") != ids: return false
	for key: String in ["rings","fills","triangles","bounds"]:
		if not baked.get(key) is Dictionary or baked[key].size() != ids.size(): return false
	for id: String in ids:
		if not baked.rings.get(id) is Array or not baked.fills.get(id) is Array \
				or not baked.triangles.get(id) is PackedVector2Array or not baked.bounds.get(id) is Rect2 \
				or baked.triangles[id].is_empty() or baked.triangles[id].size() % 3 != 0: return false
	# Commit only after validating the whole sidecar. Centres and spatial
	# buckets still follow the live scenario, including edited town positions.
	province_ids = ids
	outlines = baked.rings
	fill_parts = baked.fills
	border_rows = baked.borders
	packed_triangles = baked.triangles
	for id: String in province_ids:
		_register_bounds(id,baked.bounds[id])
	return true

func _load_json_geometry(polygon_path: String, map_path: String) -> bool:
	var geometry: Dictionary = _read_json(polygon_path)
	if geometry.is_empty():
		return false
	map_size = Vector2(float(scenario.get("width", geometry.get("width", 3000))), float(scenario.get("height", geometry.get("height", 2400))))
	var raw: Dictionary = geometry.get("polygons", {})
	for key: Variant in raw.keys():
		province_ids.append(str(key))
	province_ids.sort()
	# Metadata-only editor saves can carry old render_edges. Prefer the
	# shared borders baked alongside the rings used for picking and fills.
	var border_cache: Dictionary = geometry.get("render_borders", {})
	var count := int(border_cache.get("count", 0))
	if count > 0 and border_cache.get("schema") == 1 and border_cache.get("ids_sha256") == "\n".join(province_ids).sha256_text():
		var packed := Marshalls.base64_to_raw(str(border_cache.get("data", "")))
		var rows := packed.decompress(count * 24, FileAccess.COMPRESSION_DEFLATE)
		if rows.size() == count * 24:
			border_rows = rows.to_float32_array()
	var land_cache: Dictionary = geometry.get("land_raster_cache", {}).get("polygons", {})
	var water_cache: Dictionary = geometry.get("water_raster_cache", {}).get("polygons", {})
	for id: String in province_ids:
		var parts: Array[PackedVector2Array] = _packed_parts(raw[id])
		if parts.is_empty():
			continue
		outlines[id] = parts
		if not provinces.has(id):
			provinces[id] = {"name": id, "owner": "Neutral", "terrain": "Land"}
		var rect := Rect2(parts[0][0], Vector2.ZERO)
		for part: PackedVector2Array in parts:
			for point: Vector2 in part:
				rect = rect.expand(point)
		_register_bounds(id, rect)
		fill_parts[id] = _packed_parts(land_cache.get(id, water_cache.get(id, raw[id])))
	render_triangles = scenario.get("render_triangles", {})
	var triangle_path := str(scenario.get("render_triangles_path", map_path.get_base_dir().path_join("render_triangles.json")))
	if render_triangles.is_empty() and FileAccess.file_exists(triangle_path):
		render_triangles = _read_json(triangle_path).get("triangles", {})
	return not outlines.is_empty()

func _register_bounds(id: String, rect: Rect2) -> void:
	bounds[id] = rect
	var province: Dictionary = provinces[id]
	centers[id] = Vector2(float(province.get("x", rect.get_center().x)), float(province.get("y", rect.get_center().y)))
	for y in range(floori(rect.position.y / GRID_SIZE), floori(rect.end.y / GRID_SIZE) + 1):
		for x in range(floori(rect.position.x / GRID_SIZE), floori(rect.end.x / GRID_SIZE) + 1):
			var cell := Vector2i(x, y)
			if not cells.has(cell):
				cells[cell] = []
			cells[cell].append(id)

func _load_binary_geometry(path: String) -> bool:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		errors.append("Missing original binary geometry: " + path)
		return false
	file.big_endian = false
	# FileAccess.get_length() can seek and restore the cursor on Windows.
	# Read it once per file instead of repeating it for thousands of rings.
	var length := file.get_length()
	if length < 12 or file.get_buffer(4).get_string_from_ascii() != "WCGM" or file.get_32() != 1:
		errors.append("Unsupported map geometry binary: " + path)
		return false
	for id: Variant in provinces:
		province_ids.append(str(id))
	province_ids.sort()
	if file.get_32() != province_ids.size():
		errors.append("Binary geometry and scenario province counts differ.")
		return false
	for id: String in province_ids:
		if file.get_position() + 4 > length:
			return _binary_truncated(path)
		var ring_count := file.get_32()
		var rings: Array[PackedFloat64Array] = []
		var min_x := INF
		var min_y := INF
		var max_x := -INF
		var max_y := -INF
		for _ring in range(ring_count):
			if file.get_position() + 4 > length:
				return _binary_truncated(path)
			var count := file.get_32()
			if count * 16 > length - file.get_position():
				return _binary_truncated(path)
			var coordinates := file.get_buffer(count * 16).to_float64_array()
			if count < 3:
				continue
			rings.append(coordinates)
			outline_point_count += count
			for index in range(0, coordinates.size(), 2):
				min_x = minf(min_x, coordinates[index])
				min_y = minf(min_y, coordinates[index + 1])
				max_x = maxf(max_x, coordinates[index])
				max_y = maxf(max_y, coordinates[index + 1])
		if rings.is_empty():
			errors.append("No original outline parts for " + id)
			return false
		precise_outlines[id] = rings
		_register_bounds(id, Rect2(Vector2(min_x, min_y), Vector2(max_x - min_x, max_y - min_y)))
		if file.get_position() + 4 > length:
			return _binary_truncated(path)
		var count := file.get_32()
		if count % 3 != 0 or count * 8 > length - file.get_position():
			return _binary_truncated(path)
		packed_triangles[id] = file.get_buffer(count * 8).to_vector2_array()
		triangle_vertex_count += count
	if file.get_position() != length or file.get_length() != length:
		errors.append("Unexpected trailing binary geometry data: " + path)
		return false
	binary_geometry = true
	return true

func _load_binary_borders(path: String) -> bool:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() % 24 != 0:
		errors.append("Missing or invalid original binary borders: " + path)
		return false
	border_rows = file.get_buffer(file.get_length()).to_float32_array()
	return true

func _binary_truncated(path: String) -> bool:
	errors.append("Truncated or invalid original geometry binary: " + path)
	return false

func _read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		errors.append("Missing original scenario data: " + path)
		return {}
	var parser := JSON.new()
	var status := parser.parse(FileAccess.get_file_as_string(path))
	if status != OK or not parser.data is Dictionary:
		errors.append("Invalid scenario JSON: " + path)
		return {}
	return parser.data

func _packed_parts(source: Array) -> Array[PackedVector2Array]:
	var result: Array[PackedVector2Array] = []
	for ring: Array in source:
		var points := PackedVector2Array()
		for pair: Array in ring:
			var point := Vector2(float(pair[0]), float(pair[1]))
			if points.is_empty() or points[-1] != point:
				points.append(point)
		if points.size() > 2 and points[0] == points[-1]:
			points.remove_at(points.size() - 1)
		if points.size() >= 3:
			result.append(points)
	return result

func is_water(id: String) -> bool:
	var province: Dictionary = provinces.get(id, {})
	return bool(province.get("water", false)) or str(province.get("terrain", "")) in ["Sea Zone", "Ocean"]

func set_province_control(id: String, field: String, value: String) -> bool:
	if not provinces.has(id):
		return false
	var row: Dictionary = provinces[id]
	if str(row.get(field, "")) == value:
		return false
	if is_same(row, scenario.get("provinces", {}).get(id)):
		row = row.duplicate()
		provinces[id] = row
	row[field] = value
	return true

func owner(id: String) -> String:
	return str(provinces.get(id, {}).get("owner", "Neutral"))

func controller(id: String) -> String:
	return str(provinces.get(id, {}).get("controller", owner(id)))

func country_color(tag: String) -> Color:
	if countries.get(tag,{}).has("formed_color"): return Color(str(countries[tag].formed_color))
	if _political_colors.has(tag): return _political_colors[tag]
	var value: Variant = countries.get(tag, {}).get("color", "#858585")
	if value is Array and value.size() >= 3:
		return Color(float(value[0]), float(value[1]), float(value[2]), 1.0)
	return Color.from_string(str(value), Color("#858585"))

func flag(tag: String) -> Texture2D:
	if not flag_cache.has(tag):
		var path := str(countries.get(tag, {}).get("flag_texture", "res://Assets/flags/countries/" + tag + ".png"))
		flag_cache[tag] = load_texture(path)
	return flag_cache[tag] as Texture2D

func load_texture(path: String) -> Texture2D:
	path = preload("res://ui/asset_paths.gd").canonical(path)
	if path.begins_with("res://Assets/flags/"):return preload("res://ui/flag_art.gd").texture(path)
	if path.is_empty():
		return null
	# Normal editor/export builds use imported textures. Direct source launches
	# also work before the editor's import pass, using the exact same source PNG.
	if ResourceLoader.exists(path):
		var resource: Resource = load(path)
		if resource is Texture2D:
			return resource as Texture2D
	if FileAccess.file_exists(path):
		var image := Image.load_from_file(ProjectSettings.globalize_path(path))
		if image != null and not image.is_empty():
			return ImageTexture.create_from_image(image)
	return null

func _load_uncharted() -> bool:
	# Geographic backdrop only. Never allocate a location, owner, coast,
	# market, sea connection, pathfinding edge or visibility record.
	var mask := "korea"
	for pack: Dictionary in scenario.get("region_modules",[]):
		if pack.get("id","") in ["ming","frontier"]: mask = pack.id
	var source := _read_json("res://data/regions/%s/unknown_lands.json" % mask)
	if source.get("schema") != 1 or source.get("bounds",[]).size()!=4: return false
	var frame: Array = source.bounds
	uncharted_bounds = Rect2(frame[0],frame[1],frame[2],frame[3])
	uncharted_rings = _packed_parts(source.rings)
	var points: Array = source.triangles
	if points.is_empty() or points.size()%3 != 0: return false
	uncharted_vertices.resize(points.size())
	for i in points.size():
		uncharted_vertices[i] = Vector2(points[i][0],points[i][1])
		if i%3 != 2: continue
		var tri := Rect2(uncharted_vertices[i],Vector2.ZERO)
		tri = tri.expand(uncharted_vertices[i-1]).expand(uncharted_vertices[i-2])
		if not world_rect.intersects(tri,true): continue
		tri = world_rect.intersection(tri)
		for x in range(floori(tri.position.x/GRID_SIZE),floori(tri.end.x/GRID_SIZE)+1):
			for y in range(floori(tri.position.y/GRID_SIZE),floori(tri.end.y/GRID_SIZE)+1):
				var cell := Vector2i(x,y)
				if not _uncharted_cells.has(cell): _uncharted_cells[cell]=[]
				_uncharted_cells[cell].append(i)
	return true

func is_uncharted(point: Vector2) -> bool:
	if uncharted_vertices.is_empty(): return false
	var cell := Vector2i(floori(point.x/GRID_SIZE),floori(point.y/GRID_SIZE))
	for i: int in _uncharted_cells.get(cell,[]):
		if Geometry2D.point_is_inside_triangle(point,uncharted_vertices[i-2],uncharted_vertices[i-1],uncharted_vertices[i]): return true
	return false

func pick(point: Vector2, include_water := true) -> String:
	var candidates: Array = cells.get(Vector2i(floori(point.x / GRID_SIZE), floori(point.y / GRID_SIZE)), [])
	# Preserve the original renderer's hit rule: land wins overlapping sea parts;
	# later sorted province IDs win ties. Never substitute nearest-centre picking.
	for water_pass in [false, true]:
		if water_pass and (not include_water or is_uncharted(point)): return ""
		for index in range(candidates.size() - 1, -1, -1):
			var id: String = candidates[index]
			if is_water(id) != water_pass:
				continue
			var rect: Rect2 = bounds[id]
			if not rect.grow(0.001).has_point(point):
				continue
			if precise_outlines.has(id):
				for ring: PackedFloat64Array in precise_outlines[id]:
					if _contains_precise(point, ring):
						return id if int(visibility.get(id,2))>0 else ""
			else:
				for ring: PackedVector2Array in outlines.get(id, []):
					if Geometry2D.is_point_in_polygon(point, ring):
						return id if int(visibility.get(id,2))>0 else ""
	return ""

func _contains_precise(point: Vector2, ring: PackedFloat64Array) -> bool:
	var inside := false
	var x := float(point.x)
	var y := float(point.y)
	var size := ring.size()
	for index in range(0, size, 2):
		var next := (index + 2) % size
		var ax := ring[index]
		var ay := ring[index + 1]
		var bx := ring[next]
		var by := ring[next + 1]
		var cross := (x - ax) * (by - ay) - (y - ay) * (bx - ax)
		if absf(cross) < 0.000000001 and minf(ax, bx) - 0.000000001 <= x and x <= maxf(ax, bx) + 0.000000001 and minf(ay, by) - 0.000000001 <= y and y <= maxf(ay, by) + 0.000000001:
			return true
		if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
			inside = not inside
	return inside
