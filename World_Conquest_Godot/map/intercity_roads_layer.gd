extends Node2D
## Offline geographic reconstruction. Two retained batches, no _process or
## camera-time mesh generation. Fog/borders/cities/army render above this node.
const DATA := "res://data/scenarios/japan_1400/roads.json"
const SURFACE := "res://map/road_surface.gdshader"
const MODES := ["Political", "Provinces", "Ownership (polygons)", "Terrain", "Connections"]
const SHOULDER := .06
var mesh_builds := 0
var road_count := 0
var point_count := 0
var triangle_count := 0
var vertex_count := 0
var mesh_bytes := 0
var data_loads := 0
var active := false
var _mode := "Political"
var _zoom := 1.0
var _map_size := Vector2(3000, 2400)
var _source_sha256 := ""


func configure(data) -> void:
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	mesh_builds = 0
	road_count = 0
	point_count = 0
	triangle_count = 0
	vertex_count = 0
	mesh_bytes = 0
	data_loads = 0
	active = false
	_source_sha256 = ""
	if data == null or str(data.scenario.get("id", "")) != "japan_1400":
		_update_visibility()
		return
	_map_size = data.map_size
	if not FileAccess.file_exists(DATA):
		_update_visibility()
		return
	var source: Dictionary = data._read_json(DATA)
	data_loads += 1
	if int(source.get("schema", 0)) != 1 or source.get("map_id", "") != "japan_1400":
		_update_visibility()
		return
	_source_sha256 = FileAccess.get_sha256(DATA)
	var channels: Array[Dictionary] = []
	for row: Dictionary in source.get("edges", []):
		var points := PackedVector2Array()
		var valid := true
		for coordinates: Array in row.get("points", []):
			if coordinates.size() != 2:
				valid = false
				break
			var point := Vector2(float(coordinates[0]), float(coordinates[1]))
			if not point.is_finite() or not Rect2(Vector2.ZERO, _map_size).grow(.001).has_point(point):
				valid = false
				break
			if points.is_empty() or point.distance_squared_to(points[-1]) > .00000001:
				points.append(point)
		var width := float(row.get("width_map_units", 0))
		if not valid or points.size() < 2 or not is_finite(width) or width <= 0 or width > 1:
			continue
		channels.append({"points": points, "width": width})
		road_count += 1
		point_count += points.size()
	if not channels.is_empty():
		var shader := ShaderMaterial.new()
		shader.shader = load(SURFACE) as Shader
		_add_batch("RoadShoulders", channels, SHOULDER, Color(.48,.44,.34,.36), shader)
		_add_batch("DirtSurface", channels, 0.0, Color(.71,.65,.53,.80), shader)
		mesh_builds = 1
		active = true
	_update_visibility()


func set_map_mode(mode: String) -> void:
	_mode = mode
	_update_visibility()


func set_zoom(zoom: float) -> void:
	_zoom = zoom
	_update_visibility()


func _update_visibility() -> void:
	# A world-space road is sub-pixel at strategic distance. Fade naturally into
	# the close view without widening a road or rebuilding its geometry.
	var opacity := smoothstep(2.0, 6.0, _zoom)
	visible = active and _mode in MODES and opacity > .001
	modulate = Color(1, 1, 1, opacity * (.88 if _mode == "Terrain" else .78))


func _add_batch(label: String, channels: Array[Dictionary], padding: float, color: Color, shader: ShaderMaterial) -> void:
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	var caps: Dictionary = {}
	for channel: Dictionary in channels:
		var points: PackedVector2Array = channel.points
		var radius: float = channel.width * .5 + padding
		# One shared-vertex strip. A radius-bounded bisector cuts the inside of
		# bends slightly instead of extending a miter beyond the proven dry
		# footprint. Every quad lies in its segment's radius capsule; adjacent
		# quads share the same two vertices, so there can be no join gap.
		var first := vertices.size()
		for index in points.size():
			var before := (points[index] - points[maxi(0, index - 1)]).normalized()
			var after := (points[mini(points.size() - 1, index + 1)] - points[index]).normalized()
			if index == 0:
				before = after
			if index == points.size() - 1:
				after = before
			var normal := (before.orthogonal() + after.orthogonal()).normalized()
			if normal.length_squared() < .001:
				normal = after.orthogonal()
			vertices.append(points[index] - normal * radius)
			vertices.append(points[index] + normal * radius)
			uvs.append(Vector2(-1, 0))
			uvs.append(Vector2(1, 0))
			if index > 0:
				var corner := first + index * 2
				for vertex: int in [corner - 2, corner - 1, corner, corner, corner - 1, corner + 1]:
					indices.append(vertex)
		for point: Vector2 in [points[0], points[-1]]:
			caps[point] = maxf(radius, float(caps.get(point, 0)))
	# Only network endpoints/junctions get a round cap, once per coordinate.
	# A dense smooth bend does not need a separate disk at every sample.
	for point: Vector2 in caps:
		var radius: float = caps[point]
		var first := vertices.size()
		vertices.append(point)
		uvs.append(Vector2.ZERO)
		for step in range(9):
			var direction := Vector2.from_angle(TAU * step / 8.0)
			vertices.append(point + direction * radius)
			uvs.append(direction)
			if step > 0:
				indices.append(first)
				indices.append(first + step)
				indices.append(first + step + 1)
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var batch := ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var instance := MeshInstance2D.new()
	instance.name = label
	instance.mesh = batch
	instance.material = shader
	instance.self_modulate = color
	add_child(instance)
	triangle_count += indices.size() / 3
	vertex_count += vertices.size()
	mesh_bytes += vertices.size() * 16 + indices.size() * 4


func debug_stats() -> Dictionary:
	return {"active": active, "visible": visible, "mode": _mode, "zoom": _zoom,
		"mesh_builds": mesh_builds, "roads": road_count, "points": point_count,
		"triangles": triangle_count, "vertices": vertex_count, "mesh_bytes": mesh_bytes,
		"data_loads": data_loads, "draw_calls": get_child_count(), "source_sha256": _source_sha256}
