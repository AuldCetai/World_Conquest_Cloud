extends Node2D
## The water and distant cloud fields share one world-space draw call.
const COVERAGE := "res://Assets/terrain/japan_1400_land_coverage.png"
const NOISE := "res://Assets/terrain/sea_sky_noise.png"
const SURFACE := "res://map/sea_sky.gdshader"
var _shore: Texture2D
var _extent := Rect2()
var _zoom := 1.0
var _mode := "Political"
var _basins: MeshInstance2D
var _natural_shore: MeshInstance2D
var _surf: MeshInstance2D
var _shoreline_enabled := true
var _wave_fx := true
var _wave_clock := -1.0

func has_natural_shoreline() -> bool:
	return _shoreline_enabled and _natural_shore != null and _natural_shore.is_available()

func set_shoreline_enabled(value: bool) -> void:
	_shoreline_enabled = value
	if _natural_shore != null: _natural_shore.visible = value
	if material != null: material.set_shader_parameter("natural_shoreline",has_natural_shoreline())
	_sync_surf()

func _sync_surf() -> void:
	if _surf != null:
		_surf.visible = _wave_fx and has_natural_shoreline() and _zoom > 3.5 and preload("res://map/japan_closeup.gd").enabled
		if _surf.visible: _surf.material.set_shader_parameter("view_zoom",_zoom)

# Only used by the controlled A/B capture. Real-time water needs no process tick.
func set_wave_preview(enabled: bool, seconds: float = -1.0) -> void:
	if enabled != _wave_fx:
		_wave_fx = enabled
		_sync_surf()
	_wave_clock = seconds
	for layer in [self,_surf]:
		if layer != null and layer.material != null:
			layer.material.set_shader_parameter("preview_fx",enabled)
			layer.material.set_shader_parameter("wave_motion",enabled)
			layer.material.set_shader_parameter("preview_clock",seconds)

func configure(data, ambient: Dictionary = {}) -> void:
	if _surf != null:
		remove_child(_surf)
		_surf.queue_free()
		_surf = null
	if _natural_shore != null:
		remove_child(_natural_shore)
		_natural_shore.queue_free()
		_natural_shore = null
	if _basins != null:
		remove_child(_basins)
		_basins.queue_free()
		_basins = null
	_shore = null
	material = null
	var japan := str(data.scenario.get("id", "")) == "japan_1400"
	var coverage := COVERAGE if japan else str(ambient.get("coverage",""))
	if not coverage.is_empty():
		_shore = data.load_texture(coverage)
		var pattern: Texture2D = data.load_texture(NOISE)
		if _shore != null and pattern != null:
			_extent = Rect2(Vector2.ZERO, data.map_size)
			if japan: _add_lake_beds(data, pattern)
			var surface := ShaderMaterial.new()
			surface.shader = load(SURFACE)
			surface.set_shader_parameter("pattern", pattern)
			if "korea" in ambient.get("region_ids",[]):
				var raw := FileAccess.get_file_as_bytes("res://data/regions/korea/terrain_mask.bin")
				var coverage_bytes := raw.decompress(1792*7680,FileAccess.COMPRESSION_DEFLATE)
				if coverage_bytes.size() == 1792*7680:
					var mask := Image.create_from_data(1792,7680,false,Image.FORMAT_R8,coverage_bytes)
					surface.set_shader_parameter("peninsula",ImageTexture.create_from_image(mask))
					surface.set_shader_parameter("peninsula_enabled",true)
				else:
					push_error("Missing or damaged Korean coastline mask.")
			surface.set_shader_parameter("ambient_clouds",not japan)
			surface.set_shader_parameter("world_size", data.map_size)
			surface.set_shader_parameter("view_zoom", _zoom)
			material = surface
			_natural_shore = load("res://map/japan_shoreline.gd").new()
			add_child(_natural_shore)
			_natural_shore.configure(data)
			if _natural_shore.is_available():
				# Reuse the static signed-distance ribbon. Only the water side
				# receives a transparent surf pass, never the land or lake beds.
				_surf = MeshInstance2D.new()
				_surf.name = "ShoreBreak"
				_surf.mesh = _natural_shore.mesh
				var wave := ShaderMaterial.new()
				wave.shader = surface.shader
				wave.set_shader_parameter("pattern",pattern)
				wave.set_shader_parameter("surf_ribbon",true)
				_surf.material = wave
				add_child(_surf)
			set_zoom(_zoom)
			set_shoreline_enabled(_shoreline_enabled)
			set_wave_preview(_wave_fx,_wave_clock)
	set_map_mode(_mode)
	queue_redraw()

func _add_lake_beds(data, pattern: Texture2D) -> void:
	var vertices := PackedVector2Array()
	for p: Array in data._read_json("res://data/scenarios/japan_1400/lake_beds.json").get("triangles", []):
		vertices.append(Vector2(p[0],p[1]))
	if vertices.is_empty(): return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	var beds := ArrayMesh.new()
	beds.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	_basins = MeshInstance2D.new()
	_basins.mesh = beds
	_basins.show_behind_parent = true
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://map/japan_lake_bed.gdshader")
	paint.set_shader_parameter("land_coverage", _shore)
	paint.set_shader_parameter("grain", pattern)
	paint.set_shader_parameter("world_size", data.map_size)
	_basins.material = paint
	add_child(_basins)

func set_map_mode(value: String) -> void:
	_mode = value
	visible = material != null

func set_zoom(value: float) -> void:
	_zoom = value
	if material != null:
		material.set_shader_parameter("view_zoom",value)
		material.set_shader_parameter("detailed",preload("res://map/japan_closeup.gd").enabled)
	_sync_surf()
	if _natural_shore != null: _natural_shore.set_zoom(value)
	if _basins != null:
		const Detail = preload("res://map/japan_closeup.gd")
		_basins.material.set_shader_parameter("closeup", smoothstep(7.0,12.0,Detail.visual_zoom(value)) if Detail.enabled else 0.0)

func _draw() -> void:
	if _shore != null: draw_texture_rect(_shore, _extent, false)
