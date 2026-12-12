extends MeshInstance2D
## Completed construction, grouped into one world-space atlas mesh.
## Every type keeps its own reserved plots as other industries grow or close.
const ATLAS := "res://assets/graphics_lab/building_objects.png"
const THRESHOLDS := [1, 4, 10, 20]
const RoadState = preload("res://map/road_development.gd")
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
var _road_state
var _atlas_texel := Vector2.ZERO
var _lane_layer: MeshInstance2D
var _smoke: MeshInstance2D
var _smoke_zoom := 1.0
const FIRES := ["Smithy", "Porcelain Kiln", "Glassworks"]
var local_lanes: Array[Dictionary] = []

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
	_road_state=null
	local_lanes.clear()
	if is_instance_valid(_lane_layer):
		remove_child(_lane_layer)
		_lane_layer.queue_free()
	_lane_layer=null
	if is_instance_valid(_smoke):
		remove_child(_smoke)
		_smoke.queue_free()
	_smoke = null
	if _japan:
		_road_state=RoadState.new()
		_road_state.configure(_data,_data.province_ids)
		_lane_layer=MeshInstance2D.new()
		_lane_layer.name="LocalRoadSurface"
		_lane_layer.show_behind_parent=true
		var road_material:=ShaderMaterial.new()
		road_material.shader=preload("res://map/road_surface.gdshader")
		road_material.set_shader_parameter("province_state",_road_state.texture)
		road_material.set_shader_parameter("province_count",float(_road_state.width))
		road_material.set_shader_parameter("base_color", Color(.71,.65,.53,.80))
		_lane_layer.material=road_material
		add_child(_lane_layer)
		_smoke = MeshInstance2D.new()
		_smoke.name = "WorkshopSmoke"
		_smoke.texture = _data.load_texture("res://assets/terrain/sea_sky_noise.png")
		_smoke.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		var smoke_material := ShaderMaterial.new()
		smoke_material.shader = preload("res://map/workshop_smoke.gdshader")
		_smoke.material = smoke_material
		add_child(_smoke)
		set_smoke_zoom(_smoke_zoom)
	_kinds = _data._read_json("res://data/content/trade_type_1.json").get("buildings", {}).keys()
	_kinds.sort()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func set_display(show_locations: bool, mode: String) -> void:
	visible = show_locations and mode in ["Political", "Ownership (polygons)", "Provinces", "Terrain", "Connections"]

func apply_snapshot(state: Dictionary, visibility_changed: bool) -> void:
	if _road_state!=null:_road_state.apply_snapshot(state,visibility_changed)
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
		_atlas_texel = Vector2.ONE / texture.get_size() if texture != null else Vector2.ZERO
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
	# Attach the street at the exact intercity terminal. The lane coordinates
	# and addresses in a quarter template start at its outskirts.
	var approach_count := 0
	if _approaches.has(id):
		var entry: Array = _approaches[id]
		var front: PackedVector2Array = lanes[0]
		if front[0].distance_squared_to(Vector2(entry[0],entry[1])) < .0001:
			front.insert(0, town)
			lanes[0] = front
			approach_count = 1
	var junction := lanes[0].find(lanes[1][0])
	var junction_station := 0.0
	for i in range(1, junction + 1):
		junction_station += lanes[0][i-1].distance_to(lanes[0][i])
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
		var street := int(lot[4])
		addresses.append(Vector2(street, int(lot[5]) + (approach_count if street == 0 else 0)))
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
			"lanes":lanes, "junction":junction, "junction_station":junction_station,
			"cottages":cottages, "first":rng.randi_range(0, _kinds.size()-1)}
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
		# Sample between outer texel centres so the next atlas cell cannot
		# leak a different roof or lane into the rotated sprite perimeter.
		var inset := (Vector2(.5,.5) - corner) * _atlas_texel
		uv.append((cell + corner) / Vector2(4,8) + inset)
	for index: int in [0,1,2,2,1,3]: indices.append(start + index)

func is_lane_paved(id: String) -> bool:
	return _road_state!=null and _road_state.paved(id)

func _add_live_lane(id: String, lane: PackedVector2Array, last: int, half_width: float,
		station: float, junction: int, vertices: PackedVector2Array, uv: PackedVector2Array,
		colors: PackedColorArray, indices: PackedInt32Array) -> void:
	var start := vertices.size()
	var color: Color = _road_state.encoded(id)
	var end := mini(last, lane.size()-1)
	for i in range(end+1):
		if i > 0:
			station += lane[i-1].distance_to(lane[i])
		var tangent := lane[mini(i+1,end)] - lane[maxi(0,i-1)]
		var normal := tangent.normalized().orthogonal() * half_width
		# Keep the entire connecting path full width. Only free ends taper.
		var fade := 1.0 if i <= junction else minf(1., .50 + float(end-i)*.30)
		vertices.append(lane[i] - normal * fade)
		vertices.append(lane[i] + normal * fade)
		uv.append(Vector2(-1,station))
		uv.append(Vector2(1,station))
		colors.append(color)
		colors.append(color)
		if i > 0:
			var j := start + 2*i
			indices.append_array(PackedInt32Array([j-2,j,j-1,j-1,j,j+1]))
	local_lanes.append({"province":id,"points":lane.slice(0,end+1),"width_map_units":half_width*2})

func set_smoke_zoom(zoom: float) -> void:
	_smoke_zoom = zoom
	if not is_instance_valid(_smoke):
		return
	var opacity := smoothstep(7.5, 12.5, zoom)
	_smoke.visible = opacity > .001 and _smoke.mesh != null
	_smoke.self_modulate = Color(1,1,1,opacity)

func _chimneys(sources: Array[Dictionary]) -> void:
	if not is_instance_valid(_smoke):
		return
	_smoke.mesh = null
	if not sources.is_empty():
		var vertices := PackedVector2Array()
		var uv := PackedVector2Array()
		var tint := PackedColorArray()
		var indices := PackedInt32Array()
		for object: Dictionary in sources:
			var start := vertices.size()
			var roof: Vector2 = object.point + Vector2(.1,-.08).rotated(object.angle) * object.width
			var length := clampf(object.width * 2.3, 1.0, 3.2)
			var seed := float(hash(roof) & 255) / 255.
			for corner in [Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE]:
				var offset := Vector2(corner.x, (corner.y - .5) * .63)
				vertices.append(roof + offset.rotated(-.24 + seed * .12) * length)
				tint.append(Color(seed, 1, 1, 1))
				uv.append(corner)
			for index in [0,1,2,2,1,3]:
				indices.append(start + index)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_TEX_UV] = uv
		arrays[Mesh.ARRAY_COLOR] = tint
		arrays[Mesh.ARRAY_INDEX] = indices
		var batch := ArrayMesh.new()
		batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		_smoke.mesh = batch
	set_smoke_zoom(_smoke_zoom)

func _rebuild_mesh() -> void:
	var chimneys: Array[Dictionary] = []
	cottage_count = 0
	var vertices := PackedVector2Array()
	var uv := PackedVector2Array()
	var indices := PackedInt32Array()
	var lane_vertices:=PackedVector2Array()
	var lane_uv:=PackedVector2Array()
	var lane_colors:=PackedColorArray()
	var lane_indices:=PackedInt32Array()
	local_lanes.clear()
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
		# On the Japanese road network, the first occupied lot needs its
		# street too. Only draw a branch when a building actually uses it.
		if _japan or objects.size() >= 3:
			var junction := int(plan.junction) if ends[1] > 0 else -1
			ends[0] = maxi(junction, ends[0])
			for i in (2 if _japan or objects.size() >= 12 else 1):
				var end := ends[i]
				if end < 1: continue
				var lane: PackedVector2Array = plan.lanes[i]
				if _japan:
					var station := 0.0 if i == 0 else float(plan.junction_station)
					_add_live_lane(id, lane, end, radius * (.014 if i == 0 else .010),
							station, junction if i == 0 else -1, lane_vertices, lane_uv, lane_colors, lane_indices)
				else:
					_add_lane(lane,end,radius*(.014 if i==0 else .010),vertices,uv,indices)
				local_lane_count += 1
		var fires := 0
		for object: Dictionary in objects:
			# One chimney per trade, at most two per visible town.
			if _japan and fires < 2 and object.kind in FIRES and int(object.slot) < _kinds.size():
				chimneys.append(object)
				fires += 1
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
	_chimneys(chimneys)
	mesh_builds += 1
	if is_instance_valid(_lane_layer):
		if lane_vertices.is_empty():_lane_layer.mesh=null
		else:
			var lanes:=[]
			lanes.resize(Mesh.ARRAY_MAX)
			lanes[Mesh.ARRAY_VERTEX]=lane_vertices
			lanes[Mesh.ARRAY_TEX_UV]=lane_uv
			lanes[Mesh.ARRAY_COLOR]=lane_colors
			lanes[Mesh.ARRAY_INDEX]=lane_indices
			var lane_mesh:=ArrayMesh.new()
			lane_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,lanes,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
			_lane_layer.mesh=lane_mesh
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
