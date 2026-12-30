extends MeshInstance2D
## Reuse the exact triangulation used for the terra incognita veil. The
## sparse relief pages are data textures, not new provinces or visibility.
const Detail = preload("res://map/japan_closeup.gd")
const PATH := "res://data/regions/bluewater/island_relief.bin"
var _last_zoom := -1.0
var _last_detail := false
var atlas_bytes := 0
var australia_bytes := 0

func configure(data, surface: ArrayMesh = null) -> void:
	name = "IslandRelief"
	if int(data.scenario.get("ocean_expansion_version",0)) != 1: return
	if surface == null:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = data.uncharted_vertices
		surface = ArrayMesh.new()
		surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var file := FileAccess.open(PATH,FileAccess.READ)
	if file == null or file.get_length() < 96 or file.get_length() > 32*1024*1024: return
	if file.get_buffer(4).get_string_from_ascii() != "ISL1": return
	var cols := file.get_32()
	var rows := file.get_32()
	var side := file.get_32()
	var pitch := file.get_32()
	var page := file.get_32()
	var start := file.get_buffer(8)
	if cols < 1 or rows < 1 or cols > 1024 or rows > 1024 or side < 1 or side > 4096: return
	if pitch != 3 or page != 24: return
	file.seek(96) # source hashes are tested offline
	var end_lookup := 2*cols*rows
	var expected := end_lookup+4*side*side
	var blob := file.get_buffer(file.get_length()-file.get_position()).decompress(expected,FileAccess.COMPRESSION_DEFLATE)
	if blob.size()!=expected: return
	var index := Image.create_from_data(cols,rows,false,Image.FORMAT_RG8,blob.slice(0,end_lookup))
	var relief := Image.create_from_data(side,side,false,Image.FORMAT_RGBA8,blob.slice(end_lookup))
	var ink := ShaderMaterial.new()
	ink.shader = preload("res://map/island_relief.gdshader")
	ink.set_shader_parameter("island_index",ImageTexture.create_from_image(index))
	ink.set_shader_parameter("island_pages",ImageTexture.create_from_image(relief))
	ink.set_shader_parameter("info",Vector4(start.decode_s32(0),start.decode_s32(4),pitch*page,page))
	ink.set_shader_parameter("inhabited",data.scenario.has("southern_expansion_version"))
	ink.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
	ink.set_shader_parameter("groves",preload("res://Assets/terrain/forest_topdown_tile.png"))
	ink.set_shader_parameter("ground",preload("res://Assets/terrain/ground_micro_detail.png"))
	atlas_bytes = expected
	australia_bytes = 0
	if data.scenario.has("southern_expansion_version"): _load_australia(ink)
	material = ink
	mesh = surface
	update_camera(Rect2(),1.)

func update_camera(_visible_rect: Rect2, zoom: float) -> void:
	if material == null or (_last_zoom == zoom and _last_detail == Detail.enabled): return
	_last_zoom = zoom
	_last_detail = Detail.enabled
	material.set_shader_parameter("camera_zoom", zoom)
	material.set_shader_parameter("detailed", Detail.enabled)

# Two world-space data fields shared by all island batches. Decode once,
# independently of campaign saves and the original shore survey.
func _load_australia(ink: ShaderMaterial) -> void:
	const FILE := "res://data/regions/southern/australia.bin"
	const WIDTH := 2048
	const HEIGHT := 1664
	const CUT := WIDTH * HEIGHT * 4
	const TOTAL := CUT + WIDTH * HEIGHT
	if not FileAccess.file_exists(FILE): return
	var file := FileAccess.open(FILE,FileAccess.READ)
	if file == null or file.get_length() < 12 or file.get_length() > TOTAL + 4096: return
	if file.get_buffer(4).get_string_from_ascii() != "AUR1": return
	if file.get_32() != WIDTH or file.get_32() != HEIGHT: return
	var fields := file.get_buffer(file.get_length()-12).decompress(TOTAL,FileAccess.COMPRESSION_DEFLATE)
	if fields.size() != TOTAL: return
	var hills := Image.create_from_data(WIDTH,HEIGHT,false,Image.FORMAT_RGBA8,fields.slice(0,CUT))
	var habitat := Image.create_from_data(WIDTH/2,HEIGHT/2,false,Image.FORMAT_RGBA8,fields.slice(CUT))
	hills.generate_mipmaps()
	habitat.generate_mipmaps()
	ink.set_shader_parameter("au_hills",ImageTexture.create_from_image(hills))
	ink.set_shader_parameter("au_habitat",ImageTexture.create_from_image(habitat))
	ink.set_shader_parameter("au_enabled",true)
	australia_bytes = hills.get_data_size() + habitat.get_data_size()
