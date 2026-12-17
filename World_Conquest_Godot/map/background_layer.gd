extends Node2D
const MapData = preload("res://map/map_data.gd")
## The original world-coordinate illustration; Japan optionally adds a small
## repeatable micro material above its coherent DEM ground. No frame generation.
const DETAIL_CONFIG := "res://data/scenarios/japan_1400/ground_detail.json"
const DETAIL_SHADER := "res://map/ground_detail.gdshader"
const NATURAL_MODES := ["Political", "Provinces", "Terrain"]
var data: MapData
var landscape: Texture2D
var view_zoom := 1.0
var _map_mode := "Political"
var _detail_strength := 1.0
var _detail_material: ShaderMaterial
var _textures: Array[Texture2D] = []
var texture_loads := 0
var _elevations: ImageTexture
var _meadow: ImageTexture
var _understory: ImageTexture
var _atlas: Node2D
var _regions: Node2D
var atlas_weight := 0.0
const ATLAS_PATH := "res://assets/terrain/japan_atlas.png"

# Retained land pass under political colours, physical waterways, infrastructure
# and fog. Only the four reusable materials come from the concept artwork.
func _update_atlas() -> void:
	const Detail = preload("res://map/japan_closeup.gd")
	if not Detail.enabled or _detail_material == null or _map_mode not in NATURAL_MODES or view_zoom >= 11.5:
		if _atlas and _atlas.visible: _atlas.hide()
		if atlas_weight == 1.0 and _detail_material:
			_detail_material.set_shader_parameter("opaque_atlas",false)
		atlas_weight = 0.0
		return
	if _elevations == null: _bind_elevations()
	if _elevations == null: return
	if _atlas == null:
		if not ResourceLoader.exists(ATLAS_PATH): return
		var pigments := load(ATLAS_PATH) as Texture2D
		if pigments == null: return
		var shader := ShaderMaterial.new()
		shader.shader = load("res://map/japan_atlas.gdshader")
		shader.set_shader_parameter("paints",pigments)
		shader.set_shader_parameter("summit",load("res://assets/terrain/japan_atlas_fuji.png"))
		shader.set_shader_parameter("world_size",data.map_size)
		for slot in ["land_coverage","biome_mask","land_noise"]:
			shader.set_shader_parameter(slot,_detail_material.get_shader_parameter(slot))
		preload("res://map/sakura.gd").bind_groves(shader)
		_atlas = Node2D.new()
		_atlas.name = "JapanAtlas"
		_atlas.material = shader
		_atlas.draw.connect(_draw_atlas)
		add_child(_atlas)
	_atlas.material.set_shader_parameter("height_map",_elevations)
	_atlas.material.set_shader_parameter("zoom",view_zoom)
	# Individual fields, trees and mountain tiles take over before the last
	# light pass over open meadows disappears.
	var was_opaque := atlas_weight == 1.0
	atlas_weight = 1.0 - 0.55*smoothstep(2.65,6.45,view_zoom) - 0.45*smoothstep(6.45,11.5,view_zoom)
	if was_opaque != (atlas_weight == 1.0):
		_detail_material.set_shader_parameter("opaque_atlas",atlas_weight == 1.0)
	_atlas.self_modulate.a = atlas_weight
	if not _atlas.visible: _atlas.show()

func _draw_atlas() -> void:
	_atlas.draw_rect(Rect2(Vector2.ZERO,data.map_size),Color.WHITE)

func _bind_meadow() -> void:
	# Seamless data, linear RGBA: NW hillside light, drainage relief,
	# interleaved meadows, and dry tufts. Baked once; no runtime generation.
	const DATA := "res://data/scenarios/japan_1400/meadow_relief.bin"
	const SIZE := 768
	if not FileAccess.file_exists(DATA): return
	var bytes := FileAccess.get_file_as_bytes(DATA)
	if bytes.size() != SIZE * SIZE * 4: return
	var field := Image.create_from_data(SIZE,SIZE,false,Image.FORMAT_RGBA8,bytes)
	if field.generate_mipmaps() != OK: return
	_meadow = ImageTexture.create_from_image(field)
	_detail_material.set_shader_parameter("meadow",_meadow)
	_detail_material.set_shader_parameter("has_meadow",true)
	_bind_understory()

func _bind_understory() -> void:
	# The survey covers only the original chart. The island modules have
	# their own vegetation, relief and coastal fields.
	var path := "res://data/scenarios/japan_1400/understory.bin"
	if data.map_size!=Vector2(3000,2400) or not FileAccess.file_exists(path): return
	var file := FileAccess.open(path,FileAccess.READ)
	if file == null or file.get_length()<=12: return
	var width := file.get_32()
	var height := file.get_32()
	if width!=3000 or height!=2400 or file.get_32()==0: return
	var cover := file.get_buffer(file.get_length()-12).decompress(width*height,FileAccess.COMPRESSION_DEFLATE)
	if cover.size()!=width*height: return
	var field := Image.create_from_data(width,height,false,Image.FORMAT_R8,cover)
	_understory = ImageTexture.create_from_image(field)
	_detail_material.set_shader_parameter("understory",_understory)
	_detail_material.set_shader_parameter("brush",load("res://assets/terrain/forest_topdown_tile.png"))
	_detail_material.set_shader_parameter("has_understory",true)

func _bind_elevations() -> void:
	var file := FileAccess.open("res://data/scenarios/japan_1400/relief.bin", FileAccess.READ)
	if file == null: return
	var w := file.get_32()
	var h := file.get_32()
	if w < 1 or h < 1 or w > 4096 or h > 4096 or w * h != file.get_length() - 8: return
	var grid := Image.create_from_data(w,h,false,Image.FORMAT_R8,file.get_buffer(w*h))
	if grid.generate_mipmaps() != OK: return
	_elevations = ImageTexture.create_from_image(grid)
	_detail_material.set_shader_parameter("elevations",_elevations)
	_detail_material.set_shader_parameter("has_elevations",true)

func set_view_zoom(value: float) -> void:
	view_zoom = value
	if _regions: _regions.set_view(view_zoom,_map_mode)
	if _detail_material != null:
		var detail_zoom := preload("res://map/japan_closeup.gd").visual_zoom(value)
		_detail_material.set_shader_parameter("view_zoom", detail_zoom)
		var close_detail := preload("res://map/japan_closeup.gd").enabled
		if not close_detail and _elevations != null:
			if _atlas: _atlas.material.set_shader_parameter("height_map",null)
			# The material holds a second reference to the elevation texture.
			_detail_material.set_shader_parameter("has_elevations", false)
			_detail_material.set_shader_parameter("elevations", null)
			_detail_material.set_shader_parameter("has_meadow", false)
			_detail_material.set_shader_parameter("meadow", null)
			_detail_material.set_shader_parameter("has_understory",false)
			_detail_material.set_shader_parameter("understory",null)
			_detail_material.set_shader_parameter("brush",null)
			_understory = null
			_meadow = null
			_elevations = null
		elif detail_zoom > 7.0 and close_detail and _elevations == null:
			_bind_elevations()
		if detail_zoom > 7.0 and close_detail and _meadow == null and _elevations: _bind_meadow()
		_detail_material.set_shader_parameter("close_detail", close_detail)
	_update_atlas()

func set_map_mode(value: String) -> void:
	_map_mode = value
	if _regions: _regions.set_view(view_zoom,_map_mode)
	if _detail_material != null: _detail_material.set_shader_parameter("detail_enabled", value in NATURAL_MODES)
	_update_atlas()

func set_detail_strength(value: float) -> void:
	_detail_strength = clampf(value, 0, 2)
	if _detail_material != null: _detail_material.set_shader_parameter("detail_strength", _detail_strength)

func configure(value: MapData, landscape_texture: Texture2D = null) -> void:
	if _regions:
		remove_child(_regions)
		_regions.queue_free()
		_regions = null
	if _atlas:
		remove_child(_atlas)
		_atlas.queue_free()
		_atlas = null
	atlas_weight = 0.0
	data = value
	landscape = landscape_texture
	material = null
	_detail_material = null
	_elevations = null
	_understory = null
	_meadow = null
	_textures.clear()
	texture_loads = 0
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS if landscape != null else CanvasItem.TEXTURE_FILTER_LINEAR
	if data != null and str(data.scenario.get("id", "")) == "japan_1400" and landscape != null:
		_configure_detail()
	if data != null and not data.modules.is_empty():
		_regions = preload("res://map/region_landscape.gd").new()
		add_child(_regions)
		_regions.configure(data)
		_regions.set_view(view_zoom,_map_mode)
	queue_redraw()

func _load_texture(path: String) -> Texture2D:
	if path.is_empty(): return null
	var texture: Texture2D
	if ResourceLoader.exists(path): texture = load(path) as Texture2D
	if texture == null:
		if not FileAccess.file_exists(path): return null
		var source := Image.load_from_file(ProjectSettings.globalize_path(path))
		if source == null or source.is_empty(): return null
		if not source.has_mipmaps() and source.generate_mipmaps() != OK: return null
		texture = ImageTexture.create_from_image(source)
	texture_loads += 1
	_textures.append(texture)
	return texture

func _configure_detail() -> void:
	if not FileAccess.file_exists(DETAIL_CONFIG): return
	var config: Dictionary = data._read_json(DETAIL_CONFIG)
	if int(config.get("schema", 0)) != 1: return
	var micro := _load_texture(str(config.get("texture", "")))
	var land := _load_texture(str(config.get("land_mask", "")))
	var biome := _load_texture(str(config.get("biome_mask", "")))
	if micro == null or land == null or biome == null:
		_textures.clear(); return
	_detail_material = ShaderMaterial.new()
	_detail_material.shader = load(DETAIL_SHADER) as Shader
	_detail_material.set_shader_parameter("micro_material", micro)
	_detail_material.set_shader_parameter("land_noise", load("res://assets/terrain/sea_sky_noise.png"))
	_detail_material.set_shader_parameter("land_coverage", land)
	_detail_material.set_shader_parameter("biome_mask", biome)
	_detail_material.set_shader_parameter("world_size", data.map_size)
	_detail_material.set_shader_parameter("world_tile_units", maxf(1, float(config.get("world_tile_units", 16))))
	_detail_strength = clampf(float(config.get("strength", 1)), 0, 2)
	_detail_material.set_shader_parameter("detail_strength", _detail_strength)
	material = _detail_material
	set_view_zoom(view_zoom)
	set_map_mode(_map_mode)

func get_debug_stats() -> Dictionary:
	return {"active": _detail_material != null, "texture_loads": texture_loads, "view_zoom": view_zoom,
		"strength": _detail_strength, "mode": _map_mode, "world_space": true}

func _draw() -> void:
	if data == null:
		return
	if landscape != null:
		draw_texture_rect(landscape, Rect2(Vector2.ZERO, data.map_size), false)
	elif data.background != null:
		draw_texture_rect(data.background, Rect2(Vector2.ZERO, data.map_size), false)
	else:
		draw_rect(Rect2(Vector2.ZERO, data.map_size), Color("#283c46"))
