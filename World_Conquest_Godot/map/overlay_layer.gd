extends Control
const MapData = preload("res://map/map_data.gd")
const LoadBudget = preload("res://map/map_load_budget.gd")
const StaticLabels = preload("res://map/static_location_labels.gd")
const MARKER_SHADER = preload("res://map/marker_sprite.gdshader")
## Screen-space retained overlay layer: original PNG sprites/flags, original
## plaque arrangement, province/country text, and explicit simulation routes.

var selection_box := Rect2()
var map_view: Control
var data: MapData
var armies: Array = []
var player_tag := ""
var show_country_names := false
var show_locations := true
var show_capitals := true
var show_armies := true
var font: Font
var sprite_cache: Dictionary = {}
var country_centers: Dictionary = {}
var label_mode := "Political"
var static_labels = StaticLabels.new()
var _static_label_budget: LoadBudget
var country_label_builds := 0
var country_layout_jobs := 0
var _country_cache: Dictionary = {}
var _previous_owners: Dictionary = {}
var country_layout = preload("res://map/country_label_layout.gd").new()
var tactical_records: Array = []
var goods_records: Array = []
var market_records: Array = []
var goods_textures: Dictionary = {}
var _label_rings: Dictionary = {}
var country_label_layout_us := 0
var label_outline_bytes := 0
var battle_hit_boxes: Array = []
var army_hit_boxes: Array = []
var location_batch: MeshInstance2D
var capital_batch: MeshInstance2D

func configure(view: Control, value: MapData, budget: LoadBudget = null) -> void:
	map_view = view
	data = value
	_reset_static_labels()
	_country_cache.clear()
	_previous_owners.clear()
	_label_rings.clear()
	label_outline_bytes = 0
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
	build_economic_markers()
	await rebuild_country_centers(budget)
	if budget != null and budget.cancelled:
		return
	rebuild_markers()
	_request_static_labels()
	queue_redraw()

func _reset_static_labels() -> void:
	if _static_label_budget != null:
		_static_label_budget.cancelled = true
		_static_label_budget = null
	static_labels = StaticLabels.new()

func invalidate_static_labels() -> void:
	_reset_static_labels()
	_request_static_labels()

func set_label_mode(mode: String) -> void:
	label_mode = mode
	_request_static_labels()
	queue_redraw()

func _request_static_labels() -> void:
	if data == null or label_mode not in ["Provinces", "Areas"] or static_labels.builds != 0 or _static_label_budget != null:
		return
	_static_label_budget = LoadBudget.new()
	_build_static_labels.call_deferred(static_labels, _static_label_budget)

func _build_static_labels(labels, budget: LoadBudget) -> void:
	if budget.cancelled:
		return
	await labels.build(self, budget)
	if budget.cancelled:
		return
	_static_label_budget = null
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

func rebuild_country_centers(budget: LoadBudget = null) -> void:
	var layout_started := Time.get_ticks_usec()
	var paused_at_start := budget.paused_usec if budget != null else 0
	country_label_builds += 1
	country_centers.clear()
	country_layout.font = font
	country_layout.geometry = _label_rings
	country_layout.bounds = data.bounds
	var holdings: Dictionary = {}
	var dirty: Dictionary = {}
	for id: String in data.province_ids:
		if data.is_water(id): continue
		var tag := data.owner(id)
		var previous := str(_previous_owners.get(id, "Unknown"))
		if previous not in ["Unknown", ""] and tag not in ["Unknown", ""] and previous != tag:
			dirty[previous] = true; dirty[tag] = true
		_previous_owners[id] = tag
		if tag.to_lower() in ["neutral", "unknown", ""] or int(data.visibility.get(id, 2)) == 0: continue
		if not holdings.has(tag): holdings[tag] = []
		holdings[tag].append(id)
	for tag: String in _country_cache.keys():
		if not holdings.has(tag): _country_cache.erase(tag)
	for tag: String in holdings:
		if budget != null:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return
		var ids: Array = holdings[tag]
		var text := str(data.countries.get(tag, {}).get("short_name", data.countries.get(tag, {}).get("name", tag)))
		var cached: Dictionary = _country_cache.get(tag, {})
		# Discovery may enlarge support, but only a real ownership transfer may
		# move an already drawn name. Camera, control and fog never lay it out.
		var cached_ids: Array = cached.get("ids", [])
		if not dirty.has(tag) and cached.get("text") == text and (cached_ids == ids or cached_ids.all(func(id): return id in ids)):
			cached.ids = ids.duplicate()
			country_centers[tag] = cached.records
			continue
		for id: String in ids: _label_geometry(id)
		var remaining: Dictionary = {}
		for id: String in ids: remaining[id] = true
		var components: Array = []
		for start: String in ids:
			if not remaining.erase(start): continue
			var component: Array = [start]
			var index := 0
			var area := 0.0
			while index < component.size():
				for ring: PackedVector2Array in _label_geometry(component[index]): area += country_layout.area(ring)
				for neighbour: String in data.provinces[component[index]].get("neighbors", []):
					if remaining.has(neighbour): remaining.erase(neighbour); component.append(neighbour)
				index += 1
			components.append({"ids": component, "area": area})
		components.sort_custom(func(a, b): return a.area > b.area)
		var records: Array = []
		for component: Dictionary in components.slice(0, 2):
			if component.area < 4 or component.area < components[0].area * .2: continue
			country_layout_jobs += 1
			var record: Dictionary = country_layout.layout(text, component.ids)
			if record.is_empty(): continue
			if records.any(func(other): return other.bounds.intersects(record.bounds)): continue
			# Visibility is checked per glyph below; anchor ID is used by tools only.
			record["anchor"] = component.ids[0]
			record["owner"] = tag
			record["ids"] = component.ids
			# Cache glyph visibility support once; panning never repeats polygon
			# queries. Suppress the whole glyph if any part crosses unknown land.
			for glyph: Dictionary in record.glyphs:
				var box := Rect2(glyph.quad[0], Vector2.ZERO)
				for point: Vector2 in glyph.quad: box = box.expand(point)
				var support: Array = []
				for id: String in component.ids:
					if not box.intersects(data.bounds[id], true): continue
					for ring: PackedVector2Array in _label_geometry(id):
						var intersects := false
						for piece: PackedVector2Array in Geometry2D.intersect_polygons(glyph.quad, ring):
							if country_layout.area(piece) > .00001: intersects = true; break
						if intersects: support.append(id); break
				glyph["support"] = support
			records.append(record)
		country_centers[tag] = records
		_country_cache[tag] = {"ids": ids.duplicate(), "text": text, "records": records}
	country_label_layout_us = Time.get_ticks_usec() - layout_started
	if budget != null:
		country_label_layout_us -= budget.paused_usec - paused_at_start

func _label_geometry(id: String) -> Array:
	if not _label_rings.has(id):
		var rings: Array = data.outlines.get(id, []).duplicate()
		if rings.is_empty():
			for precise: PackedFloat64Array in data.precise_outlines.get(id, []):
				var ring := PackedVector2Array()
				ring.resize(precise.size() / 2)
				for index in range(ring.size()): ring[index] = Vector2(precise[index * 2], precise[index * 2 + 1])
				rings.append(ring)
		_label_rings[id] = rings
		for ring: PackedVector2Array in rings: label_outline_bytes += ring.size() * 8
	return _label_rings[id]

func _draw_cached_label(record: Dictionary) -> void:
	if map_view.zoom < float(record.minimum_zoom): return
	var point: Vector2 = map_view.world_to_screen(record.position)
	var zoom: float = map_view.zoom
	var scale_factor: float = zoom * float(record.font_scale)
	for glyph: Dictionary in record.glyphs:
		if glyph.support.is_empty() or glyph.support.any(func(id): return int(data.visibility.get(id, 0)) == 0): continue
		var screen: Vector2 = point + glyph.offset * zoom
		if not _on_screen(screen, 100): continue
		draw_set_transform(screen, glyph.angle, Vector2.ONE * scale_factor)
		draw_string_outline(font, glyph.baseline, glyph.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 48, 3, Color("#16232d"))
		draw_string(font, glyph.baseline, glyph.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 48, Color("#e1e6e1"))
	draw_set_transform(Vector2.ZERO)

func _point(id: String) -> Vector2:
	return map_view.world_to_screen(data.centers.get(id, Vector2.ZERO))

func build_economic_markers() -> void:
	goods_records.clear()
	market_records.clear()
	for id: String in data.province_ids:
		if data.is_water(id): continue
		var good := str(data.provinces[id].get("resource", "none"))
		if not goods_textures.has(good): goods_textures[good] = data.load_texture("res://assets/ui/goods/" + good + ".png")
		if goods_textures[good] != null: goods_records.append({"province": id, "good": good})
	for hub: String in data.scenario.get("market_centres", {}):
		var entry: Variant = data.scenario.market_centres[hub]
		var id := str(entry.get("province", entry.get("centre", ""))) if entry is Dictionary else str(entry)
		if data.centers.has(id): market_records.append({"province": id, "market": hub})

func _draw_tactical() -> void:
	battle_hit_boxes.clear()
	for record: Dictionary in tactical_records:
		var id := str(record.get("province", ""))
		if not data.centers.has(id) or int(data.visibility.get(id, 0)) < 2: continue
		var point := _point(id)
		var offset: Vector2 = {"fort": Vector2(-14, -12), "battle": Vector2(0, -20), "siege": Vector2(14, -12), "contact": Vector2(0, 14)}.get(record.kind, Vector2.ZERO)
		if _on_screen(point): _sprite(str(record.kind), point + offset, 16.0, Color.WHITE)
		if record.kind == "battle" and _on_screen(point):
			var flags: Array = record.get("flags",[])
			var rect := Rect2(point+Vector2(-42,-53),Vector2(84,26))
			draw_rect(rect,Color("#d9c89b")); draw_rect(rect,Color("#746b5c") if record.get("resolved",false) else Color("#9b352c"),false,2)
			for i in mini(3,flags.size()):
				var flag := data.flag(str(flags[i]))
				if flag != null: draw_texture_rect(flag,Rect2(rect.position+Vector2(3+i*26,3),Vector2(24,18)),false)
			battle_hit_boxes.append({"rect":rect,"province":id})
	if label_mode == "Trade goods":
		for record: Dictionary in goods_records:
			if int(data.visibility.get(record.province, 0)) < 1: continue
			var point := _point(record.province)
			if _on_screen(point): draw_texture_rect(goods_textures[record.good], Rect2(point - Vector2.ONE * 9, Vector2.ONE * 18), false)
	if label_mode == "Markets":
		for record: Dictionary in market_records:
			if int(data.visibility.get(record.province, 0)) < 1: continue
			var point := _point(record.province)
			if not _on_screen(point): continue
			draw_colored_polygon(PackedVector2Array([point + Vector2(0, -9), point + Vector2(9, 0), point + Vector2(0, 9), point + Vector2(-9, 0)]), Color("#e9c473"))
			draw_polyline(PackedVector2Array([point + Vector2(0, -9), point + Vector2(9, 0), point + Vector2(0, 9), point + Vector2(-9, 0), point + Vector2(0, -9)]), Color("#242b31"), 2.0, true)

func _on_screen(point: Vector2, margin: float = 25.0) -> bool:
	return Rect2(Vector2.ZERO, size).grow(margin).has_point(point)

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
	if show_locations and not sprite_cache.has("location"):
		for id: String in data.province_ids:
			if data.is_water(id) or int(data.visibility.get(id, 2)) < 2:
				continue
			var point := _point(id)
			if not _on_screen(point):
				continue
			if show_locations and not sprite_cache.has("location"):
				_sprite("location", point, 5.0, data.country_color(data.owner(id)))
	if show_country_names and label_mode in ["Political", "Ownership (polygons)", "Connections"]:
		for records: Array in country_centers.values():
			for record: Dictionary in records: _draw_cached_label(record)
	if label_mode == "Provinces" and map_view.zoom >= 4.0: static_labels.draw(self, static_labels.provinces)
	elif label_mode == "Areas" and map_view.zoom >= 2.0: static_labels.draw(self, static_labels.areas)
	if show_capitals and not sprite_cache.has("capital"):
		_draw_capitals()
	_draw_tactical()
	if show_armies:
		_draw_armies()
	if selection_box.has_area():
		draw_rect(selection_box, Color(0.3, 0.9, 0.5, 0.13))
		draw_rect(selection_box, Color(0.5, 1.0, 0.65, 0.9), false, 1.5)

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
		# A 1x zoom cap must still leave readable troop counts and click targets.
		var height := 18.0 * clampf(sqrt(map_view.zoom), 0.67, 1.0)
		var scale_factor := height / 10.5
		point.y += float(stack_counts.get(id, 0)) * (height + 3.0)
		stack_counts[id] = int(stack_counts.get(id, 0)) + 1
		_draw_route(army, point, relation_color)
		if not _on_screen(point, 70.0):
			continue
		var detailed := friendly or bool(army.get("known_strength", false))
		var text := "%0.1fk" % (float(army.get("men", 0)) / 1000.0) if detailed else "??"
		text = str(army.get("label", text)).replace(".", ",")
		var width := (10.0 + maxf(24.0, 6.0 * text.length()) + 1.75) * scale_factor
		var rect := Rect2(point - Vector2(width, height) / 2.0, Vector2(width, height))
		var flag_width := height * 30.0 / 42.0
		draw_rect(rect, Color("#d9efcf") if friendly else Color("#f6d2d2") if enemy else Color.WHITE)
		var flag := data.flag(tag)
		if flag != null:
			draw_texture_rect(flag, Rect2(rect.position, Vector2(flag_width, height)), false)
		var morale := clampf(float(army.get("morale", 1.0)), 0.0, 1.0)
		var bar_width := height * 1.75 / 10.5
		var bar := Rect2(rect.end - Vector2(bar_width, height), Vector2(bar_width, height))
		draw_rect(bar, Color(220.0 * (1.0 - morale) / 255.0, (80.0 + 160.0 * morale) / 255.0, 64.0 / 255.0) if detailed else Color("#9b9b94"))
		draw_rect(rect, Color("#111111"), false, 1.0)
		var font_size := maxi(8, int(height * 27.0 / 42.0))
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
		points = smooth_route(points)
		draw_polyline(points,Color(0.08,0.10,0.12,0.8),5.5,true)
		draw_polyline(points, color, 3.5, true)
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

func pick_battle(point: Vector2) -> String:
	for item: Dictionary in battle_hit_boxes:
		if item.rect.has_point(point): return str(item.province)
	return ""

static func smooth_route(points: PackedVector2Array) -> PackedVector2Array:
	if points.size()<2:return points
	if points.size()==2:
		var delta:=points[1]-points[0]
		var control: Vector2=(points[0]+points[1])*0.5+delta.normalized().orthogonal()*minf(14,delta.length()*0.08)
		var arc:=PackedVector2Array()
		for step in range(13):
			var t:=step/12.0
			arc.append(points[0]*(1-t)*(1-t)+control*2*(1-t)*t+points[1]*t*t)
		return arc
	var result:=PackedVector2Array([points[0]])
	for i in range(1,points.size()-1):
		var corner:=points[i]
		var before: Vector2=corner.lerp(points[i-1],0.2)
		var after: Vector2=corner.lerp(points[i+1],0.2)
		result.append(before)
		for step in range(1,9):
			var t:=step/8.0
			result.append(before*(1-t)*(1-t)+corner*2*(1-t)*t+after*t*t)
	result.append(points[-1]);return result
