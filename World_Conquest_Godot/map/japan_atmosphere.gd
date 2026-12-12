extends Node2D
## The water and distant cloud fields share one world-space draw call.
const COVERAGE := "res://assets/terrain/japan_1400_land_coverage.png"
const NOISE := "res://assets/terrain/sea_sky_noise.png"
const SURFACE := "res://map/sea_sky.gdshader"
var _shore: Texture2D
var _extent := Rect2()
var _zoom := 1.0
var _mode := "Political"
var _basins: MeshInstance2D
var _natural_shore: MeshInstance2D
var _shoreline_enabled := true

func has_natural_shoreline() -> bool:
	return _shoreline_enabled and _natural_shore != null and _natural_shore.is_available()

func set_shoreline_enabled(value: bool) -> void:
	_shoreline_enabled = value
	if _natural_shore != null: _natural_shore.visible = value
	if material != null: material.set_shader_parameter("natural_shoreline",has_natural_shoreline())

func configure(data) -> void:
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
	if str(data.scenario.get("id", "")) == "japan_1400":
		_shore = data.load_texture(COVERAGE)
		var pattern: Texture2D = data.load_texture(NOISE)
		if _shore != null and pattern != null:
			_extent = Rect2(Vector2.ZERO, data.map_size)
			_add_lake_beds(data, pattern)
			var surface := ShaderMaterial.new()
			surface.shader = load(SURFACE)
			surface.set_shader_parameter("pattern", pattern)
			surface.set_shader_parameter("world_size", data.map_size)
			surface.set_shader_parameter("view_zoom", _zoom)
			material = surface
			_natural_shore = load("res://map/japan_shoreline.gd").new()
			add_child(_natural_shore)
			_natural_shore.configure(data)
			set_zoom(_zoom)
			set_shoreline_enabled(_shoreline_enabled)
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
	visible = material != null and _mode in ["Political", "Provinces", "Terrain"]

func set_zoom(value: float) -> void:
	_zoom = value
	if material != null: material.set_shader_parameter("view_zoom", value)
	if _natural_shore != null: _natural_shore.set_zoom(value)
	if _basins != null:
		_basins.material.set_shader_parameter("closeup", smoothstep(7.0,12.0,value) if preload("res://map/japan_closeup.gd").enabled else 0.0)

func _draw() -> void:
	if _shore != null: draw_texture_rect(_shore, _extent, false)
