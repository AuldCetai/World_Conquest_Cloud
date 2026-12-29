extends Node2D
## One inspectable retained mesh per province. Pan/zoom only changes the parent
## transform; meshes are never recreated for camera motion or ownership changes.

const FILL_SHADER = preload("res://map/political_fill.gdshader")
const MapData = preload("res://map/map_data.gd")
const LoadBudget = preload("res://map/map_load_budget.gd")
var data: MapData
var natural_background: Texture2D
var province_meshes: Dictionary = {}
# Province tint is per CanvasItem. The shader parameters are shared by all
# unoccupied provinces, and by occupations with the same controller tint.
var _plain: ShaderMaterial
var _thematic: ShaderMaterial
var _occupied := {}
# The large East Asia chart keeps the original meshes for picking, inspection
# and single-province highlights. Render the paint in spatial groups instead
# of submitting a draw call for every visible village on the continent.
const PAINT_TILE := 1024.0
const BATCH_MINIMUM := 512
var _paint_index := {}
var _paint_image: Image
var _paint_texture: ImageTexture
var _paint_material: ShaderMaterial
var _paint_width := 1
var _market_colors := {}
var _faith_colors := {}
var invalid_parts := 0
var mode := "Political"
var mode_values: Dictionary = {}
var goods_colors: Dictionary = {}
var religion_colors: Dictionary = {}

func configure(value: MapData, budget: LoadBudget = null) -> void:
	data = value
	visible = true
	goods_colors = _catalog_colors("res://data/content/trade_goods.json")
	religion_colors = _catalog_colors("res://data/content/religion_colors.json")
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	province_meshes.clear()
	_occupied.clear()
	_market_colors.clear()
	_faith_colors.clear()
	_plain = _make_fill(false)
	_thematic = _make_fill(true)
	_paint_index.clear()
	_paint_image = null
	_paint_material = null
	_paint_texture = null
	var tiles := {}
	var details: Node2D
	if _natural() and data.packed_triangles.size() >= BATCH_MINIMUM:
		_paint_width = 1
		while _paint_width * _paint_width < data.province_ids.size():
			_paint_width *= 2
		# The lower half stores controller colours. Transparent means no
		# occupation; paint and hatching always update in the same upload.
		_paint_image = Image.create_empty(_paint_width, _paint_width*2, false, Image.FORMAT_RGBA8)
		_paint_image.fill(Color.TRANSPARENT)
		_paint_texture = ImageTexture.create_from_image(_paint_image)
		_paint_material = _plain.duplicate()
		_paint_material.set_shader_parameter("tiled_paint", true)
		_paint_material.set_shader_parameter("province_palette", _paint_texture)
		details = Node2D.new()
		details.name = "ProvinceDetails"
		details.visible = false
		add_child(details)
	data.meshes.clear()
	invalid_parts = 0
	for index in range(data.province_ids.size()):
		if budget != null and index % 32 == 0:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return
		var id: String = data.province_ids[index]
		var mesh: ArrayMesh
		if data.packed_triangles.has(id):
			var points: PackedVector2Array = data.packed_triangles[id]
			if points.is_empty():
				continue
			var packed_arrays: Array = []
			packed_arrays.resize(Mesh.ARRAY_MAX)
			packed_arrays[Mesh.ARRAY_VERTEX] = points
			mesh = ArrayMesh.new()
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, packed_arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		else:
			mesh = _json_mesh(id)
		if mesh == null:
			continue
		data.meshes[id] = mesh
		if data.is_water(id):
			continue
		var item := MeshInstance2D.new()
		item.name = id.replace("-", "_")
		item.mesh = mesh
		item.set_meta("province_id", id)
		item.material = _plain
		if details != null and data.packed_triangles.has(id) and data.centers.has(id):
			details.add_child(item)
			var tile := Vector2i((Vector2(data.centers[id]) / PAINT_TILE).floor())
			if not tiles.has(tile): tiles[tile] = []
			tiles[tile].append(id)
			_paint_index[id] = Vector2i(index % _paint_width, index / _paint_width)
		else:
			add_child(item)
		province_meshes[id] = item
	for tile: Vector2i in tiles:
		if budget != null:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled: return
		_add_paint_tile(tiles[tile])
	# Uploaded meshes serve fills, highlights and fog. Release the transient
	# binary triangle arrays rather than retaining a second CPU geometry copy.
	data.packed_triangles.clear()
	await refresh(PackedStringArray(), budget)

func _add_paint_tile(ids: Array) -> void:
	var vertices := PackedVector2Array()
	var coords := PackedVector2Array()
	var block := PackedVector2Array()
	var dimensions := Vector2(_paint_width, _paint_width * 2)
	for id: String in ids:
		var points: PackedVector2Array = data.packed_triangles[id]
		vertices.append_array(points)
		block.resize(points.size())
		block.fill((Vector2(_paint_index[id]) + Vector2(0.5, 0.5)) / dimensions)
		coords.append_array(block)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = coords
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var item := MeshInstance2D.new()
	item.mesh = mesh
	item.material = _paint_material
	add_child(item)

func _json_mesh(id: String) -> ArrayMesh:
	var vertices := PackedVector3Array()
	var indices := PackedInt32Array()
	if data.render_triangles.has(id):
		for pair: Array in data.render_triangles[id]:
			indices.append(vertices.size())
			vertices.append(Vector3(float(pair[0]), float(pair[1]), 0.0))
	else:
		for part: PackedVector2Array in data.fill_parts.get(id, []):
			var triangles := Geometry2D.triangulate_polygon(part)
			if triangles.is_empty():
				invalid_parts += 1
				continue
			var start := vertices.size()
			for point: Vector2 in part:
				vertices.append(Vector3(point.x, point.y, 0.0))
			for index: int in triangles:
				indices.append(start + index)
	if indices.is_empty():
		return null
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh

func _make_fill(thematic: bool) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = FILL_SHADER
	material.set_shader_parameter("map_dimensions", data.map_size)
	material.set_shader_parameter("has_background", data.background != null)
	if data.background != null:
		material.set_shader_parameter("terrain_background", data.background)
	material.set_shader_parameter("natural_political", _natural() and not thematic)
	material.set_shader_parameter("occupied", false)
	material.set_shader_parameter("relief_strength", 0.0 if thematic else 0.78)
	material.set_shader_parameter("political_opacity", 0.72)
	return material

func _natural() -> bool:
	return natural_background != null and data.scenario.get("id","") == "japan_1400"

func _occupation(tint: Color) -> ShaderMaterial:
	if not _occupied.has(tint):
		var material: ShaderMaterial = _plain.duplicate()
		material.set_shader_parameter("occupied", true)
		material.set_shader_parameter("controller_color", tint)
		_occupied[tint] = material
	return _occupied[tint]

func refresh(changed_ids: PackedStringArray = PackedStringArray(), budget: LoadBudget = null) -> void:
	if data == null:
		return
	# Refresh colours behind the active view without making hidden fills visible.
	var thematic := mode not in ["Political", "Provinces"]
	var natural := _natural()
	var targets: Variant = province_meshes if changed_ids.is_empty() else changed_ids
	var index := 0
	var palette_dirty := false
	if _paint_material != null:
		_paint_material.set_shader_parameter("natural_political", not thematic)
		_paint_material.set_shader_parameter("relief_strength", 0.0 if thematic else 0.78)
	for id: String in targets:
		if budget != null:
			if index % 64 == 0:
				await budget.yield_if_needed(get_tree())
				if budget.cancelled:
					return
			index += 1
		if not province_meshes.has(id):
			continue
		var item: MeshInstance2D = province_meshes[id]
		var material := _thematic
		var color: Color
		var occupier := Color.TRANSPARENT
		if thematic:
			color = _color_for_mode(id)
			color.a = 1.0
		else:
			var owner := data.owner(id)
			var control := data.controller(id)
			var neutral := owner.to_lower() == "neutral"
			color = data.country_color(owner)
			if mode == "Provinces": color.a = .32 if neutral else .72
			elif natural: color.a = .11 if neutral else .38
			else: color.a = .20 if neutral else .62
			if mode == "Political" and not neutral and _chinese_owner(owner):
				color.a = .62 if natural else .78
			material = _plain
			if control != owner:
				var tint := data.country_color(control)
				tint.a = color.a
				material = _occupation(tint)
				occupier = tint
		if _paint_index.has(id):
			var pixel: Vector2i = _paint_index[id]
			_paint_image.set_pixelv(pixel, color)
			_paint_image.set_pixel(pixel.x, pixel.y + _paint_width, occupier)
			palette_dirty = true
		if item.modulate != color: item.modulate = color
		if item.material != material: item.material = material
	if palette_dirty:
		_paint_texture.update(_paint_image)


func _catalog_colors(path: String) -> Dictionary:
	var source = JSON.parse_string(FileAccess.get_file_as_string(path))
	return source.get("colors", {}) if source is Dictionary else {}


func _color_for_mode(id: String) -> Color:
	var p: Dictionary = data.provinces[id]
	if p.get("impassable", false):
		return Color("#50524e")
	var value := str(mode_values.get(id, ""))
	if mode == "Roads" and value.is_empty():
		var tier := int(p.get("road_upgrade",0))
		var dev := 0.0
		for n: Variant in p.get("development",{}).values(): dev += float(n)
		return Color("#a568d5" if tier==2 else "#e1ac36" if tier==1 else "#63b5ce" if dev>=6 else "#977550")
	if mode == "Terrain":
		return Color({"Marshland": "#5d9691", "Savanna": "#c2b36a", "Plains": "#b9c78a", "Mountains": "#8c8174",
			"Highlands": "#8e9b61", "Hills": "#a7a06c", "Desert": "#d6b66b"}.get(p.terrain, "#9ca3af"))
	if mode == "Vegetation":
		return Color({"Forest":"#426e4d","Jungle":"#25543a","Grassland":"#9fb96b","Farmlands":"#cfb26b","Sparse":"#c4ba91","Shrubland":"#8d9f72","Tundra":"#b3c5c6","Wetland":"#639893","None":"#c8c0aa"}.get(str(p.get("vegetation","None")),"#808080"))
	if mode == "Trade goods":
		return Color(goods_colors.get(p.get("resource", "none"), "#55594e"))
	if mode == "Areas":
		var area: Dictionary = data.scenario.get("areas", {}).get(p.get("area", p.get("area_id", "")), {})
		return Color(area.get("color", p.get("area_color", "#596579")))
	if mode == "Regions":
		return Color(p.get("region_color", "#596579"))
	if mode == "Markets":
		var hub: String = p.get("market", "")
		if hub.is_empty(): return Color("#697482")
		if not _market_colors.has(hub):
			_market_colors[hub] = Color.from_hsv(float(hub.sha256_text().left(8).hex_to_int()) / 4294967295.0, 0.45, 0.82)
		return _market_colors[hub]
	if mode == "Local Culture":
		if value.is_empty(): value = _dominant(p.get("demographics", {}).get("cultures", {}))
		var palette := ["#d97706", "#0d9488", "#7c3aed", "#dc2626", "#2563eb", "#65a30d"]
		var code := 0
		for i in range(value.length()): code += value.unicode_at(i)
		return Color(palette[code % palette.size()])
	if mode == "Religion":
		if value.is_empty(): value = _dominant(p.get("demographics", {}).get("religions", {}))
		if religion_colors.has(value): return Color(religion_colors[value])
		if not _faith_colors.has(value):
			_faith_colors[value] = Color.from_hsv(float(value.sha256_text().left(8).hex_to_int()) / 4294967296.0, 0.6, 0.8)
		return _faith_colors[value]
	return Color(value) if value.begins_with("#") else Color("#596579")


func _dominant(parts: Dictionary) -> String:
	var dominant := "Unknown"
	var high := 0.0
	for key in parts:
		if float(parts[key]) > high:
			high = float(parts[key])
			dominant = str(key)
	return dominant

func _chinese_owner(tag: String) -> bool:
	var country: Dictionary = data.countries.get(tag, {})
	if country.get("region_pack", "") == "ming": return true
	var capital: String = str(country.get("capital", ""))
	return data.provinces.get(capital, {}).get("region_pack", "") == "ming"
