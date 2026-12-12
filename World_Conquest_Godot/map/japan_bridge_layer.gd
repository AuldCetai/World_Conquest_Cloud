extends Node2D
## Strict overhead plan geometry: timber planks, masonry heads with timber
## decks, or paved stone with parapets and projecting pier/wing-wall plans.
## Geometry is retained; only a style/visibility threshold change rebuilds it.
const DATA := "res://data/scenarios/japan_1400/bridges.json"
const MODES := ["Political", "Provinces", "Ownership (polygons)", "Terrain", "Connections"]
var records: Array[Dictionary] = []
var styles: Dictionary = {}
var mesh_builds := 0
var data_loads := 0
var bridge_count := 0
var displayed_bridges := 0
var triangle_count := 0
var active := false
var _data
var _mode := "Political"
var _zoom := 1.0
var _observer := ""
var _has_visibility := false
var _visibility: Dictionary = {}
var _development: Dictionary = {}
var _buildings: Dictionary = {}
var _has_local_lanes := false
var _signature := ""
var _vertices := PackedVector2Array()
var _colors := PackedColorArray()
var _indices := PackedInt32Array()
var _batch: MeshInstance2D


func configure(data) -> void:
	_data = data
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	_batch = null
	records.clear()
	styles.clear()
	_development.clear()
	_buildings.clear()
	_has_local_lanes = false
	_visibility = data.visibility.duplicate() if data != null else {}
	_has_visibility = not _visibility.is_empty()
	_observer = ""
	_signature = ""
	mesh_builds = 0
	data_loads = 0
	bridge_count = 0
	displayed_bridges = 0
	triangle_count = 0
	active = false
	if data == null or str(data.scenario.get("id", "")) != "japan_1400":
		_update_visibility()
		return
	if FileAccess.file_exists(DATA):
		var source: Dictionary = data._read_json(DATA)
		data_loads = 1
		if int(source.get("schema", 0)) == 1:
			for row: Dictionary in source.get("bridges", []):
				if data.provinces.has(str(row.get("province", ""))) and not row.get("deck_paths", []).is_empty():
					records.append(row)
					_has_local_lanes = _has_local_lanes or row.get("lane_kind", "intercity") == "local"
	bridge_count = records.size()
	active = bridge_count > 0
	_update_styles()
	_update_visibility()


func _authored_development(province: String) -> int:
	var values: Dictionary = _data.provinces.get(province, {}).get("development", {})
	return int(values.get("Agriculture", 0)) + int(values.get("Commerce", 0)) + int(values.get("Infrastructure", 0))


func bridge_style(province: String) -> String:
	return str(styles.get(province, "wood"))


func is_stone(province: String) -> bool:
	return bridge_style(province) == "stone"


func apply_snapshot(state: Dictionary, visibility_changed := false) -> void:
	if not active:
		return
	var observer := str(state.get("player_tag", _observer))
	var observer_changed := observer != _observer
	var next_development: Dictionary = state.get("settlement_development", {} if observer_changed else _development)
	var next_visibility: Dictionary = state.get("visibility", _data.visibility if _data != null else _visibility)
	var has_visibility: bool = _has_visibility or state.has("visibility") or not next_visibility.is_empty()
	var next_buildings: Dictionary = state.get("settlement_buildings", {} if observer_changed else _buildings) if _has_local_lanes else {}
	# A daily treasury/manpower tick must not allocate/serialize 275 bridge
	# signatures. Relevant immutable snapshot dictionaries normally compare
	# equal; there is no building-ledger tracking for the intercity-only data.
	if not observer_changed and not visibility_changed and next_development == _development and next_visibility == _visibility and has_visibility == _has_visibility and (not _has_local_lanes or next_buildings == _buildings):
		return
	if observer != _observer:
		_development.clear()
		_buildings.clear()
		_observer = observer
	_visibility = next_visibility
	_has_visibility = has_visibility
	_development = next_development
	if _has_local_lanes:
		_buildings = next_buildings
	_update_styles()


func _update_styles() -> void:
	styles.clear()
	var visible_ids := PackedStringArray()
	for row: Dictionary in records:
		var province := str(row.province)
		var sight := int(_visibility.get(province, 0)) if _has_visibility else 2
		var development := _authored_development(province)
		if _has_visibility:
			# Hidden/recalled provinces never use live development, even if an
			# accidental caller supplies it. Authored defaults are editor-only.
			development = int(_development.get(province, development)) if sight == 2 else 0
		var kind := "stone" if development >= 10 else "mixed" if development >= 6 else "timber" if development >= 3 else "wood"
		styles[province] = kind
		var local_ready: bool = row.get("lane_kind", "intercity") != "local" or not _has_visibility or not _buildings.get(province, {}).is_empty()
		if sight > 0 and local_ready:
			visible_ids.append(str(row.id) + ":" + kind)
	var signature := "|".join(visible_ids)
	if signature == _signature and mesh_builds > 0:
		return
	_signature = signature
	_rebuild()


func set_map_mode(mode: String) -> void:
	_mode = mode
	_update_visibility()


func set_zoom(zoom: float) -> void:
	_zoom = zoom
	_update_visibility()


func _update_visibility() -> void:
	var opacity := smoothstep(3.0, 7.0, _zoom)
	visible = active and _mode in MODES and opacity > .001
	modulate = Color(1, 1, 1, opacity)


func _quad(center: Vector2, dimensions: Vector2, angle: float, color: Color) -> void:
	var first := _vertices.size()
	for corner: Vector2 in [Vector2(-.5,-.5), Vector2(.5,-.5), Vector2(-.5,.5), Vector2(.5,.5)]:
		_vertices.append(center + (corner * dimensions).rotated(angle))
		_colors.append(color)
	for index: int in [0,1,2,2,1,3]:
		_indices.append(first + index)


func _strip(points: PackedVector2Array, width: float, color: Color) -> void:
	var first := _vertices.size()
	for index in points.size():
		var before := (points[index] - points[maxi(0, index - 1)]).normalized()
		var after := (points[mini(points.size() - 1, index + 1)] - points[index]).normalized()
		if index == 0: before = after
		if index == points.size() - 1: after = before
		var normal := (before.orthogonal() + after.orthogonal()).normalized()
		if normal.length_squared() < .001: normal = after.orthogonal()
		for sign_value: float in [-1.0, 1.0]:
			_vertices.append(points[index] + normal * width * .5 * sign_value)
			_colors.append(color)
		if index > 0:
			var corner := first + index * 2
			for vertex: int in [corner-2,corner-1,corner,corner,corner-1,corner+1]:
				_indices.append(vertex)


func _length(points: PackedVector2Array) -> float:
	var total := 0.0
	for index in range(1, points.size()):
		total += points[index - 1].distance_to(points[index])
	return total


func _at(points: PackedVector2Array, distance: float) -> Array:
	for index in range(1, points.size()):
		var delta := points[index] - points[index - 1]
		var length := delta.length()
		if distance <= length or index == points.size() - 1:
			return [points[index - 1] + delta * clampf(distance / maxf(length, .00001), 0, 1), delta.angle()]
		distance -= length
	return [points[-1], 0.0]


func _deck(points: PackedVector2Array, width: float, kind: String) -> void:
	var length := _length(points)
	if length < .0001: return
	var masonry := kind != "wood"
	var stone := kind == "stone"
	var rough := kind == "wood"
	masonry = kind == "mixed" or stone
	# Projecting pier/wing-wall plans under the deck: no perspective side
	# faces. The central deck subsequently hides the buried support portion.
	if masonry:
		for fraction: float in [0.0,1.0]:
			var pose := _at(points, length * fraction)
			_quad(pose[0], Vector2(.12, width + (.32 if stone else .24)), pose[1], Color("#706f63"))
			_quad(pose[0], Vector2(.075, width + (.27 if stone else .19)), pose[1], Color("#b5b3a1"))
	# Long spans never become unsupported floating ribbons. These are the
	# visible plan projections of piers/trestles on both sides of the deck.
	var supports := maxi(1, ceili(length / (1.6 if stone else 1.3)))
	for index in range(1, supports):
		var pose := _at(points, length * index / supports)
		if masonry:
			_quad(pose[0], Vector2(.12, width + (.28 if stone else .24)), pose[1], Color("#77776c") if stone else Color("#747763"))
			_quad(pose[0], Vector2(.075, width + (.22 if stone else .18)), pose[1], Color("#bfc0ae") if stone else Color("#9fa28b"))
		else:
			_quad(pose[0], Vector2(.075, width * (.70 if rough else 1.0) + .16), pose[1], Color("#4f3c29"))
	_strip(points, width * .74 + .05 if rough else width + .10, Color(.13,.14,.12,.48))
	if rough:
		# Three uneven longitudinal logs are visibly narrower than the later
		# squared-plank timber deck. No continuous improved railing yet.
		for log_index in range(3):
			var log_path := PackedVector2Array()
			var shift: float = [-.25,.015,.27][log_index] * width
			for index in points.size():
				var direction := points[mini(points.size()-1,index+1)] - points[maxi(0,index-1)]
				var uneven := sin(float(index * 17 + log_index * 31)) * .012
				log_path.append(points[index] + direction.normalized().orthogonal() * (shift + uneven))
			_strip(log_path, width * [.19,.23,.18][log_index], [Color("#785c39"),Color("#a17e4b"),Color("#896b40")][log_index])
		return
	_strip(points, width, Color("#808779") if stone else Color("#654b31"))
	var sections := maxi(6, ceili(length / (.28 if stone else .24)))
	for index in range(sections):
		var distance := (index + .5) * length / sections
		var pose := _at(points, distance)
		if stone:
			var normal := Vector2.from_angle(pose[1]).orthogonal()
			for side: int in [-1,1]:
				var offset_distance: float = clampf(distance + (length / sections * .25 * side), length / sections * .4, length - length / sections * .4)
				var offset_pose := _at(points, offset_distance)
				var center: Vector2 = offset_pose[0] + normal * width * .22 * side
				_quad(center, Vector2(length / sections * .84, width * .39), offset_pose[1], [Color("#bbc0ac"),Color("#a7af9c"),Color("#c3c6b3"),Color("#acb39f")][posmod(index + side,4)])
		else:
			# Filled boards retain their pitched tonal variation at actual16x;
			# sub-pixel seam strokes alone disappear between pixel centres.
			_quad(pose[0], Vector2(length / sections * .84, width * .94), pose[1], [Color("#a98755"),Color("#b49160"),Color("#967345"),Color("#ae8957"),Color("#bd9b69")][index % 5])
	# Parapets / timber rails. Width and contrast make the three material
	# grades readable while the river remains visible beneath the side edges.
	for side: float in [-1.0,1.0]:
		var rail := PackedVector2Array()
		for index in points.size():
			var direction := points[mini(points.size()-1,index+1)] - points[maxi(0,index-1)]
			rail.append(points[index] + direction.normalized().orthogonal() * width * .48 * side)
		_strip(rail, .10 if stone else .055, Color("#6c6d62") if stone else Color("#5e422c"))
		if stone:
			var caps := maxi(3, ceili(length / .38))
			for index in range(caps):
				var pose := _at(rail, _length(rail) * (index + .5) / caps)
				_quad(pose[0], Vector2(length / caps * .84,.095), pose[1], Color("#c6c8b4") if index % 2 else Color("#aeb5a1"))
		else:
			var posts := maxi(1, ceili(length / .75))
			for index in range(posts + 1):
				var pose := _at(points, length * index / posts)
				var center: Vector2 = pose[0] + Vector2.from_angle(pose[1]).orthogonal() * width * .48 * side
				_quad(center, Vector2(.09,.09), pose[1], Color("#b99a69"))
	# Masonry heads overlap the deck ON TOP, rather than disappearing below
	# timber. Mixed uses weathered irregular blocks; good stone has cut courses.
	if masonry:
		for fraction: float in [0.0,1.0]:
			var pose := _at(points, length * fraction)
			var head_length := .23 if stone else .30
			var head_width := width + (.26 if stone else .20)
			_quad(pose[0], Vector2(head_length,head_width), pose[1], Color("#686e5d"))
			for course in range(2):
				for block in range(3):
					var local := Vector2((course-.5)*head_length*.48, (block-1)*head_width*.31)
					if not stone: local.x += (block % 2 - .5) * .014
					var center: Vector2 = pose[0] + local.rotated(pose[1])
					var color: Color = [Color("#a0a58b"),Color("#b8b99c"),Color("#8c967d")][posmod(course + block,3)]
					if stone: color = [Color("#bfc4ae"),Color("#adb7a0"),Color("#ced0b9")][posmod(course + block,3)]
					_quad(center, Vector2(head_length*.40,head_width*.27), pose[1] + (0.0 if stone else (block-1)*.025), color)


func _rebuild() -> void:
	_vertices = PackedVector2Array()
	_colors = PackedColorArray()
	_indices = PackedInt32Array()
	displayed_bridges = 0
	for row: Dictionary in records:
		var province := str(row.province)
		if _has_visibility and int(_visibility.get(province, 0)) == 0: continue
		if row.get("lane_kind", "intercity") == "local" and _has_visibility and _buildings.get(province, {}).is_empty(): continue
		for path: Array in row.deck_paths:
			var points := PackedVector2Array()
			for coordinate: Array in path:
				var point := Vector2(float(coordinate[0]), float(coordinate[1]))
				if points.is_empty() or point.distance_squared_to(points[-1]) > .00000001:
					points.append(point)
			if points.size() >= 2:
				_deck(points, float(row.width_map_units), bridge_style(province))
		displayed_bridges += 1
	if not is_instance_valid(_batch):
		_batch = MeshInstance2D.new()
		_batch.name = "BridgePlans"
		add_child(_batch)
	if _vertices.is_empty():
		_batch.mesh = null
	else:
		var arrays: Array = []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = _vertices
		arrays[Mesh.ARRAY_COLOR] = _colors
		arrays[Mesh.ARRAY_INDEX] = _indices
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		_batch.mesh = mesh
	mesh_builds += 1
	triangle_count = _indices.size() / 3


func debug_stats() -> Dictionary:
	var counts := {"wood":0,"timber":0,"mixed":0,"stone":0}
	for row: Dictionary in records:
		if not _has_visibility or int(_visibility.get(row.province, 0)) > 0:
			counts[bridge_style(row.province)] += 1
	return {"active":active,"visible":visible,"bridges":bridge_count,"displayed":displayed_bridges,
		"styles":counts,"mesh_builds":mesh_builds,"triangles":triangle_count,"vertices":_vertices.size(),
		"draw_calls":1 if is_instance_valid(_batch) and _batch.mesh != null else 0,"data_loads":data_loads}
