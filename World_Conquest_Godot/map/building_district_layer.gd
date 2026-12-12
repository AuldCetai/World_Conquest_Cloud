extends MeshInstance2D
## Completed construction, grouped into one world-space atlas mesh.
## Every type keeps its own reserved plots as other industries grow or close.
const ATLAS := "res://assets/graphics_lab/building_objects.png"
const THRESHOLDS := [1, 4, 10, 20]
var placed_counts: Dictionary = {}
var mesh_builds := 0
var placements: Dictionary:
	get:
		var result := {}
		for id: String in placed_counts:
			result[id] = _objects(id, placed_counts[id])
		return result
var _data
var _levels := {}
var _districts := {}
var _sites_loaded := false
var _kinds: Array = []
var _plans := {}
var _seed := 0
var _japan := false

func configure(value) -> void:
	_data = value
	_levels = {}
	_districts = {}
	_sites_loaded = false
	_plans.clear()
	placed_counts = {}
	_seed = 0
	mesh_builds = 0
	mesh = null
	texture = null
	_japan = _data.scenario.get("id", "") == "japan_1400"
	_kinds = _data._read_json("res://data/content/trade_type_1.json").get("buildings", {}).keys()
	_kinds.sort()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func set_display(show_locations: bool, mode: String) -> void:
	visible = show_locations and mode in ["Political", "Ownership (polygons)", "Provinces", "Terrain", "Connections"]

func apply_snapshot(state: Dictionary, visibility_changed: bool) -> void:
	var levels: Dictionary = state.get("settlement_buildings", _levels)
	var seed_value := int(state.get("settlement_layout_seed", _seed))
	var new_seed := seed_value != _seed
	if not new_seed and not visibility_changed and levels == _levels: return
	_levels = levels
	_seed = seed_value
	if new_seed: _plans.clear()
	var counts := {}
	for id: String in levels:
		if int(_data.visibility.get(id, 0)) != 2: continue
		var province := {}
		for kind: String in levels[id]:
			if kind not in _kinds: continue
			var level := int(levels[id][kind])
			var count := 0
			for threshold: int in THRESHOLDS:
				if level >= threshold: count += 1
			if count: province[kind] = count
		if not province.is_empty(): counts[id] = province
	if not new_seed and counts == placed_counts: return
	if not _sites_loaded and not counts.is_empty():
		_sites_loaded = true
		var id := str(_data.scenario.get("id", ""))
		var path := "res://data/scenarios/%s/building_districts.json" % id
		if FileAccess.file_exists(path): _districts = _data._read_json(path)
	if texture == null and not counts.is_empty(): texture = _data.load_texture(ATLAS)
	placed_counts = counts
	_rebuild_mesh()

func _plan(id: String) -> Dictionary:
	if _plans.has(id): return _plans[id]
	var site: Array = _districts.get(id, [])
	if site.is_empty() and _data.centers.has(id):
		site = _edited_site(id)
		_districts[id] = site
	if site.size() != 5: return {}
	var town := Vector2(site[0], site[1])
	var center := Vector2(site[2], site[3])
	var radius := float(site[4])
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([id, _seed, "building plots"])
	var street_angle := rng.randf_range(-PI, PI)
	var candidates: Array[Vector2] = []
	# Staggered rows with small setbacks form irregular street fronts. The
	# inscribed dry-land disk bounds every rotated corner at every zoom.
	for j in range(-6, 7):
		for i in range(-6, 7):
			var offset := Vector2(i + .5 * posmod(j,2) + .13 * sin(j*1.71) + rng.randf_range(-.075,.075),
					j + rng.randf_range(-.075,.075)) * .157
			var local := offset.rotated(street_angle)
			if local.length() > .91: continue
			var position := center + local * radius
			if position.distance_to(town) < radius * .25: continue
			candidates.append(position)
	candidates.sort_custom(func(a: Vector2, b: Vector2): return a.distance_squared_to(town) < b.distance_squared_to(town))
	var plots := PackedVector2Array()
	var angles := PackedFloat32Array()
	var widths := PackedFloat32Array()
	# First buildings claim the near streets. Repeated levels use increasingly
	# distant streets and never shift another industry's existing building.
	for point in candidates.slice(0, _kinds.size() * THRESHOLDS.size()):
		plots.append(point)
		angles.append(street_angle + rng.randf_range(-.16,.16) + float(rng.randi_range(0, 3))*PI*.5)
		widths.append(radius * rng.randf_range(.108,.118))
	var plan := {"points":plots, "angles":angles, "widths":widths,
			"first":rng.randi_range(0, _kinds.size()-1)}
	_plans[id] = plan
	return plan

func _edited_site(id: String) -> Array:
	# New editor provinces have no baked entry. Locate a safe interior once,
	# using horizontal spans through the true outline and exact edge distance.
	var town: Vector2 = _data.centers[id]
	var best := Vector2.ZERO
	var best_radius := 0.0
	var rings: Array = _data.outlines.get(id, []).duplicate()
	if rings.is_empty():
		for raw: PackedFloat64Array in _data.precise_outlines.get(id, []):
			var ring := PackedVector2Array()
			for i in range(0, raw.size(), 2): ring.append(Vector2(raw[i], raw[i+1]))
			rings.append(ring)
	for ring: PackedVector2Array in rings:
		if ring.size() < 3: continue
		var bounds := Rect2(ring[0], Vector2.ZERO)
		for p in ring: bounds = bounds.expand(p)
		var points: Array[Vector2] = [town]
		for frac: float in [.25,.5,.75]:
			var y := bounds.position.y + frac*bounds.size.y
			var xs := PackedFloat32Array()
			for i in ring.size():
				var a := ring[i-1]
				var b := ring[i]
				if (a.y > y) != (b.y > y): xs.append(lerpf(a.x, b.x, (y-a.y)/(b.y-a.y)))
			xs.sort()
			for i in range(0, xs.size()-1, 2): points.append(Vector2((xs[i]+xs[i+1])*.5,y))
		for p in points:
			if not Geometry2D.is_point_in_polygon(p, ring): continue
			var radius := 24.0
			for i in ring.size():
				radius = minf(radius, p.distance_to(Geometry2D.get_closest_point_to_segment(p,ring[i-1],ring[i])))
			if radius > best_radius:
				best_radius = radius
				best = p
	return [town.x,town.y,best.x,best.y,best_radius-.002] if best_radius > .003 else []

func _objects(id: String, counts: Dictionary) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var plan := _plan(id)
	if plan.is_empty(): return result
	for kind: String in counts:
		var column := _kinds.find(kind)
		for tier in int(counts[kind]):
			# Offset each successive street while keeping a unique lot per type.
			var slot: int = tier * _kinds.size() + posmod(column + int(plan.first) + tier * 5, _kinds.size())
			if slot >= plan.points.size(): continue
			result.append({"kind":kind, "tile":column, "point":plan.points[slot],
				"angle":plan.angles[slot], "width":plan.widths[slot]})
	return result

func _rebuild_mesh() -> void:
	var vertices := PackedVector2Array()
	var uv := PackedVector2Array()
	var indices := PackedInt32Array()
	for id: String in placed_counts:
		var objects := _objects(id, placed_counts[id])
		if objects.is_empty(): continue
		var site: Array = _districts[id]
		var town := Vector2(site[0], site[1])
		var center := Vector2(site[2], site[3])
		var entry := center + (town-center).limit_length(float(site[4]) * .91)
		objects.sort_custom(func(a, b): return a.point.distance_squared_to(entry) < b.point.distance_squared_to(entry))
		var connected := PackedVector2Array([entry])
		for object in objects:
			var point: Vector2 = object.point
			var nearest := entry
			for previous in connected:
				if point.distance_squared_to(previous) < point.distance_squared_to(nearest): nearest = previous
			connected.append(point)
			if point.distance_squared_to(nearest) < .02: continue
			var normal := point.direction_to(nearest).orthogonal() * float(object.width) * .065
			var start := vertices.size()
			vertices.append_array([nearest-normal, point-normal, nearest+normal, point+normal])
			for corner: Vector2 in [Vector2.ZERO,Vector2.RIGHT,Vector2.DOWN,Vector2.ONE]:
				uv.append((Vector2(2,3) + Vector2(.01,.01) + corner * .98) / Vector2(4,8))
			for index: int in [0,1,2,2,1,3]: indices.append(start + index)
		for object: Dictionary in objects:
			var start := vertices.size()
			var tile: int = object.tile
			var cell := Vector2(tile % 4, floori(tile / 4.0) + (4 if _japan else 0))
			for corner: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE]:
				var offset: Vector2 = (corner - Vector2(.5,.5)) * object.width
				vertices.append(object.point + offset.rotated(object.angle))
				uv.append((cell + corner) / Vector2(4,8))
			for index: int in [0,1,2,2,1,3]: indices.append(start + index)
	mesh_builds += 1
	if vertices.is_empty():
		mesh = null
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = indices
	var batch := ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	mesh = batch
