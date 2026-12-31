extends Node2D
## Exact province-clipped curved roads; two retained batches. Development only
## updates the small shader lookup, never camera-time or daily road geometry.
const DATA := "res://data/scenarios/japan_1400/roads.json"
const PARTITIONS := "res://data/scenarios/japan_1400/road_provinces.json"
const SURFACE := "res://map/road_surface.gdshader"
const State = preload("res://map/road_development.gd")
const Detail = preload("res://map/japan_closeup.gd")
const ATLAS := "res://data/scenarios/japan_1400/atlas_roads.bin"
var _atlas: MeshInstance2D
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
var _source_sha256 := ""
var _road_state
var _data
var _ming_towns: Node2D
var _border_roads := {}
var _pick_rows := PackedFloat32Array()
var _pick_indices := PackedInt32Array()
var _pick_groups: Array[PackedInt32Array] = []

func configure(data) -> void:
	_ming_towns = null
	_border_roads = {}
	if is_instance_valid(_atlas):
		_atlas.free()
	_atlas = null
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	_data=data
	mesh_builds=0;road_count=0;point_count=0;triangle_count=0
	vertex_count=0;mesh_bytes=0;data_loads=0;active=false
	_source_sha256="";_road_state=null
	_pick_rows=PackedFloat32Array()
	_pick_indices=PackedInt32Array()
	_pick_groups.clear()
	if data==null or str(data.scenario.get("id",""))!="japan_1400":
		_update_visibility()
		return
	if not FileAccess.file_exists(PARTITIONS):
		_update_visibility()
		return
	var config: Dictionary=data._read_json(PARTITIONS)
	if int(config.get("schema",0))!=1 or config.get("map_id","")!="japan_1400":return
	_source_sha256=FileAccess.get_sha256(DATA)
	if config.get("source_sha256",{}).get("roads.json","")!=_source_sha256:
		push_error("Province road cache is stale. Run tools/prepare_road_provinces.py.")
		_update_visibility()
		return
	var file:=FileAccess.open(str(config.get("binary","")),FileAccess.READ)
	if file==null or file.get_buffer(4).get_string_from_ascii()!="WRPV" or file.get_32()!=1:return
	data_loads=1
	_road_state=State.new()
	# Preserve every mainland index and add island roads to the same batches,
	# visibility lookup and click index. A legacy save loads no region modules.
	var province_ids: Array = config.get("province_ids", [])
	var roads := {}
	var ribbons := {}
	var baked: Array[Dictionary] = []
	for region: Dictionary in data.modules:
		var paths: Dictionary = region.get("road_paths", {})
		var plan: Dictionary = region.get("road_mesh",{})
		var use_mesh: bool = not plan.is_empty() and FileAccess.get_sha256(plan.path) == plan.sha256
		if use_mesh:
			baked.append({"id":region.id,"plan":plan,"file":FileAccess.open(plan.path,FileAccess.READ)})
		for id: String in paths:
			if not data.provinces.has(id): continue
			if not province_ids.has(id): province_ids.append(id)
			roads[id] = paths[id]
			if not use_mesh: ribbons[id] = paths[id]
			road_count += paths[id].size()
			for strip: Array in paths[id]: point_count += strip.size()
		for owner: String in region.get("road_joins", {}):
			_border_roads[owner] = _border_roads.get(owner, []) + region.road_joins[owner]
	# Keep existing Korean mesh/atlas records and add only the other side
	# of the border. Assign each half to its actual province for fog and paving.
	for id: String in _border_roads:
		if not data.provinces.has(id): continue
		var strips: Array = _border_roads[id]
		if not province_ids.has(id): province_ids.append(id)
		roads[id] = roads.get(id, []) + strips
		ribbons[id] = ribbons.get(id, []) + strips
		road_count += strips.size()
		for strip: Array in strips: point_count += strip.size()
	_road_state.configure(data,province_ids,true)
	for section: Dictionary in config.get("meshes",[]):
		file.seek(int(section.offset))
		var count:=file.get_32()
		var index_count:=file.get_32()
		var records:=file.get_buffer(count*24).to_float32_array()
		var indices:=file.get_buffer(index_count*4).to_int32_array()
		if records.size()!=count*6 or indices.size()!=index_count:continue
		var shoulder:=str(section.name)=="shoulders"
		_assign_links(records, data.road_chart.meshes.japan[section.name])
		_append_roads(ribbons, records, indices, shoulder)
		for batch: Dictionary in baked:
			_append_clipped(batch.file,batch.plan,section.name,records,indices,batch.id)
		count = records.size() / 6
		index_count = indices.size()
		var vertices:=PackedVector2Array()
		var uv:=PackedVector2Array()
		var colors:=PackedColorArray()
		vertices.resize(count);uv.resize(count);colors.resize(count)
		for i in count:
			var offset:=i*6
			vertices[i]=Vector2(records[offset],records[offset+1])
			uv[i]=Vector2(records[offset+2],records[offset+3])
			var province:=int(records[offset+4])
			colors[i]=Color(float(province>>8)/255.,records[offset+5],float(province%256)/255.,1.)
		var arrays:=[]
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX]=vertices
		arrays[Mesh.ARRAY_TEX_UV]=uv
		arrays[Mesh.ARRAY_COLOR]=colors
		arrays[Mesh.ARRAY_INDEX]=indices
		var batch:=ArrayMesh.new()
		batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		var shader:=ShaderMaterial.new()
		shader.shader=load(SURFACE) as Shader
		shader.set_shader_parameter("province_state",_road_state.texture)
		shader.set_shader_parameter("province_count",float(_road_state.width))
		if not shoulder:
			_pick_rows=records
			_pick_indices=indices
		shader.set_shader_parameter("shoulder",shoulder)
		shader.set_shader_parameter("base_color",Color(.48,.44,.34,.36) if shoulder else Color(.71,.65,.53,.80))
		var instance:=MeshInstance2D.new()
		instance.name="RoadShoulders" if shoulder else "RoadSurface"
		instance.mesh=batch;instance.material=shader
		add_child(instance)
		triangle_count+=index_count/3;vertex_count+=count
		mesh_bytes+=count*32+index_count*4
	if get_child_count()==2:
		mesh_builds=1;active=true
		_prepare_atlas(str(config.get("binary_sha256","")), roads)
	road_count+=int(config.get("road_count",0))
	point_count+=int(config.get("point_count",0))
	_update_visibility()

# Reuse the two mainland batches and their hit tests. Module indices are
# local, so a new island chain cannot shift the ownership of an older road.
func _assign_links(records: PackedFloat32Array, links: Array) -> void:
	for i in links.size():
		records[i*6+4] = _road_state.link_start + int(links[i])

func _append_clipped(file: FileAccess, plan: Dictionary, layer: String, records: PackedFloat32Array, indices: PackedInt32Array, region: String) -> void:
	var section: Array = plan[layer]
	file.seek(int(section[0]))
	var points := file.get_buffer(int(section[1])*24).to_float32_array()
	var faces := file.get_buffer(int(section[2])*4).to_int32_array()
	var start := records.size()/6
	_assign_links(points, _data.road_chart.meshes[region][layer])
	for i in faces.size(): faces[i] += start
	records.append_array(points)
	indices.append_array(faces)

# Each station is [x, y, miter_x, miter_y, distance]. At a province seam,
# both sides use identical vertex positions and UVs, but distinct owners.
func _append_roads(roads: Dictionary, records: PackedFloat32Array, indices: PackedInt32Array, shoulder: bool) -> void:
	var radius := .295 * .5 + (SHOULDER if shoulder else 0.)
	for id: String in roads:
		var keys: Array = _data.road_chart.strips.get(id,[])
		var first: int = keys.size() - roads[id].size()
		for j in roads[id].size():
			var strip: Array = roads[id][j]
			var province: int = _road_state.link_start + int(keys[first+j])
			for i in strip.size():
				var v: Array = strip[i]
				var k := records.size() / 6
				for side in [-1., 1.]:
					records.append_array(PackedFloat32Array([v[0] + side * radius * v[2],
						v[1] + side * radius * v[3], side, v[4], province, 0.]))
				if i > 0:
					indices.append_array(PackedInt32Array([k-2, k-1, k, k, k-1, k+1]))

func bind_ming(layer: Node2D) -> void:
	_ming_towns = layer

func apply_snapshot(state: Dictionary, visibility_changed: bool=false) -> void:
	if _road_state!=null:_road_state.apply_snapshot(state,visibility_changed)
	if is_instance_valid(_ming_towns): _ming_towns.apply_road_snapshot(state,visibility_changed)

func is_paved(province_id: String) -> bool:
	if _in_ming(province_id): return _ming_towns.paved(province_id)
	return _road_state!=null and _road_state.paved(province_id)

func upgrade_level(province_id: String) -> int:
	if _in_ming(province_id): return _ming_towns.upgrade_level(province_id)
	return _road_state.upgrade_level(province_id) if _road_state!=null else 0

func _in_ming(id: String) -> bool:
	return is_instance_valid(_ming_towns) and _data.provinces.get(id,{}).get("region_pack","")=="ming"

# U=0 is the centre of each road strip, including triangles cut at a border.
# Group on the first right click only. No JSON reread or work during pan/zoom.
func _index_strips() -> void:
	for id in _road_state.ids:
		_pick_groups.append(PackedInt32Array())
	for i in range(0, _pick_indices.size(), 3):
		var row := _pick_indices[i]*6
		if _pick_rows[row+5] < .5:
			_pick_groups[_road_state.owner_index(int(_pick_rows[row+4]))].append(i)

func _center_at(a: int, b: int) -> Vector2:
	var u := _pick_rows[a+2]
	var f := u / (u - _pick_rows[b+2])
	return Vector2(lerpf(_pick_rows[a], _pick_rows[b], f),
		lerpf(_pick_rows[a+1], _pick_rows[b+1], f))

func road_at(world_position: Vector2, tolerance: float) -> String:
	if not active or tolerance < 0.0:
		return ""
	# Only the already streamed Ming cells know their exact rendered bends.
	# A miss here must not trigger the large legacy Japan click index.
	if is_instance_valid(_ming_towns):
		var province: String = _data.pick(world_position, false)
		if _in_ming(province):
			var found: String = _ming_towns.road_at(world_position, tolerance)
			if not found.is_empty() or not _border_roads.has(province): return found
			if not is_visible_in_tree() or not _road_state.selectable(province): return ""
			# Test only the clicked province's short connectors. No world index.
			var keys: Array = _data.road_chart.strips[province]
			var first: int = keys.size() - _border_roads[province].size()
			for j in _border_roads[province].size():
				if not _road_state.shown(_road_state.link_start+int(keys[first+j])): continue
				var path: Array = _border_roads[province][j]
				var prev := Vector2(path[0][0], path[0][1])
				for i in range(1, path.size()):
					var next := Vector2(path[i][0], path[i][1])
					var foot := Geometry2D.get_closest_point_to_segment(world_position, prev, next)
					if world_position.distance_squared_to(foot) <= tolerance * tolerance: return province
					prev = next
			return ""
	if not is_visible_in_tree(): return ""
	if _pick_groups.is_empty():
		_index_strips()
	var nearest := tolerance*tolerance
	var result := ""
	for i in _pick_groups.size():
		var id: String = _road_state.ids[i]
		var bounds: Rect2 = _data.bounds[id]
		if not bounds.grow(tolerance+.001).has_point(world_position) or not _road_state.selectable(id):
			continue
		for offset: int in _pick_groups[i]:
			var a := _pick_indices[offset]*6
			if not _road_state.shown(int(_pick_rows[a+4])): continue
			var b := _pick_indices[offset+1]*6
			var c := _pick_indices[offset+2]*6
			var left_a := _pick_rows[a+2] < 0.
			var left_b := _pick_rows[b+2] < 0.
			var left_c := _pick_rows[c+2] < 0.
			if left_a == left_b and left_b == left_c:
				continue
			var start := _center_at(a,b) if left_a != left_b else _center_at(a,c)
			var end := _center_at(b,c) if left_b != left_c else _center_at(a,c)
			var distance := world_position.distance_squared_to(Geometry2D.get_closest_point_to_segment(world_position,start,end))
			if distance <= nearest:
				nearest = distance
				result = id
	return result

func set_map_mode(mode: String) -> void:
	_mode=mode
	_update_visibility()

func set_zoom(zoom: float) -> void:
	_zoom=zoom
	_update_visibility()

func _update_visibility() -> void:
	var opacity:=smoothstep(2.,6.,_zoom)
	visible=active and _mode in MODES and opacity>.001
	modulate=Color(1,1,1,opacity*(.88 if _mode=="Terrain" else .78))
	if _atlas != null:
		_atlas.visible = Detail.enabled and _mode in ["Political","Terrain","Provinces"] and _zoom > .62 and _zoom < 5.7
		if _atlas.visible:
			_atlas.material.set_shader_parameter("zoom", _zoom)

# The regional ribbon is a separate, non-interactive sibling under the same
# fog and world transform. Detailed road picking and bridge visibility still
# follow the two full-resolution batches above.
func _prepare_atlas(digest: String, roads: Dictionary) -> void:
	if get_parent()==null or not FileAccess.file_exists(ATLAS): return
	var source := FileAccess.open(ATLAS,FileAccess.READ)
	if source == null or source.get_buffer(4).get_string_from_ascii()!="JAR1": return
	if source.get_buffer(64).get_string_from_ascii()!=digest: return
	var bytes := source.get_length()-source.get_position()
	if bytes <= 0 or bytes%36 != 0: return
	var rows := source.get_buffer(bytes).to_float32_array()
	var atlas: Array = _data.road_chart.meshes.japan.atlas
	for i in atlas.size():
		rows[i*9+8] = (_road_state.link_start + int(atlas[i]))*4 + int(rows[i*9+8])%4
	for id: String in roads:
		var keys: Array = _data.road_chart.strips.get(id,[])
		var first: int = keys.size() - roads[id].size()
		for j in roads[id].size():
			var strip: Array = roads[id][j]
			var province: int = _road_state.link_start + int(keys[first+j])
			# One visibility threshold across a land network, including
			# shared approaches. Only isolated short quay roads fade sooner.
			var tier := 3 if roads[id].size()==1 and float(strip[-1][4]) < 8. else 2
			for i in range(1, strip.size()):
				var a: Array = strip[i-1]
				var b: Array = strip[i]
				rows.append_array(PackedFloat32Array([a[0], a[1], a[2], a[3],
					b[0], b[1], b[2], b[3], province*4+tier]))
	var count := rows.size() / 9
	var vertices := PackedVector2Array()
	var normals := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	vertices.resize(count*4)
	normals.resize(count*4)
	colors.resize(count*4)
	indices.resize(count*6)
	for i in count:
		var line := i*9
		var p := int(rows[line+8])
		var code := p >> 2
		var color := Color(float(code>>8)/255.,float(code&255)/255.,float((p&3)*2)/255.,1.)
		for end in 2:
			var j := line+4*end
			var k := 4*i+2*end
			vertices[k] = Vector2(rows[j],rows[j+1])
			vertices[k+1] = vertices[k]
			normals[k] = Vector2(rows[j+2],rows[j+3])
			normals[k+1] = -normals[k]
			colors[k] = color
			colors[k+1] = Color(color.r,color.g,color.b+1./255.,1.)
		var offset := i*6
		var base := i*4
		indices[offset] = base
		indices[offset+1] = base+1
		indices[offset+2] = base+2
		indices[offset+3] = base+2
		indices[offset+4] = base+1
		indices[offset+5] = base+3
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var surface := ShaderMaterial.new()
	surface.shader = preload("res://map/japan_atlas_roads.gdshader")
	surface.set_shader_parameter("province_state",_road_state.texture)
	surface.set_shader_parameter("province_count",float(_road_state.width))
	_atlas = MeshInstance2D.new()
	_atlas.name = "JapanAtlasRoads"
	_atlas.mesh = mesh
	_atlas.material = surface
	get_parent().add_child(_atlas)
	get_parent().move_child(_atlas,get_index())

func debug_stats() -> Dictionary:
	return {"active":active,"visible":visible,"mode":_mode,"zoom":_zoom,
		"mesh_builds":mesh_builds,"roads":road_count,"points":point_count,
		"triangles":triangle_count,"vertices":vertex_count,"mesh_bytes":mesh_bytes,
		"data_loads":data_loads,"draw_calls":get_child_count(),"source_sha256":_source_sha256,
		"paved_provinces":_road_state.paved_count if _road_state!=null else 0,
		"state_updates":_road_state.updates if _road_state!=null else 0}
