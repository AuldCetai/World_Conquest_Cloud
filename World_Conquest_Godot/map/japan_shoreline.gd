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
	var arrays := [];arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var surface := ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var ground: Texture2D = data.load_texture("res://assets/terrain/japan_1400_ground.jpg")
	var detail: Texture2D = data.load_texture("res://assets/terrain/ground_micro_detail.png")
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
	if material != null: material.set_shader_parameter("view_zoom",value)

func get_debug_stats() -> Dictionary:
	return {"available":_available,"vertices":vertex_count,"triangles":triangle_count,"draw_calls":1 if _available else 0,"animated_land":false}
