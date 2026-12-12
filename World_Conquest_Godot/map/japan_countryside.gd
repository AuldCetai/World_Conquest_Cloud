extends Node2D
## Lazy, spatially batched decoration. A campaign that stays at the strategic
## zoom never reads the instance data. Roads, rivers and farms are independent.
const Closeup = preload("res://map/japan_closeup.gd")
const PATH := "res://data/scenarios/japan_1400/countryside.bin"
const NATURAL := ["Political", "Provinces", "Terrain"]
var _japan := false
var _ready_data := false
var _plots: ShaderMaterial
var _trees: ShaderMaterial
var _atlas: Texture2D
var _quad: QuadMesh
var _batches: Array[Dictionary] = []

func configure(data) -> void:
	_japan = data != null and data.scenario.get("id","") == "japan_1400"
	visible = false
	if _japan: return
	for child in get_children():
		child.queue_free()
	_batches.clear()
	_ready_data = false
	_plots = null
	_trees = null
	_atlas = null
	_quad = null

func _read_batches() -> void:
	_ready_data = true
	var file := FileAccess.open(PATH, FileAccess.READ)
	if file == null or file.get_32() != 1: return
	var count := file.get_32()
	if count > 1440: return
	for i in count:
		var kind := file.get_32()
		var origin := Vector2(file.get_32(), file.get_32()) * 100.0
		var amount := file.get_32()
		if kind > 1 or amount * 64 > file.get_length() - file.get_position(): return
		_batches.append({"area":Rect2(origin, Vector2(100, 100)).grow(4.0),
			"kind":kind, "node":null, "data":file.get_buffer(amount * 64)})
	_quad = QuadMesh.new()
	_plots = ShaderMaterial.new()
	_plots.shader = load("res://map/rice_plot.gdshader")
	_plots.set_shader_parameter("pattern", load("res://assets/terrain/sea_sky_noise.png"))
	_trees = ShaderMaterial.new()
	_trees.shader = load("res://map/tree_crown.gdshader")
	_atlas = load("res://assets/terrain/japan_tree_crowns.png")
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func _instantiate(entry: Dictionary) -> MultiMeshInstance2D:
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.mesh = _quad
	batch.use_colors = true
	batch.use_custom_data = true
	batch.instance_count = entry.data.size() >> 6
	batch.buffer = entry.data.to_float32_array()
	entry.erase("data")
	var layer := MultiMeshInstance2D.new()
	layer.multimesh = batch
	layer.material = _plots if entry.kind == 0 else _trees
	if entry.kind == 1: layer.texture = _atlas
	add_child(layer)
	return layer

func set_camera(zoom: float, offset: Vector2, viewport: Vector2, mode: String) -> void:
	visible = _japan and Closeup.enabled and mode in NATURAL and zoom > 7.0
	if not visible: return
	if not _ready_data: _read_batches()
	modulate.a = smoothstep(7.0, 12.5, zoom)
	var region := Rect2(-offset / zoom, viewport / zoom)
	for entry in _batches:
		var seen := region.intersects(entry.area)
		if seen and entry.node == null: entry.node = _instantiate(entry)
		if entry.node != null: entry.node.visible = seen
