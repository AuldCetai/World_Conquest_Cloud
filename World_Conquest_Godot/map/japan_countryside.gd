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
var _active: Dictionary = {}
var _region := Rect2i()
var _path: FileAccess

const Clearance = preload("res://map/japan_terrain_clearance.gd")
var _clearance: Clearance
const Forest = preload("res://map/japan_tree_layer.gd")
var new_canopy := true

func set_canopy(enabled: bool) -> void:
	if new_canopy == enabled: return
	new_canopy = enabled
	if not _ready_data or _trees==null: return
	_set_tree_art()
	for rows: Array in _batches.values():
		for entry: Dictionary in rows:
			if entry.kind==1 and entry.node!=null: entry.node.texture = _atlas

func _set_tree_art() -> void:
	_trees.shader = Forest.SHADER if new_canopy else Forest.CLASSIC
	if new_canopy: preload("res://map/sakura.gd").bind_groves(_trees)
	if new_canopy and _plots != null:
		_trees.set_shader_parameter("camera_view",_plots.get_shader_parameter("camera_view"))
	_atlas = load(Forest.PROFILE if new_canopy else Forest.ORIGINAL)

func configure(data, clearance: Clearance = null) -> void:
	_clearance = clearance
	_japan = data != null and data.scenario.get("id","") == "japan_1400"
	visible = false
	for child in get_children():
		child.hide()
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
		_batches[tile].append({"kind":kind,"node":null,"offset":file.get_position(),"amount":amount,
			"key":"%d:%d:%d" % [kind,tile.x,tile.y]})
		file.seek(file.get_position() + amount * 64)
	_quad = QuadMesh.new()
	_rural = ShaderMaterial.new()
	_rural.shader = load("res://map/rural_objects.gdshader")
	_rural_atlas = load("res://assets/terrain/japan_rural.svg")
	_plots = ShaderMaterial.new()
	_plots.shader = load("res://map/rice_plot.gdshader")
	_plots.set_shader_parameter("pattern", load("res://assets/terrain/sea_sky_noise.png"))
	_trees = ShaderMaterial.new()
	_set_tree_art()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func _instantiate(entry: Dictionary) -> MultiMeshInstance2D:
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.mesh = _quad
	batch.use_colors = true
	batch.use_custom_data = true
	batch.instance_count = entry.amount
	_path.seek(entry.offset)
	var buffer := _path.get_buffer(entry.amount * 64).to_float32_array()
	batch.buffer = buffer
	if _clearance!=null: _clearance.bind_batch(entry.key,0,batch,buffer)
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
	var detail_zoom := Closeup.visual_zoom(zoom)
	visible = _japan and Closeup.enabled and mode in NATURAL and detail_zoom > 7.0
	if not visible: return
	if not _ready_data: _read_batches()
	if _plots == null: return
	var camera_view := Vector4(offset.x,offset.y,zoom,detail_zoom)
	_plots.set_shader_parameter("camera_view",camera_view)
	if new_canopy: _trees.set_shader_parameter("camera_view",camera_view)
	modulate.a = smoothstep(7.0, 12.5, detail_zoom)
	# Revisit the index only when crossing a tile edge. A tiny camera
	# movement within the same tiles requires no batch scans or uploads.
	var bounds := Rect2(-offset / zoom, viewport / zoom).grow(4.)
	var top := Vector2i((bounds.position / 100.).floor())
	var last := Vector2i((bounds.end / 100.).floor())
	var tiles := Rect2i(top,last-top+Vector2i.ONE)
	if tiles == _region: return
	# Keep the overlapping part of the window visible. A one-column pan
	# should only notify batches in the entering and leaving columns.
	for tile: Vector2i in _active.keys():
		if tiles.has_point(tile): continue
		for entry: Dictionary in _active[tile]: entry.node.hide()
		_active.erase(tile)
	var previous := _region
	_region = tiles
	for y in range(top.y,last.y+1):
		for x in range(top.x,last.x+1):
			var tile := Vector2i(x,y)
			if previous.has_point(tile) or not _batches.has(tile): continue
			_active[tile] = _batches[tile]
			for entry: Dictionary in _active[tile]:
				if entry.node == null: entry.node = _instantiate(entry)
				else: entry.node.show()
