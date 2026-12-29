extends "res://map/landscape_layer.gd"
## Permanent channel, bank and lake meshes. Surveyed offline using the same
## centreline coordinates as settlement and road placement. No camera rebuild.
const WATER_FILE := "res://data/regions/ming/water.bin"
const LAKE_SHADER := preload("res://map/ming_water_lakes.gdshader")
const CURRENT_SHADER := preload("res://map/ming_water_current.gdshader")
const TRAFFIC_SHADER := preload("res://map/ming_water_traffic.gdshader")
const TRAFFIC := "res://data/regions/ming/water_traffic.bin"
var motion_enabled := true
var _boats: MeshInstance2D
var _limits := Rect2()

func configure(value: MapData) -> void:
	data = value
	active = false
	_boats = null
	river_mesh_builds = 0
	river_count = 0
	river_points = 0
	river_triangles = 0
	for child in get_children():
		remove_child(child)
		child.queue_free()
	hide()
	if data == null or not data.modules.any(func(region: Dictionary): return region.id == "ming"):
		return
	var file := FileAccess.open(WATER_FILE, FileAccess.READ)
	if not file or file.get_length() <= 32 or file.get_buffer(8).get_string_from_ascii() != "MNGWTR01":
		push_error("Missing or invalid Ming hydrography")
		return
	var reaches := file.get_32()
	var points := file.get_32()
	var n := file.get_32()
	var faces := file.get_32()
	var m := file.get_32()
	var lake_faces := file.get_32()
	var size := 40*n + 4*faces + 16*m + 4*lake_faces
	if reaches < 1 or n != 2*points or points < 2*reaches or faces != (points-reaches)*6 or m < 3 or lake_faces < 3 or lake_faces % 3 or size > 33554432:
		push_error("Ming hydrography has invalid mesh counts")
		return
	var raw := file.get_buffer(file.get_length()-32).decompress(size,FileAccess.COMPRESSION_DEFLATE)
	if raw.size() != size:
		push_error("Truncated Ming hydrography")
		return
	var water := ShaderMaterial.new()
	var pattern := data.load_texture("res://Assets/terrain/sea_sky_noise.png")
	water.shader = CURRENT_SHADER
	water.set_shader_parameter("pattern",pattern)
	water.set_shader_parameter("estuary_fade",true)
	var banks := water.duplicate() as ShaderMaterial
	banks.set_shader_parameter("bank_pass",true)
	var lakes := ShaderMaterial.new()
	lakes.shader = LAKE_SHADER
	lakes.set_shader_parameter("pattern",pattern)

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	var start := 40*n + 4*faces
	arrays[Mesh.ARRAY_VERTEX] = raw.slice(8*n,16*n).to_vector2_array()
	arrays[Mesh.ARRAY_TEX_UV] = raw.slice(16*n,24*n).to_vector2_array()
	arrays[Mesh.ARRAY_COLOR] = raw.slice(24*n,40*n).to_color_array()
	arrays[Mesh.ARRAY_INDEX] = raw.slice(40*n,start).to_int32_array()
	_surface("MingBanks",arrays,banks)
	arrays[Mesh.ARRAY_VERTEX] = raw.slice(0,8*n).to_vector2_array()
	_surface("MingRivers",arrays,water)
	arrays[Mesh.ARRAY_VERTEX] = raw.slice(start,start+8*m).to_vector2_array()
	arrays[Mesh.ARRAY_TEX_UV] = raw.slice(start+8*m,start+16*m).to_vector2_array()
	arrays[Mesh.ARRAY_COLOR] = null
	arrays[Mesh.ARRAY_INDEX] = raw.slice(start+16*m).to_int32_array()
	_surface("MingLakes",arrays,lakes)
	_traffic()
	river_mesh_builds = 1
	river_count = reaches
	river_points = points
	river_triangles = (2*faces+lake_faces)/3
	active = true
	set_view_zoom(view_zoom)
	set_map_mode(mode)

func set_map_mode(value: String) -> void:
	super.set_map_mode(value)
	# Keep the receiving body opaque over the submerged course of a river.
	if active:
		get_node("MingLakes").modulate.a = 1.

func _surface(label: String, arrays: Array, effect: ShaderMaterial) -> void:
	var surface := ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var node := MeshInstance2D.new()
	node.name = label
	node.mesh = surface
	node.material = effect
	add_child(node)

func set_motion_enabled(enabled: bool) -> void:
	motion_enabled = enabled
	# The batch also holds permanent ramps, decks and approach roads.
	if _boats != null:
		(_boats.material as ShaderMaterial).set_shader_parameter("motion_enabled", enabled)

func set_camera(zoom: float, shift: Vector2, viewport_size: Vector2, map_mode: String) -> void:
	if _boats == null: return
	var detail := smoothstep(1.3,3.8,zoom)
	var inside := detail > 0. and Rect2(-shift / zoom,viewport_size / zoom).intersects(_limits)
	_boats.visible = inside
	_boats.modulate.a = detail

func _traffic() -> void:
	var file := FileAccess.open(TRAFFIC,FileAccess.READ)
	if not file or file.get_length() <= 24 or file.get_buffer(8).get_string_from_ascii() != "MNGBOAT1":
		push_error("Missing or invalid Ming ferry survey")
		return
	var n := file.get_32()
	var faces := file.get_32()
	var columns := file.get_32()
	var rows := file.get_32()
	var offset := n*32 + faces*4
	if n < 3 or faces < 3 or faces % 3 or rows < 1 or rows > 1024 or columns < 3 or columns > 512 or offset > 16777216:
		push_error("Invalid Ming ferry counts")
		return
	var size := offset + columns*rows*16
	var raw := file.get_buffer(file.get_length()-24).decompress(size,FileAccess.COMPRESSION_DEFLATE)
	if raw.size() != size:
		push_error("Truncated Ming ferry paths")
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = raw.slice(0,n*8).to_vector2_array()
	arrays[Mesh.ARRAY_TEX_UV] = raw.slice(n*8,n*16).to_vector2_array()
	arrays[Mesh.ARRAY_COLOR] = raw.slice(n*16,n*32).to_color_array()
	arrays[Mesh.ARRAY_INDEX] = raw.slice(n*32,offset).to_int32_array()
	var fleet := ShaderMaterial.new()
	fleet.shader = TRAFFIC_SHADER
	fleet.set_shader_parameter("motion_enabled", motion_enabled)
	var records := Image.create_from_data(columns,rows,false,Image.FORMAT_RGBAF,raw.slice(offset))
	fleet.set_shader_parameter("tracks",ImageTexture.create_from_image(records))
	_surface("MingFerries",arrays,fleet)
	_boats = get_node("MingFerries")
	var area := _boats.mesh.get_aabb()
	_limits = Rect2(area.position.x,area.position.y,area.size.x,area.size.y)
	_boats.hide()
