extends Node2D
## One inspectable retained mesh per province. Pan/zoom only changes the parent
## transform; meshes are never recreated for camera motion or ownership changes.

const FILL_SHADER = preload("res://map/political_fill.gdshader")
const MapData = preload("res://map/map_data.gd")
const LoadBudget = preload("res://map/map_load_budget.gd")
var data: MapData
var natural_background: Texture2D
var province_meshes: Dictionary = {}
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
		var material := ShaderMaterial.new()
		material.shader = FILL_SHADER
		material.set_shader_parameter("map_dimensions", data.map_size)
		material.set_shader_parameter("has_background", data.background != null)
		if data.background != null:
			material.set_shader_parameter("terrain_background", data.background)
		item.material = material
		add_child(item)
		province_meshes[id] = item
	# Uploaded meshes serve fills, highlights and fog. Release the transient
	# binary triangle arrays rather than retaining a second CPU geometry copy.
	data.packed_triangles.clear()
	await refresh(PackedStringArray(), budget)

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

func refresh(changed_ids: PackedStringArray = PackedStringArray(), budget: LoadBudget = null) -> void:
	if data == null:
		return
	# Refresh colours behind the active view without making hidden fills visible.
	var targets: Variant = province_meshes if changed_ids.is_empty() else changed_ids
	var index := 0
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
		var thematic := mode not in ["Political", "Provinces"]
		var natural := natural_background != null and str(data.scenario.get("id", "")) == "japan_1400" and not thematic
		var color := _color_for_mode(id) if thematic else data.country_color(data.owner(id))
		color.a = 0.20 if data.owner(id).to_lower() == "neutral" else 0.62
		if natural: color.a = .11 if data.owner(id).to_lower() == "neutral" else .38
		if mode == "Provinces": color.a = .32 if data.owner(id).to_lower() == "neutral" else .72
		if thematic:
			color.a = 1.0
		item.modulate = color
		var material := item.material as ShaderMaterial
		material.set_shader_parameter("natural_political", natural)
		var occupied := not thematic and data.controller(id) != data.owner(id)
		var control := data.country_color(data.controller(id))
		control.a = color.a
		material.set_shader_parameter("occupied", occupied)
		material.set_shader_parameter("controller_color", control)
		material.set_shader_parameter("relief_strength", 0.0 if thematic or mode == "Ownership (polygons)" else 0.78)
		material.set_shader_parameter("political_opacity", 0.72)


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
		var area: Dictionary = data.scenario.get("areas", {}).get(p.get("area_id", ""), {})
		return Color(area.get("color", p.get("area_color", "#596579")))
	if mode == "Regions":
		return Color(p.get("region_color", "#596579"))
	if mode == "Markets":
		var hub: String = p.get("market", "")
		if hub.is_empty(): return Color("#697482")
		return Color.from_hsv(float(hub.sha256_text().left(8).hex_to_int()) / 4294967295.0, 0.45, 0.82)
	if mode == "Local Culture":
		if value.is_empty(): value = _dominant(p.get("demographics", {}).get("cultures", {}))
		var palette := ["#d97706", "#0d9488", "#7c3aed", "#dc2626", "#2563eb", "#65a30d"]
		var code := 0
		for i in range(value.length()): code += value.unicode_at(i)
		return Color(palette[code % palette.size()])
	if mode == "Religion":
		if value.is_empty(): value = _dominant(p.get("demographics", {}).get("religions", {}))
		if religion_colors.has(value): return Color(religion_colors[value])
		return Color.from_hsv(float(value.sha256_text().left(8).hex_to_int()) / 4294967296.0, 0.6, 0.8)
	return Color(value) if value.begins_with("#") else Color("#596579")


func _dominant(parts: Dictionary) -> String:
	var dominant := "Unknown"
	var high := 0.0
	for key in parts:
		if float(parts[key]) > high:
			high = float(parts[key])
			dominant = str(key)
	return dominant
