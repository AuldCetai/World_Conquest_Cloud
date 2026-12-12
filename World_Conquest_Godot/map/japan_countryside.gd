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
var _rural: ShaderMaterial
var _rural_atlas: Texture2D
var _atlas: Texture2D
var _quad: QuadMesh
var _batches: Dictionary = {}
var _active: Array[MultiMeshInstance2D] = []
var _region := Rect2i()
var _path: FileAccess

func configure(data) -> void:
	_japan = data != null and data.scenario.get("id","") == "japan_1400"
	visible = false
	if _japan: return
	for child in get_children():
		child.queue_free()
	_batches.clear()
	_active.clear()
	_path = null
	_region = Rect2i()
	_ready_data = false
	_plots = null
	_trees = null
	_rural = null
	_rural_atlas = null
	_atlas = null
	_quad = null

func _read_batches() -> void:
	_ready_data = true
	_path = FileAccess.open(PATH, FileAccess.READ)
	var file := _path
	if file == null or file.get_32() != 2: return
	var count := file.get_32()
	if count > 2160: return
	for i in count:
		var kind := file.get_32()
		var tile := Vector2i(file.get_32(), file.get_32())
		var amount := file.get_32()
		if kind > 2 or amount * 64 > file.get_length() - file.get_position(): return
		if not _batches.has(tile): _batches[tile] = []
		_batches[tile].append({"kind":kind,"node":null,"offset":file.get_position(),"amount":amount})
		file.seek(file.get_position() + amount * 64)
	_quad = QuadMesh.new()
	_rural = ShaderMaterial.new()
	_rural.shader = load("res://map/rural_objects.gdshader")
	_rural_atlas = load("res://assets/terrain/japan_rural.svg")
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
	batch.instance_count = entry.amount
	_path.seek(entry.offset)
	batch.buffer = _path.get_buffer(entry.amount * 64).to_float32_array()
	var layer := MultiMeshInstance2D.new()
	layer.multimesh = batch
	match entry.kind:
		0: layer.material = _plots
		1:
			layer.material = _trees
			layer.texture = _atlas
		2:
			layer.material = _rural
			layer.texture = _rural_atlas
	add_child(layer)
	return layer

func set_camera(zoom: float, offset: Vector2, viewport: Vector2, mode: String) -> void:
	visible = _japan and Closeup.enabled and mode in NATURAL and zoom > 7.0
	if not visible: return
	if not _ready_data: _read_batches()
	modulate.a = smoothstep(7.0, 12.5, zoom)
	# Revisit the index only when crossing a tile edge. A tiny camera
	# movement within the same tiles requires no batch scans or uploads.
	var bounds := Rect2(-offset / zoom, viewport / zoom).grow(4.)
	var top := Vector2i((bounds.position / 100.).floor())
	var last := Vector2i((bounds.end / 100.).floor())
	var tiles := Rect2i(top,last-top+Vector2i.ONE)
	if tiles == _region: return
	_region = tiles
	for node in _active: node.hide()
	_active.clear()
	for y in range(top.y,last.y+1):
		for x in range(top.x,last.x+1):
			for entry in _batches.get(Vector2i(x,y),[]):
				if entry.node == null: entry.node = _instantiate(entry)
				entry.node.show()
				_active.append(entry.node)
