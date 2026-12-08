extends Control
const MapData = preload("res://map/map_data.gd")
const MARKER_SHADER = preload("res://map/marker_sprite.gdshader")
## Screen-space retained overlay layer: original PNG sprites/flags, original
## plaque arrangement, province/country text, and explicit simulation routes.

var map_view: Control
var data: MapData
var armies: Array = []
var player_tag := ""
var show_country_names := false
var show_province_names := false
var show_locations := true
var show_capitals := true
var show_armies := true
var font: Font
var sprite_cache: Dictionary = {}
var country_centers: Dictionary = {}
var army_hit_boxes: Array = []
var location_batch: MeshInstance2D
var capital_batch: MeshInstance2D

func configure(view: Control, value: MapData) -> void:
	map_view = view
	data = value
	# The original overlay sprite builder uses the Windows Arial system font.
	var system_font := SystemFont.new()
	system_font.font_names = PackedStringArray(["Arial"])
	font = system_font
	var font_path := str(data.scenario.get("font_path", ""))
	if not font_path.is_empty() and ResourceLoader.exists(font_path):
		font = load(font_path) as Font
	for kind: String in ["location", "capital", "fort", "battle", "siege", "contact"]:
		var path := "res://assets/graphics_lab/" + kind + ".png"
		var texture := data.load_texture(path)
		if texture != null:
			sprite_cache[kind] = texture
	rebuild_country_centers()
	rebuild_markers()
	queue_redraw()

func rebuild_markers() -> void:
	# Locations and capitals have fixed pixel sizes. Retain their quads and let
	# a vertex shader move them with the camera, instead of rebuilding thousands
	# of individual Canvas draw commands for every mouse movement.
	for item: MeshInstance2D in [location_batch, capital_batch]:
		if is_instance_valid(item):
			remove_child(item)
			item.queue_free()
	location_batch = null
	capital_batch = null
	var points := PackedVector2Array()
	var colors := PackedColorArray()
	if sprite_cache.has("location"):
		for id: String in data.province_ids:
			if data.is_water(id) or int(data.visibility.get(id, 2)) < 2:
				continue
			points.append(data.centers[id])
			colors.append(data.country_color(data.owner(id)))
		location_batch = _marker_batch("Locations", points, colors, "location", 5.0)
	points.clear()
	colors.clear()
	if sprite_cache.has("capital"):
		for tag: String in data.countries:
			var country: Dictionary = data.countries[tag]
			var id := str(country.get("capital", country.get("capital_province", "")))
			if not data.centers.has(id) or int(data.visibility.get(id, 2)) < 2:
				continue
			points.append(data.centers[id])
			colors.append(Color(1.0, 0.83, 0.3))
		capital_batch = _marker_batch("Capitals", points, colors, "capital", 9.0)
	update_camera()

func _marker_batch(label: String, points: PackedVector2Array, colors: PackedColorArray, kind: String, pixels: float) -> MeshInstance2D:
	if points.is_empty():
		return null
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var tint := PackedColorArray()
	var indices := PackedInt32Array()
	vertices.resize(points.size() * 4)
	uvs.resize(points.size() * 4)
	tint.resize(points.size() * 4)
	indices.resize(points.size() * 6)
	var corners := PackedVector2Array([Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE])
	for index in range(points.size()):
		var vertex := index * 4
		for corner in range(4):
			vertices[vertex + corner] = points[index]
			uvs[vertex + corner] = corners[corner]
			tint[vertex + corner] = colors[index]
		var triangle := index * 6
		for offset in range(6):
			indices[triangle + offset] = vertex + [0, 1, 2, 2, 1, 3][offset]
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = tint
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	# The shader moves world-coordinate vertices into screen space. Its AABB
	# must cover the viewport as well as the original map-coordinate extent.
	mesh.custom_aabb = AABB(Vector3(-1000000, -1000000, -1), Vector3(2000000, 2000000, 2))
	var material := ShaderMaterial.new()
	material.shader = MARKER_SHADER
	material.set_shader_parameter("sprite_size", pixels)
	var item := MeshInstance2D.new()
	item.name = label
	item.mesh = mesh
	item.texture = sprite_cache[kind]
	item.material = material
	item.show_behind_parent = true
	add_child(item)
	return item

func update_camera() -> void:
	for item: MeshInstance2D in [location_batch, capital_batch]:
		if is_instance_valid(item):
			var material := item.material as ShaderMaterial
			material.set_shader_parameter("map_zoom", map_view.zoom)
			material.set_shader_parameter("map_offset", map_view.offset)
	if is_instance_valid(location_batch):
		location_batch.visible = show_locations
	if is_instance_valid(capital_batch):
		capital_batch.visible = show_capitals

func rebuild_country_centers() -> void:
	country_centers.clear()
	for id: String in data.province_ids:
		if data.is_water(id) or int(data.visibility.get(id, 2)) == 0:
			continue
		var tag := data.owner(id)
		if tag.to_lower() in ["neutral", "unknown", ""]:
			continue
		if not country_centers.has(tag):
			country_centers[tag] = {"sum": Vector2.ZERO, "count": 0}
		country_centers[tag]["sum"] += data.centers[id]
		country_centers[tag]["count"] += 1

func _point(id: String) -> Vector2:
	return map_view.world_to_screen(data.centers.get(id, Vector2.ZERO))

func _on_screen(point: Vector2, margin: float = 25.0) -> bool:
	return Rect2(Vector2.ZERO, size).grow(margin).has_point(point)

func _draw_label(text: String, point: Vector2, color: Color, font_size: int = 11) -> void:
	if font == null or text.is_empty():
		return
	var dimensions := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
	var baseline := point + Vector2(-dimensions.x / 2.0, font.get_ascent(font_size) / 2.0)
	draw_string_outline(font, baseline, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, 2, Color("#16232d"))
	draw_string(font, baseline, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, color)

func _sprite(kind: String, point: Vector2, pixels: float, color: Color) -> void:
	if sprite_cache.has(kind):
		draw_texture_rect(sprite_cache[kind], Rect2(point - Vector2.ONE * pixels / 2.0, Vector2.ONE * pixels), false, color)
	elif kind == "location":
		draw_circle(point, pixels / 2.0, color)
		draw_arc(point, pixels / 2.0, 0, TAU, 12, Color("#17232b"), 0.7, true)

func _draw() -> void:
	army_hit_boxes.clear()
	if data == null or map_view == null:
		return
	if (show_locations and not sprite_cache.has("location")) or show_province_names:
		for id: String in data.province_ids:
			if data.is_water(id) or int(data.visibility.get(id, 2)) < 2:
				continue
			var point := _point(id)
			if not _on_screen(point):
				continue
			if show_locations and not sprite_cache.has("location"):
				_sprite("location", point, 5.0, data.country_color(data.owner(id)))
			if show_province_names and map_view.zoom >= 0.55:
				_draw_label(str(data.provinces[id].get("name", id)), point + Vector2(0, 10), Color(0.82, 0.88, 0.9), 11)
	if show_country_names:
		for tag: String in country_centers:
			var value: Dictionary = country_centers[tag]
			var point: Vector2 = map_view.world_to_screen(value["sum"] / float(value["count"]))
			if _on_screen(point):
				var name := str(data.countries.get(tag, {}).get("short_name", data.countries.get(tag, {}).get("name", tag)))
				_draw_label(name, point, Color(0.88, 0.9, 0.88), 15)
	if show_capitals and not sprite_cache.has("capital"):
		_draw_capitals()
	if show_armies:
		_draw_armies()

func _draw_capitals() -> void:
	for tag: String in data.countries:
		var country: Dictionary = data.countries[tag]
		var id := str(country.get("capital", country.get("capital_province", "")))
		if not data.centers.has(id) or int(data.visibility.get(id, 2)) < 2:
			continue
		var point := _point(id)
		if _on_screen(point):
			_sprite("capital", point, 9.0, Color(1.0, 0.83, 0.3))

func _draw_armies() -> void:
	var stack_counts: Dictionary = {}
	for army: Dictionary in armies:
		var id := str(army.get("province", army.get("location", "")))
		if not data.centers.has(id) or int(data.visibility.get(id, 2)) < 2:
			continue
		var tag := str(army.get("owner", "Neutral"))
		var friendly := tag == player_tag or bool(army.get("friendly", false))
		var enemy := bool(army.get("hostile", false))
		var relation_color := Color(0.22, 0.85, 0.38) if friendly else Color(0.95, 0.18, 0.16) if enemy else Color(0.63, 0.65, 0.68)
		var point := _point(id)
		var scale_factor := sqrt(map_view.zoom)
		point.y += float(stack_counts.get(id, 0)) * 10.8 * scale_factor
		stack_counts[id] = int(stack_counts.get(id, 0)) + 1
		_draw_route(army, point, relation_color)
		if not _on_screen(point, 70.0):
			continue
		var detailed := friendly or bool(army.get("known_strength", false))
		var text := "%0.1fk" % (float(army.get("men", 0)) / 1000.0) if detailed else "??"
		text = str(army.get("label", text)).replace(".", ",")
		var width := (10.0 + maxf(24.0, 6.0 * text.length()) + 1.75) * 0.6 * scale_factor
		var height := 10.5 * 0.6 * scale_factor
		var rect := Rect2(point - Vector2(width, height) / 2.0, Vector2(width, height))
		var flag_width := height * 30.0 / 42.0
		draw_rect(rect, Color("#d9dbd8"))
		var flag := data.flag(tag)
		if flag != null:
			draw_texture_rect(flag, Rect2(rect.position, Vector2(flag_width, height)), false)
		var morale := clampf(float(army.get("morale", 1.0)), 0.0, 1.0)
		var bar_width := height * 1.75 / 10.5
		var bar := Rect2(rect.end - Vector2(bar_width, height), Vector2(bar_width, height))
		draw_rect(bar, Color(220.0 * (1.0 - morale) / 255.0, (80.0 + 160.0 * morale) / 255.0, 64.0 / 255.0))
		draw_rect(rect, Color("#111111"), false, 1.0)
		var font_size := maxi(1, int(height * 27.0 / 42.0))
		var text_size := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
		var label_center := rect.position + Vector2(flag_width + (width - flag_width - bar_width) / 2.0, height / 2.0)
		draw_string(font, label_center + Vector2(-text_size.x / 2.0, font.get_ascent(font_size) / 2.0 - 1), text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, Color("#111111"))
		if bool(army.get("selected", false)):
			draw_rect(rect.grow(2.0), relation_color, false, 2.0)
		army_hit_boxes.append({"rect": rect.grow(3.0), "id": str(army.get("id", ""))})

func _draw_route(army: Dictionary, start: Vector2, color: Color) -> void:
	var route: Array = army.get("route", [])
	if route.is_empty() and army.has("target"):
		route = [army["target"]]
	if route.is_empty():
		return
	var points := PackedVector2Array([start])
	for id: Variant in route:
		if not data.centers.has(str(id)) or int(data.visibility.get(str(id), 2)) == 0:
			break
		points.append(_point(str(id)))
	if points.size() > 1:
		draw_polyline(points, color, 3.0, true)
		var direction := (points[-1] - points[-2]).normalized()
		var end := points[-1]
		var normal := direction.orthogonal()
		draw_colored_polygon(PackedVector2Array([end, end - direction * 11.0 + normal * 5.0, end - direction * 11.0 - normal * 5.0]), color)

func pick_army(point: Vector2) -> String:
	for index in range(army_hit_boxes.size() - 1, -1, -1):
		var entry: Dictionary = army_hit_boxes[index]
		if entry["rect"].has_point(point):
			return entry["id"]
	return ""
