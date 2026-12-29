extends Node2D
const MapData = preload("res://map/map_data.gd")
const LoadBudget = preload("res://map/map_load_budget.gd")
const STROKE_SHADER = preload("res://map/border_stroke.gdshader")
const JAPAN_STROKE = preload("res://map/japan_border_stroke.gdshader")
const COUNTRY_CHUNK_EDGES := 4096
const PRELOAD_CHECK_EDGES := 2048
# Only static strokes are grouped spatially. Owner changes still touch
# precisely the chunks referenced by the shared-edge adjacency table.
const STROKE_TILE_SIZE := 1024.0
const STROKE_TILE_MIN := 8192
# At 24x this is < 0.024 screen pixels. Many shoreline intersections
# collapse to a point on conversion to float32. Retain the source edges
# for selection and adjacency; omit just the non-drawing GPU quads.
const MIN_EDGE_SQUARED := 0.000001
## Retained, shared-edge batches. Widths are measured in screen pixels.
const PROVINCE_WIDTH := 0.80
const COUNTRY_WIDTH := 1.95
var _physical_coast := false
var _japan := false
var _land_coverage: Texture2D
var _coast_batch: MeshInstance2D
var _province_batch: MeshInstance2D
var _provinces_only := false
var data: MapData
var edges: Array = []
var packed_edges := PackedFloat32Array()
var province_edge_indices: Dictionary = {}
var _province_index := {}
var _owner_signature := PackedStringArray()
var _water_signature := PackedByteArray()
var _country_edge_active := PackedByteArray()
var _country_batches: Dictionary = {}
var _country_chunk_lines: Dictionary = {}
var _has_batches := false
var province_lines := PackedVector2Array()
var nation_lines := PackedVector2Array()
var coast_lines := PackedVector2Array()
var water_lines := PackedVector2Array()
var stroke_batches: Array[MeshInstance2D] = []
var view_zoom := 1.0:
	set(value):
		if is_equal_approx(view_zoom, value):
			return
		view_zoom = value
		for item: MeshInstance2D in stroke_batches:
			(item.material as ShaderMaterial).set_shader_parameter("view_zoom", value)

func configure(value: MapData, budget: LoadBudget = null) -> void:
	data = value
	_japan = data.scenario.get("id") == "japan_1400"
	_land_coverage = data.load_texture("res://Assets/terrain/japan_1400_land_coverage.png") if _japan else null
	edges.clear()
	packed_edges = data.border_rows
	_owner_signature.clear()
	_water_signature.clear()
	_has_batches = false
	if packed_edges.is_empty():
		if not data.edges.is_empty():
			for row: Array in data.edges:
				var left := _province_id(row[4])
				var right := _province_id(row[5])
				edges.append([Vector2(float(row[0]), float(row[1])), Vector2(float(row[2]), float(row[3])), left, right])
		else:
			_build_original_segments()
	await _build_province_edge_indices(budget)
	if budget == null or not budget.cancelled:
		await rebuild(budget)

func segment_count() -> int:
	return packed_edges.size() / 6 if not packed_edges.is_empty() else edges.size()

func _build_province_edge_indices(budget: LoadBudget) -> void:
	province_edge_indices.clear()
	_province_index.clear()
	for i in data.province_ids.size():
		_province_index[data.province_ids[i]] = i
	if not packed_edges.is_empty():
		await _build_packed_edge_indices(budget)
		return
	var lists: Dictionary = {}
	for index in range(edges.size()):
		for column in [2, 3]:
			var id := str(edges[index][column])
			if id.is_empty():
				continue
			if not lists.has(id):
				lists[id] = []
			lists[id].append(index)
	for id: String in lists:
		province_edge_indices[id] = PackedInt32Array(lists[id])

func _build_packed_edge_indices(budget: LoadBudget) -> void:
	# Binary edge rows already contain indices into the ordered province list.
	# Build adjacency in that order and translate to province IDs just once.
	var count: int = data.province_ids.size()
	var lists: Array[Array] = []
	lists.resize(count)
	for index in range(count):
		lists[index] = []
	for base in range(0, packed_edges.size(), 6):
		if budget != null and base % (PRELOAD_CHECK_EDGES * 6) == 0:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return
		var left := int(packed_edges[base + 4])
		var right := int(packed_edges[base + 5])
		if left >= 0 and left < count:
			lists[left].append(base)
		if right >= 0 and right < count:
			lists[right].append(base)
	for index in range(count):
		if not lists[index].is_empty():
			province_edge_indices[data.province_ids[index]] = PackedInt32Array(lists[index])

func province_outline(id: String) -> PackedVector2Array:
	var result := PackedVector2Array()
	var indices: PackedInt32Array = province_edge_indices.get(id, PackedInt32Array())
	result.resize(indices.size() * 2)
	var destination := 0
	for index: int in indices:
		if not packed_edges.is_empty():
			result[destination] = Vector2(packed_edges[index], packed_edges[index + 1])
			result[destination + 1] = Vector2(packed_edges[index + 2], packed_edges[index + 3])
		else:
			result[destination] = edges[index][0]
			result[destination + 1] = edges[index][1]
		destination += 2
	return result

func _province_id(value: Variant) -> String:
	if value is float or value is int:
		var index := int(value)
		return data.province_ids[index] if index >= 0 and index < data.province_ids.size() else ""
	return str(value) if value != null else ""

func _build_original_segments() -> void:
	# Fallback only for scenarios without the original precomputed border cache.
	var lookup: Dictionary = {}
	for id: String in data.province_ids:
		for ring: PackedVector2Array in data.outlines.get(id, []):
			for index in range(ring.size()):
				var a := ring[index]
				var b := ring[(index + 1) % ring.size()]
				if a.distance_squared_to(b) < 0.0001:
					continue
				var a_key := "%.4f,%.4f" % [a.x, a.y]
				var b_key := "%.4f,%.4f" % [b.x, b.y]
				var key := a_key + ":" + b_key if a_key < b_key else b_key + ":" + a_key
				if lookup.has(key):
					if lookup[key][2] != id:
						lookup[key][3] = id
				else:
					lookup[key] = [a, b, id, ""]
	edges = lookup.values()

func rebuild(budget: LoadBudget = null) -> void:
	var signature := PackedStringArray()
	var water_signature := PackedByteArray()
	for id: String in data.province_ids:
		signature.append(data.owner(id))
		water_signature.append(1 if data.is_water(id) else 0)
	if _has_batches and water_signature == _water_signature:
		if signature != _owner_signature:
			_refresh_country_edges(signature)
		return
	_owner_signature = signature
	_water_signature = water_signature
	_has_batches = true
	province_lines.clear()
	nation_lines.clear()
	coast_lines.clear()
	water_lines.clear()
	_country_edge_active.resize(segment_count())
	_country_edge_active.fill(0)
	if not packed_edges.is_empty():
		await _classify_packed_edges(budget)
	else:
		for index in range(edges.size()):
			var edge: Array = edges[index]
			_classify(edge[0], edge[1], edge[2], edge[3], index)
	if budget == null or not budget.cancelled:
		await _upload_strokes(budget)

func _classify_packed_edges(budget: LoadBudget) -> void:
	# Water and ownership have already been read once for every province in
	# rebuild(). Use those values directly for each original border segment.
	for index in range(segment_count()):
		if budget != null and index % PRELOAD_CHECK_EDGES == 0:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return
		var base := index * 6
		var left := int(packed_edges[base + 4])
		var right := int(packed_edges[base + 5])
		var a := Vector2(packed_edges[base], packed_edges[base + 1])
		var b := Vector2(packed_edges[base + 2], packed_edges[base + 3])
		var left_is_water := _water_signature[left] != 0
		if right < 0:
			if not left_is_water:
				coast_lines.append(a)
				coast_lines.append(b)
		elif left_is_water != (_water_signature[right] != 0):
			coast_lines.append(a)
			coast_lines.append(b)
		elif left_is_water:
			water_lines.append(a)
			water_lines.append(b)
		else:
			province_lines.append(a)
			province_lines.append(b)
			if _owner_signature[left] != _owner_signature[right]:
				_country_edge_active[index] = 1
				nation_lines.append(a)
				nation_lines.append(b)

func patch_owners(ids: PackedStringArray) -> void:
	if not _has_batches or _owner_signature.size() != data.province_ids.size():
		rebuild()
		return
	var signature := _owner_signature.duplicate()
	for id: String in ids:
		var index: int = _province_index.get(id, -1)
		if index < 0:
			rebuild()
			return
		signature[index] = data.owner(id)
	_refresh_country_edges(signature, ids)

func _refresh_country_edges(signature: PackedStringArray, ids := PackedStringArray()) -> void:
	# Existing province adjacency identifies the exact affected source edges.
	# A transfer never changes the static coast/province/water stroke geometry.
	var incident: Dictionary = {}
	if ids.is_empty():
		for index in range(data.province_ids.size()):
			if signature[index] != _owner_signature[index]:
				ids.append(data.province_ids[index])
	for id: String in ids:
		var indices: PackedInt32Array = province_edge_indices.get(id, PackedInt32Array())
		for source_index: int in indices:
			incident[source_index / 6 if not packed_edges.is_empty() else source_index] = true
	_owner_signature = signature
	var dirty_chunks: Dictionary = {}
	for index: int in incident:
		var active: bool
		if not packed_edges.is_empty():
			var base := index * 6
			var left := int(packed_edges[base + 4])
			var right := int(packed_edges[base + 5])
			active = right >= 0 and _water_signature[left] == 0 and _water_signature[right] == 0 and signature[left] != signature[right]
		else:
			var left: String = edges[index][2]
			var right: String = edges[index][3]
			active = not right.is_empty() and not data.is_water(left) and not data.is_water(right) and data.owner(left) != data.owner(right)
		var enabled := 1 if active else 0
		if _country_edge_active[index] != enabled:
			_country_edge_active[index] = enabled
			dirty_chunks[index / COUNTRY_CHUNK_EDGES] = true
	for chunk: int in dirty_chunks:
		_rebuild_country_chunk(chunk)
	if not dirty_chunks.is_empty():
		# Preserve the public original-order line array used by inspection/QA.
		nation_lines.clear()
		for chunk in range(ceili(float(segment_count()) / COUNTRY_CHUNK_EDGES)):
			nation_lines.append_array(_country_chunk_lines.get(chunk, PackedVector2Array()))

func _classify(a: Vector2, b: Vector2, left: String, right: String, index: int) -> void:
	if right.is_empty():
		if not data.is_water(left):
			coast_lines.append(a)
			coast_lines.append(b)
	elif data.is_water(left) != data.is_water(right):
		coast_lines.append(a)
		coast_lines.append(b)
	elif data.is_water(left):
		water_lines.append(a)
		water_lines.append(b)
	else:
		province_lines.append(a)
		province_lines.append(b)
		if data.owner(left) != data.owner(right):
			_country_edge_active[index] = 1
			nation_lines.append(a)
			nation_lines.append(b)

func _upload_strokes(budget: LoadBudget) -> void:
	for child: MeshInstance2D in stroke_batches:
		remove_child(child)
		child.queue_free()
	stroke_batches.clear()
	_country_batches.clear()
	_country_chunk_lines.clear()
	await _add_strokes("Water", water_lines, Color(0.34, 0.48, 0.55, 0.58), 0.45, budget)
	_province_batch = await _add_strokes("Provinces", province_lines, Color(0.20, 0.25, 0.25, 0.56), PROVINCE_WIDTH, budget)
	_coast_batch = await _add_strokes("Coasts", coast_lines, Color(0.12, 0.22, 0.25, 0.73), 1.05, budget)
	if _coast_batch != null: _coast_batch.visible = not _physical_coast
	for chunk in range(ceili(float(segment_count()) / COUNTRY_CHUNK_EDGES)):
		if budget != null:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return
		_rebuild_country_chunk(chunk)
	if _provinces_only: set_provinces_only(true)

func set_provinces_only(enabled: bool) -> void:
	# All land boundaries are already in the province mesh, even at national
	# frontiers. Suppress the heavier overlay without rebuilding geometry.
	_provinces_only = enabled and _japan
	for batch in stroke_batches:
		batch.visible = batch == _province_batch if _provinces_only else (batch != _coast_batch or not _physical_coast)
	if _japan and is_instance_valid(_province_batch):
		var ink := _province_batch.material as ShaderMaterial
		ink.set_shader_parameter("stroke_color", Color("#102027dc") if _provinces_only else Color("#1a29308d"))
		ink.set_shader_parameter("stroke_width", 1.12 if _provinces_only else PROVINCE_WIDTH)
		ink.set_shader_parameter("rim_color", Color("#efdda65c") if _provinces_only else Color.TRANSPARENT)
		ink.set_shader_parameter("rim_width", .58 if _provinces_only else 0.)

func set_physical_coast(enabled: bool) -> void:
	if _physical_coast == enabled:
		return
	_physical_coast = enabled
	for item in stroke_batches:
		if item.has_meta("clip_inland_water"):
			(item.material as ShaderMaterial).set_shader_parameter("clip_inland_water", enabled)
	if is_instance_valid(_coast_batch):
		_coast_batch.visible = not enabled and not _provinces_only

func _rebuild_country_chunk(chunk: int) -> void:
	var lines := PackedVector2Array()
	for index in range(chunk * COUNTRY_CHUNK_EDGES, mini((chunk + 1) * COUNTRY_CHUNK_EDGES, segment_count())):
		if _country_edge_active[index] == 0:
			continue
		if not packed_edges.is_empty():
			var base := index * 6
			lines.append(Vector2(packed_edges[base], packed_edges[base + 1]))
			lines.append(Vector2(packed_edges[base + 2], packed_edges[base + 3]))
		else:
			lines.append(edges[index][0])
			lines.append(edges[index][1])
	_country_chunk_lines[chunk] = lines
	if _country_batches.has(chunk):
		var previous: MeshInstance2D = _country_batches[chunk]
		if not lines.is_empty():
			previous.mesh = await make_stroke_mesh(lines)
			return
		stroke_batches.erase(previous)
		remove_child(previous)
		previous.queue_free()
		_country_batches.erase(chunk)
	var item := await _add_strokes("Countries_%03d" % chunk, lines, Color(0.13, 0.16, 0.17, 0.92), COUNTRY_WIDTH)
	if item != null:
		item.visible = not _provinces_only
		_country_batches[chunk] = item

func make_stroke_mesh(lines: PackedVector2Array, budget: LoadBudget = null) -> ArrayMesh:
	if lines.is_empty() or (budget != null and budget.cancelled):
		return null
	var count := lines.size() / 2
	var vertices := PackedVector2Array()
	var normals := PackedVector2Array()
	var sides := PackedColorArray()
	var indices := PackedInt32Array()
	vertices.resize(count * 4)
	normals.resize(count * 4)
	sides.resize(count * 4)
	indices.resize(count * 6)
	for index in range(count):
		if budget != null and index % PRELOAD_CHECK_EDGES == 0:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return null
		var a := lines[index * 2]
		var b := lines[index * 2 + 1]
		# Japanese strokes use the full edge vector for rounded joins. The
		# original unit-normal layout remains unchanged on the larger maps.
		var normal := b - a if _japan else (b - a).normalized().orthogonal()
		var vertex := index * 4
		vertices[vertex] = a
		vertices[vertex + 1] = a
		vertices[vertex + 2] = b
		vertices[vertex + 3] = b
		normals[vertex] = -normal
		normals[vertex + 1] = normal
		normals[vertex + 2] = -normal
		normals[vertex + 3] = normal
		sides[vertex] = Color(0, 0, 0)
		sides[vertex + 1] = Color(1, 0, 0)
		sides[vertex + 2] = Color(0, 1, 0)
		sides[vertex + 3] = Color(1, 1, 0)
		var triangle := index * 6
		indices[triangle] = vertex
		indices[triangle + 1] = vertex + 1
		indices[triangle + 2] = vertex + 2
		indices[triangle + 3] = vertex + 2
		indices[triangle + 4] = vertex + 1
		indices[triangle + 5] = vertex + 3
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = normals
	arrays[Mesh.ARRAY_COLOR] = sides
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	if _japan:
		# Vertex-shader extrusion is screen sized. Pad the unextruded bounds
		# so that strokes do not pop while panning along tile boundaries.
		mesh.custom_aabb = mesh.get_aabb().grow(64.0)
	return mesh

func _add_strokes(label: String, lines: PackedVector2Array, color: Color, width: float, budget: LoadBudget = null) -> MeshInstance2D:
	if lines.is_empty(): return null
	var parts: Array[ArrayMesh] = []
	if _japan and lines.size() >= STROKE_TILE_MIN * 2 and not label.begins_with("Countries_"):
		# Keep complete segments. Never split strokes on the cell grid:
		# adjacent cells only serve as culling bounds for the renderer.
		var groups := {}
		for i in range(0, lines.size(), 2):
			if budget != null and i % (PRELOAD_CHECK_EDGES * 2) == 0:
				await budget.yield_if_needed(get_tree())
				if budget.cancelled: return null
			var a := lines[i]
			var b := lines[i + 1]
			if a.distance_squared_to(b) < MIN_EDGE_SQUARED: continue
			var tile := Vector2i(((a + b) * (0.5 / STROKE_TILE_SIZE)).floor())
			if not groups.has(tile): groups[tile] = []
			groups[tile].append(a)
			groups[tile].append(b)
		for tile: Vector2i in groups:
			var part := await make_stroke_mesh(PackedVector2Array(groups[tile]), budget)
			if part == null: return null
			parts.append(part)
	else:
		var whole := await make_stroke_mesh(lines, budget)
		if whole != null: parts.append(whole)
	if parts.is_empty(): return null
	var material := ShaderMaterial.new()
	material.shader = JAPAN_STROKE if _japan else STROKE_SHADER
	if _japan and label.begins_with("Countries_"):
		material.set_shader_parameter("frontier_chart", data.countries.has("JMNG"))
		color = Color("#19262bf0")
		material.set_shader_parameter("rim_color", Color("#ffeaba73"))
		material.set_shader_parameter("rim_width", 0.95)
	elif _japan and label == "Provinces":
		color = Color("#1a29308d")
		material.set_shader_parameter("broad_chart",data.countries.has("JMNG"))
	elif _japan and label == "Water" and not data.modules.is_empty() and not data.scenario.get("region_modules",[]).any(func(pack: Dictionary):return pack.id=="seaways"):
		material.set_shader_parameter("outer_sectors",true)
		material.set_shader_parameter("world_size",data.map_size)
	if _japan and label == "Water":
		material.set_shader_parameter("sea_chart", data.countries.has("JMNG"))
	material.set_shader_parameter("stroke_color", color)
	material.set_shader_parameter("stroke_width", width)
	material.set_shader_parameter("view_zoom", view_zoom)
	var item := MeshInstance2D.new()
	item.name = label
	if _land_coverage != null and label == "Provinces":
		item.set_meta("clip_inland_water", true)
		material.set_shader_parameter("land_coverage", _land_coverage)
		material.set_shader_parameter("world_size", data.map_size)
		material.set_shader_parameter("clip_inland_water", _physical_coast)
	item.mesh = parts[0]
	item.material = material
	# Visibility and the single material stay under the original layer,
	# including when the player switches to Borders only.
	for i in range(1, parts.size()):
		var tile := MeshInstance2D.new()
		tile.mesh = parts[i]
		tile.material = material
		item.add_child(tile)
	add_child(item)
	stroke_batches.append(item)
	return item
