extends Node2D
## Japan's offline landscape masks/materials and a retained vector river mesh.
## The parent World node supplies camera transforms. No _process, camera-time
## geometry rebuild, simulation inference or per-province draw commands.
const MapData = preload("res://map/map_data.gd")
const Closeup = preload("res://map/japan_closeup.gd")
const SURFACE := "res://map/landscape.gdshader"
const RIVER_SURFACE := "res://map/river_surface.gdshader"
const CONFIG := "res://data/scenarios/japan_1400/landscape.json"
const RIVERS := "res://data/scenarios/japan_1400/rivers.json"
const NATURAL_MODES := ["Political", "Provinces", "Terrain"]

var data: MapData
var mode := "Political"
var active := false
var texture_loads := 0
var river_mesh_builds := 0
var river_count := 0
var river_points := 0
var river_triangles := 0
var texture_bytes := 0
var texture_bytes_estimated := false
var base_texture: Texture2D
var _materials: Array[Texture2D] = []
var _landscape: Texture2D
var _surface_material: ShaderMaterial
var _world_rect := Rect2()
var view_zoom := 1.0

func set_view_zoom(value: float) -> void:
	view_zoom = value
	var detail_zoom := Closeup.visual_zoom(value)
	if _surface_material != null:
		_surface_material.set_shader_parameter("view_zoom", value)
		_surface_material.set_shader_parameter("detail_zoom", detail_zoom)
	var detail := smoothstep(7.0, 12.0, detail_zoom) if Closeup.enabled else 0.0
	var ink := 0.
	if Closeup.enabled and data != null and data.scenario.get("id","") == "japan_1400":
		ink = (1.-smoothstep(2.7,5.6,value)) / maxf(value,.62)
	for river: MeshInstance2D in get_children():
		river.material.set_shader_parameter("closeup", detail)
		# Width correction in screen pixels. Leave the surveyed centrelines
		# (including bridge pins and connected outlets) exactly in place.
		river.material.set_shader_parameter("atlas_width", ink)

func configure(value: MapData) -> void:
	data = value
	active = false
	_materials.clear()
	_landscape = null
	base_texture = null
	_surface_material = null
	material = null
	texture_loads = 0
	river_mesh_builds = 0
	river_count = 0
	river_points = 0
	river_triangles = 0
	texture_bytes = 0
	texture_bytes_estimated = false
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	# Do not open metadata or load any Japan texture in other scenarios,
	# including the normal menu's World preload.
	if data == null or str(data.scenario.get("id", "")) != "japan_1400":
		set_map_mode(mode)
		queue_redraw()
		return
	_world_rect = Rect2(Vector2.ZERO, data.map_size)
	var config: Dictionary = data._read_json(CONFIG) if FileAccess.file_exists(CONFIG) else {}
	if int(config.get("schema", 0)) == 1:
		_configure_landscape(config)
	_configure_rivers(data._read_json(RIVERS) if FileAccess.file_exists(RIVERS) else {})
	active = _landscape != null or river_count > 0
	set_map_mode(mode)
	queue_redraw()

func _texture(path: String) -> Texture2D:
	if path.is_empty(): return null
	var texture: Texture2D
	if ResourceLoader.exists(path): texture = load(path) as Texture2D
	if texture != null:
		# These PNG import sidecars guarantee mipmaps. Do not call get_image()
		# on the normal imported route: it may read the entire texture back.
		# Debug memory is a conservative RGBA8+mip upper bound, not a readback.
		var dimensions := Vector2i(texture.get_width(), texture.get_height())
		while true:
			texture_bytes += dimensions.x * dimensions.y * 4
			if dimensions == Vector2i.ONE: break
			dimensions = Vector2i(maxi(1, dimensions.x / 2), maxi(1, dimensions.y / 2))
		texture_bytes_estimated = true
	else:
		# Source-only launch before import: prepare the CPU mip chain before
		# upload, then release the source Image. This also avoids GPU readback.
		if not FileAccess.file_exists(path): return null
		var image := Image.load_from_file(ProjectSettings.globalize_path(path))
		if image == null or image.is_empty(): return null
		if not image.has_mipmaps() and image.generate_mipmaps() != OK: return null
		texture_bytes += image.get_data_size()
		texture = ImageTexture.create_from_image(image)
	texture_loads += 1
	_materials.append(texture)
	return texture

func _configure_landscape(config: Dictionary) -> void:
	base_texture = _texture(str(config.get("base_texture", "")))
	var extent: Array = config.get("world_rect", [])
	if extent.size() == 4:
		var candidate := Rect2(float(extent[0]), float(extent[1]), float(extent[2]), float(extent[3]))
		if candidate.size.x > 0 and candidate.size.y > 0: _world_rect = candidate
	var mask := _texture(str(config.get("mask_texture", "")))
	var forest := _texture(str(config.get("forest_texture", "")))
	var field := _texture(str(config.get("field_texture", "")))
	if mask == null or forest == null or field == null: return
	_landscape = mask
	_surface_material = ShaderMaterial.new()
	_surface_material.shader = load(SURFACE) as Shader
	_surface_material.set_shader_parameter("macro_mask", mask)
	_surface_material.set_shader_parameter("forest_texture", forest)
	_surface_material.set_shader_parameter("field_texture", field)
	_surface_material.set_shader_parameter("world_size", _world_rect.size)
	_surface_material.set_shader_parameter("tile_size", maxf(1, float(config.get("tile_size", 48))))
	_surface_material.set_shader_parameter("forest_opacity", clampf(float(config.get("forest_opacity", .72)), 0, 1))
	_surface_material.set_shader_parameter("field_opacity", clampf(float(config.get("field_opacity", .62)), 0, 1))
	_surface_material.set_shader_parameter("field_rotation_enabled", config.get("blue_channel", "") == "field_rotation_turns")
	_surface_material.set_shader_parameter("view_zoom", view_zoom)
	material = _surface_material
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED

func set_map_mode(value: String) -> void:
	mode = value
	visible = active
	queue_redraw()
	# Land patterns retain their mode gate; river children remain visible.
	# Province palettes and terrain category colours are unchanged.
	self_modulate = Color(1, 1, 1, .84 if mode == "Terrain" else .72)
	for child: Node in get_children():
		if child is CanvasItem: child.modulate.a = .88 if mode == "Terrain" else .78

func _draw() -> void:
	if _landscape != null and mode in NATURAL_MODES:
		draw_texture_rect(_landscape, _world_rect, false)

# Add a short, tangent-continuous bend between original samples. Never move a
# measured vertex, mouth or fork. Segments under bridges and joining branches
# keep their straight centreline so crossings and outlets stay registered.
func _round_channel(channel: Dictionary, anchors: Array) -> void:
	var src: PackedVector2Array=channel.points
	var smooth:=PackedVector2Array([src[0]])
	var stations:=PackedFloat32Array([0.0])
	var distance:=0.0
	for i in range(1,src.size()):
		var a:=src[i-1]
		var b:=src[i]
		var length:=a.distance_to(b)
		var width:=float(channel.width)
		var fixed:bool=channel.surveyed_lake or length<maxf(.95,width*1.95)
		if not fixed:
			for mark:Vector2 in anchors:
				if Geometry2D.get_closest_point_to_segment(mark,a,b).distance_squared_to(mark)<.0025:
					fixed=true
					break
		if not fixed:
			var dir:=a.direction_to(b)
			var left:=src[i-2].direction_to(a) if i>=2 else dir
			var right:=b.direction_to(src[i+1]) if i+1<src.size() else dir
			var bend:=maxf(1.0-dir.dot(left),1.0-dir.dot(right))
			if bend>.006 and bend<1.6:
				# At most a fraction of a river width away from the mapped bed.
				var span:=minf(length*.33,width*.68)
				var u:=a+(left+dir).normalized()*span
				var v:=b-(dir+right).normalized()*span
				for f:float in [.28,.72]:
					smooth.append(a.bezier_interpolate(u,v,b,f))
					stations.append(distance+length*f)
		distance+=length
		smooth.append(b)
		stations.append(distance)
	channel.points=smooth
	channel.stations=stations

# The surveyed lake outlets contain many right-angle steps. Cut a small
# quadratic arc inside each corner, leaving a straight run at every bridge,
# junction and mouth. The distance coordinate still follows the survey.
func _close_channel(channel: Dictionary, anchors: Array) -> Dictionary:
	var points: PackedVector2Array = channel.points
	var stations: PackedFloat32Array = channel.stations
	var curve := PackedVector2Array([points[0]])
	var along := PackedFloat32Array([0.0])
	var width := float(channel.width)
	for i in range(1, points.size() - 1):
		var corner := points[i]
		var before := corner.direction_to(points[i - 1])
		var after := corner.direction_to(points[i + 1])
		var trim := minf(width * 1.65, 0.47 * minf(stations[i] - stations[i - 1], stations[i + 1] - stations[i]))
		for pin: Vector2 in anchors:
			trim = minf(trim, corner.distance_to(pin) - width * 0.65)
		if trim < 0.08 or before.dot(after) < -0.98:
			curve.append(corner)
			along.append(stations[i])
			continue
		var enter := corner + before * trim
		var leave := corner + after * trim
		for t: float in [0.0, 0.25, 0.5, 0.75, 1.0]:
			curve.append(enter.lerp(corner, t).lerp(corner.lerp(leave, t), t))
			along.append(stations[i] + trim * (2.0 * t - 1.0))
	curve.append(points[-1])
	along.append(stations[-1])
	var near := channel.duplicate()
	near.points = curve
	near.stations = along
	near.lod = 1.0
	channel.lod = 0.0
	return near

func _configure_rivers(source: Dictionary) -> void:
	if int(source.get("schema", 0)) != 1: return
	var channels: Array = []
	var by_id: Dictionary = {}
	for row: Dictionary in source.get("rivers", []):
		var points := PackedVector2Array()
		var valid := true
		for coordinates: Array in row.get("points", []):
			if coordinates.size() != 2:
				valid = false; break
			var point := Vector2(float(coordinates[0]), float(coordinates[1]))
			if not point.is_finite() or not Rect2(Vector2.ZERO, data.map_size).grow(.01).has_point(point):
				valid = false; break
			if points.is_empty() or point.distance_squared_to(points[-1]) > .000001: points.append(point)
		if not valid or points.size() < 2: continue
		var id := str(row.get("id", ""))
		# Older source-only maps have no precomputed station. They still flow in
		# point order. Production data places sea level at station zero.
		var start_station := float(row.get("flow_station_at_source", float(posmod(id.hash(), 4096)) / 32.0))
		var channel := {"id": id, "parent_id": row.get("parent_id"), "points": points,
				"width": clampf(float(row.get("width_map_units", .8)), .12, 8.0),
				"start_station": start_station, "surveyed_lake": not not row.get("start_lake"), "taper_source": not row.get("start_lake")}
		channels.append(channel)
		by_id[id] = channel
		river_count += 1
		river_points += points.size()
	if channels.is_empty(): return
	# River continuations at confluences and lake outlets have a full-width
	# head. Resolve direct joins once, even when many rivers share a basin.
	var pinned: Dictionary={}
	for row: Dictionary in data._read_json("res://data/scenarios/japan_1400/bridges.json").get("bridges",[]):
		for river: String in row.get("river_ids",[]):
			if not pinned.has(river): pinned[river]=[]
			for xy: Array in row.get("crossings",[]): pinned[river].append(Vector2(xy[0],xy[1]))
	for incoming: Dictionary in channels:
		if incoming.parent_id and by_id.has(incoming.parent_id):
			var receiving: Dictionary = by_id[incoming.parent_id]
			if not pinned.has(incoming.parent_id): pinned[incoming.parent_id]=[]
			pinned[incoming.parent_id].append(incoming.points[-1])
			if incoming.points[-1].distance_squared_to(receiving.points[0]) < .0001:
				receiving.taper_source = false
	var detailed: Array[Dictionary] = []
	for channel: Dictionary in channels:
		var points: PackedVector2Array = channel.points
		var length := 0.0
		for index in range(1, points.size()): length += points[index - 1].distance_to(points[index])
		channel["taper_length"] = minf(8.0, maxf(1.0, length * .18))
		if channel.taper_source and points[0].distance_to(points[1]) > channel.taper_length:
			points.insert(1, points[0].move_toward(points[1], channel.taper_length))
			channel.points = points
		_round_channel(channel,pinned.get(channel.id,[]))
		if channel.surveyed_lake:
			detailed.append(_close_channel(channel, pinned.get(channel.id, [])))
	channels.append_array(detailed)
	var water := ShaderMaterial.new()
	water.shader = load(RIVER_SURFACE) as Shader
	water.set_shader_parameter("pattern", data.load_texture("res://assets/terrain/sea_sky_noise.png"))
	var banks := water.duplicate() as ShaderMaterial
	banks.set_shader_parameter("bank_pass", true)
	# A stationary wet margin below the moving water. The true bank and
	# navigable channel keep the original widths used to place bridges.
	_add_river_mesh("RiverBanks", channels, 1.0, .22, banks)
	_add_river_mesh("RiverWater", channels, .92, 0.0, water)
	set_view_zoom(view_zoom)
	river_mesh_builds += 1

func _add_river_mesh(label: String, channels: Array, width_scale: float, padding: float, shader: ShaderMaterial) -> void:
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var cap_axis := PackedColorArray()
	var indices := PackedInt32Array()
	for channel: Dictionary in channels:
		var points: PackedVector2Array = channel.points
		var radius: float = float(channel.width) * width_scale * .5 + padding
		var first := vertices.size()
		var lod := float(channel.get("lod", 0.5))
		var distance := 0.0
		var start_station: float = channel.start_station
		for index in points.size():
			distance = channel.stations[index]
			var local_radius: float = radius * smoothstep(0.0, float(channel.taper_length), distance) if channel.taper_source else radius
			var before: Vector2 = (points[index] - points[maxi(0, index - 1)]).normalized()
			var after: Vector2 = (points[mini(points.size() - 1, index + 1)] - points[index]).normalized()
			if index == 0: before = after
			if index == points.size() - 1: after = before
			var normal := (before.orthogonal() + after.orthogonal()).normalized()
			if normal.length_squared() < .001: normal = after.orthogonal()
			var offset: Vector2 = normal * minf(local_radius * 2.0, local_radius / maxf(.25, absf(normal.dot(after.orthogonal()))))
			vertices.append(points[index] - offset)
			uvs.append(Vector2(-1, start_station+distance))
			vertices.append(points[index] + offset)
			uvs.append(Vector2(1, start_station+distance))
			# Blue packs the outward direction for the minimum screen width.
			# Don't expand a tapered headwater's shared zero-width vertex.
			var heading := normal.angle()/TAU+.5
			cap_axis.append(Color(.5,lod,.04+.96*wrapf(heading+.5,0.,1.) if local_radius>0. else 0.))
			cap_axis.append(Color(.5,lod,.04+.96*heading if local_radius>0. else 0.))
			if index > 0:
				var corner := first + index * 2
				for vertex: int in [corner - 2, corner - 1, corner, corner, corner - 1, corner + 1]: indices.append(vertex)
		# Both scales use exactly the same endpoint discs.
		if lod == 1.0: continue
		for end in [0, points.size()-1]:
			if channel.taper_source and end == 0: continue
			var endpoint: Vector2 = points[end]
			var tangent := (points[1]-points[0]).normalized() if end == 0 else (points[-1]-points[-2]).normalized()
			var station := start_station if end == 0 else start_station+distance
			var center := vertices.size()
			vertices.append(endpoint)
			uvs.append(Vector2(0,station))
			cap_axis.append(Color(.5,.5,1))
			for step in range(13):
				var direction := Vector2.from_angle(TAU * step / 12.0)
				var along := direction.dot(tangent)
				vertices.append(endpoint + direction * radius)
				uvs.append(Vector2(direction.dot(tangent.orthogonal()),station+along*radius))
				cap_axis.append(Color(.5+.5*along,.5,.04+.96*(direction.angle()/TAU+.5)))
				if step > 0:
					indices.append(center); indices.append(center + step); indices.append(center + step + 1)
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = cap_axis
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var item := MeshInstance2D.new()
	item.name = label
	item.mesh = mesh
	item.material = shader
	item.use_parent_material = false
	add_child(item)
	river_triangles += indices.size() / 3

func debug_stats() -> Dictionary:
	return {"active": active, "mode": mode, "visible": visible, "texture_loads": texture_loads,
		"texture_bytes": texture_bytes, "texture_bytes_estimated": texture_bytes_estimated, "river_mesh_builds": river_mesh_builds,
		"continuous_background": base_texture != null,
		"rivers": river_count, "river_points": river_points, "river_triangles": river_triangles,
		"retained_draw_calls": (1 if _landscape != null else 0) + get_child_count()}
