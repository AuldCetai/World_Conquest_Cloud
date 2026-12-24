extends MeshInstance2D
## One immutable precision shore mesh. No per-frame geometry or land animation.
const CONFIG := "res://data/scenarios/japan_1400/shoreline.json"
const SOURCE := "res://data/scenarios/japan_1400/polygons.json"
const SURFACE := "res://map/japan_shoreline.gdshader"
var _available := false
var vertex_count := 0
var triangle_count := 0

func configure(data) -> void:
	_available = false
	mesh = null
	material = null
	if str(data.scenario.get("id", "")) != "japan_1400" or not FileAccess.file_exists(CONFIG): return
	var config: Dictionary = data._read_json(CONFIG)
	if int(config.get("schema",0)) != 1: return
	if config.get("source_sha256",{}).get("polygons.json","") != FileAccess.get_sha256(SOURCE): return
	var path := str(config.get("mesh",""))
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != config.get("mesh_sha256",""): return
	var file := FileAccess.open(path,FileAccess.READ)
	if file == null or file.get_buffer(4).get_string_from_ascii() != "WCSH" or file.get_32() != 1: return
	vertex_count = file.get_32()
	var index_count := int(file.get_32())
	if vertex_count < 4 or vertex_count > 1000000 or index_count < 6 or index_count > 6000000: return
	if file.get_length() != 16+vertex_count*32+index_count*4: return
	var packed := file.get_buffer(vertex_count*32).to_float32_array()
	var indices := file.get_buffer(index_count*4).to_int32_array()
	var vertices := PackedVector2Array();vertices.resize(vertex_count)
	var uvs := PackedVector2Array();uvs.resize(vertex_count)
	var colors := PackedColorArray();colors.resize(vertex_count)
	for i in vertex_count:
		var offset := i*8
		vertices[i] = Vector2(packed[offset],packed[offset+1])
		uvs[i] = Vector2(packed[offset+2],packed[offset+3])
		colors[i] = Color(packed[offset+4],packed[offset+5],packed[offset+6],packed[offset+7])
	# Lakes have no displaced coastline. Use their free UV.y to taper reeds
	# where a mapped stream enters or leaves the lake, just like an estuary.
	var mouths := PackedVector2Array()
	for river: Dictionary in data._read_json("res://data/scenarios/japan_1400/rivers.json").get("rivers", []):
		var line: Array = river.get("points", [])
		if line.size() < 2: continue
		if river.get("start_lake"): mouths.append(Vector2(line[0][0], line[0][1]))
		if river.get("end_lake"): mouths.append(Vector2(line[-1][0], line[-1][1]))
	for i in range(0, vertex_count - 1, 2):
		if colors[i].b < 0.75: continue
		var t := uvs[i].x / maxf(.001, uvs[i].x - uvs[i + 1].x)
		var bank := vertices[i].lerp(vertices[i + 1], t)
		var distance := 1.6
		for p in mouths: distance = minf(distance, bank.distance_to(p))
		uvs[i].y = distance
		uvs[i + 1].y = distance
	var arrays := [];arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var surface := ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var ground: Texture2D = data.load_texture("res://Assets/terrain/japan_1400_ground.jpg")
	var detail: Texture2D = data.load_texture("res://Assets/terrain/ground_micro_detail.png")
	if ground == null or detail == null: return
	var paint := ShaderMaterial.new()
	paint.shader = load(SURFACE) as Shader
	paint.set_shader_parameter("ground_texture",ground)
	paint.set_shader_parameter("micro_material",detail)
	paint.set_shader_parameter("world_size",data.map_size)
	mesh = surface
	material = paint
	use_parent_material = false
	triangle_count = index_count/3
	_available = true

func is_available() -> bool:
	return _available

func set_zoom(value: float) -> void:
	if material != null:
		material.set_shader_parameter("view_zoom",value)
		const Detail = preload("res://map/japan_closeup.gd")
		material.set_shader_parameter("closeup", smoothstep(7.0,12.0,Detail.visual_zoom(value)) if Detail.enabled else 0.0)

func get_debug_stats() -> Dictionary:
	return {"available":_available,"vertices":vertex_count,"triangles":triangle_count,"draw_calls":1 if _available else 0,"animated_land":false}
