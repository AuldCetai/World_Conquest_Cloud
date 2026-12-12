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
var _approaches := {}
var _sites_loaded := false
var _kinds: Array = []
var _layouts: Array = []
var local_lane_count := 0
var cottage_count := 0
var _plans := {}
var _seed := 0
var _japan := false

func configure(value) -> void:
	_data = value
	_levels = {}
	_districts = {}
	_approaches = {}
	_sites_loaded = false
	_plans.clear()
	placed_counts = {}
	_seed = 0
	mesh_builds = 0
	local_lane_count = 0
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
		if _japan: _approaches = _data._read_json("res://data/scenarios/japan_1400/district_approaches.json")
	if texture == null and not counts.is_empty():
		texture = _data.load_texture(ATLAS)
		if _layouts.is_empty(): _layouts = _data._read_json("res://data/content/town_quarters.json").get("layouts", [])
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
	if _layouts.is_empty(): return {}
	var layout: Dictionary = _layouts[rng.randi_range(0, _layouts.size()-1)]
	var heading := (center-town).angle() if center.distance_squared_to(town) > .01 else rng.randf_range(-PI,PI)
	var mirror := Vector2(1.0, -1.0 if rng.randf() < .5 else 1.0)
	var lanes: Array[PackedVector2Array] = []
	for path: Array in layout.lanes:
		var points := PackedVector2Array()
		for coord: Array in path:
			var local := Vector2(coord[0],coord[1]) * mirror
			points.append(center + local.rotated(heading) * radius)
		lanes.append(points)
	var plots := PackedVector2Array()
	var angles := PackedFloat32Array()
	var widths := PackedFloat32Array()
	var addresses := PackedVector2Array()
	var cottages: Array = []
	for lot_index in layout.lots.size():
		var lot: Array = layout.lots[lot_index]
		var local := Vector2(lot[0],lot[1]) * mirror
		var point := center + local.rotated(heading) * radius
		# Keep the front door open where the original town meets its quarter.
		if point.distance_to(town) < minf(3.2, radius * .32): continue
		plots.append(point)
		angles.append(heading + float(lot[3]) * mirror.y)
		widths.append(float(lot[2]) * radius)
		addresses.append(Vector2(lot[4],lot[5]))
		var additions: Array = []
		if _japan:
			for unit: Array in layout.cottages[lot_index]:
				var pos := center + (Vector2(unit[0],unit[1])*mirror).rotated(heading)*radius
				if pos.distance_to(town) < minf(3.2,radius*.32): continue
				additions.append({"point":pos, "width":float(unit[2])*radius, "angle":heading+float(unit[3])*mirror.y,
						"cell":Vector2(2+int(unit[4]),7)})
		cottages.append(additions)
		if plots.size() == _kinds.size() * THRESHOLDS.size(): break
	var plan := {"points":plots, "angles":angles, "widths":widths, "addresses":addresses,
			"lanes":lanes, "cottages":cottages, "first":rng.randi_range(0, _kinds.size()-1)}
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
				"angle":plan.angles[slot], "width":plan.widths[slot], "address":plan.addresses[slot], "slot":slot})
	return result

func _add_lane(lane: PackedVector2Array, last: int, half_width: float, vertices: PackedVector2Array, uv: PackedVector2Array, indices: PackedInt32Array) -> void:
	var start := vertices.size()
	for i in range(last + 1):
		var tangent := lane[mini(i+1, lane.size()-1)] - lane[maxi(0, i-1)]
		var normal := tangent.normalized().orthogonal() * half_width
		var fade := minf(1.0, .35 + float(last-i)*.37)
		vertices.append(lane[i]-normal*fade)
		vertices.append(lane[i]+normal*fade)
		# A constant longitudinal sample prevents the packed atlas from
		# bleeding neighbouring transparent tiles into the lane at close zoom.
		uv.append(Vector2(2.50, 3.11) / Vector2(4,8))
		uv.append(Vector2(2.50, 3.89) / Vector2(4,8))
		if i == 0: continue
		var j := start + 2*i
		indices.append_array(PackedInt32Array([j-2,j,j-1,j-1,j,j+1]))

func _add_sprite(object: Dictionary, cell: Vector2, vertices: PackedVector2Array, uv: PackedVector2Array, indices: PackedInt32Array) -> void:
	var start := vertices.size()
	for corner: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE]:
		var offset: Vector2 = (corner - Vector2(.5,.5)) * object.width
		vertices.append(object.point + offset.rotated(object.angle))
		uv.append((cell + corner) / Vector2(4,8))
	for index: int in [0,1,2,2,1,3]: indices.append(start + index)

func _rebuild_mesh() -> void:
	cottage_count = 0
	var vertices := PackedVector2Array()
	var uv := PackedVector2Array()
	var indices := PackedInt32Array()
	local_lane_count = 0
	for id: String in placed_counts:
		var objects := _objects(id, placed_counts[id])
		if objects.is_empty(): continue
		var plan := _plan(id)
		var radius := float(_districts[id][4])
		var ends := PackedInt32Array([0,0])
		for object: Dictionary in objects:
			var address: Vector2 = object.address
			ends[int(address.x)] = maxi(ends[int(address.x)], int(address.y))
		# A front road reaches the occupied neighbourhood. Its one secondary
		# lane joins tangentially as enough lots fill; courtyards share access.
		if objects.size() >= 3:
			if ends[1] > 0: ends[0] = maxi(12, ends[0])
			for i in (2 if objects.size() >= 12 else 1):
				var end := ends[i]
				if end < 2: continue
				var lane: PackedVector2Array = plan.lanes[i]
				if i == 0 and _approaches.has(id):
					var site: Array = _districts[id]
					var entry: Array = _approaches[id]
					if lane[0].distance_squared_to(Vector2(entry[0],entry[1])) < .0001:
						lane = lane.duplicate()
						lane.insert(0,Vector2(site[0],site[1]))
						end += 1
				_add_lane(lane, end, radius * (.014 if i == 0 else .010), vertices, uv, indices)
				local_lane_count += 1
		for object: Dictionary in objects:
			var tile: int = object.tile
			var cell := Vector2(tile % 4, floori(tile / 4.0) + (4 if _japan else 0))
			_add_sprite(object, cell, vertices, uv, indices)
			if not _japan or objects.size() < 3: continue
			var limit := 1 if objects.size() < 10 or object.kind in ["Farm","Wineyard","Mine"] else 3
			var neighbours: Array = plan.cottages[object.slot]
			for i in mini(limit,neighbours.size()):
				var home: Dictionary = neighbours[i]
				_add_sprite(home, home.cell, vertices, uv, indices)
				cottage_count += 1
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
