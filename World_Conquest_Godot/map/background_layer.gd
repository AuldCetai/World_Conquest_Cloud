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

func _bind_elevations() -> void:
	var file := FileAccess.open("res://data/scenarios/japan_1400/relief.bin", FileAccess.READ)
	if file == null: return
	var w := file.get_32()
	var h := file.get_32()
	if w < 1 or h < 1 or w > 4096 or h > 4096 or w * h != file.get_length() - 8: return
	var grid := Image.create_from_data(w,h,false,Image.FORMAT_R8,file.get_buffer(w*h))
	_elevations = ImageTexture.create_from_image(grid)
	_detail_material.set_shader_parameter("elevations",_elevations)
	_detail_material.set_shader_parameter("has_elevations",true)

func set_view_zoom(value: float) -> void:
	view_zoom = value
	if _detail_material != null:
		_detail_material.set_shader_parameter("view_zoom", value)
		var close_detail := preload("res://map/japan_closeup.gd").enabled
		if not close_detail and _elevations != null:
			# The material holds a second reference to the elevation texture.
			_detail_material.set_shader_parameter("has_elevations", false)
			_detail_material.set_shader_parameter("elevations", null)
			_elevations = null
		elif value > 7.0 and close_detail and _elevations == null:
			_bind_elevations()
		_detail_material.set_shader_parameter("close_detail", close_detail)

func set_map_mode(value: String) -> void:
	_map_mode = value
	if _detail_material != null: _detail_material.set_shader_parameter("detail_enabled", value in NATURAL_MODES)

func set_detail_strength(value: float) -> void:
	_detail_strength = clampf(value, 0, 2)
	if _detail_material != null: _detail_material.set_shader_parameter("detail_strength", _detail_strength)

func configure(value: MapData, landscape_texture: Texture2D = null) -> void:
	data = value
	landscape = landscape_texture
	material = null
	_detail_material = null
	_elevations = null
	_textures.clear()
	texture_loads = 0
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS if landscape != null else CanvasItem.TEXTURE_FILTER_LINEAR
	if data != null and str(data.scenario.get("id", "")) == "japan_1400" and landscape != null:
		_configure_detail()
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
