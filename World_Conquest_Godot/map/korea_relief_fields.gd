extends Node2D
## Read rice terraces only when a Korean valley is first visited in close-up.
## The terrain generator leaves roads, mines and irrigation sites clear.
const Detail = preload("res://map/japan_closeup.gd")
const CELL := 64
const STRIDE := 16 * 4
var _source: FileAccess
var _batches: Dictionary = {}
var _view := Rect2i()
var _plots: ShaderMaterial
var _quad: QuadMesh

func configure(data) -> void:
	hide()
	_source = null
	_batches.clear()
	_view = Rect2i()
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	if data == null: return
	for region: Dictionary in data.modules:
		var plan: Dictionary = region.get("relief_fields", {})
		if region.id != "korea" or plan.is_empty(): continue
		_source = FileAccess.open(str(plan.path), FileAccess.READ)
		if _source == null or _source.get_length() != int(plan.count) * STRIDE:
			_source = null
			push_error("Missing or incomplete Korean rice terraces")
			return
		for row: Array in plan.batches:
			_batches[Vector2i(row[0], row[1]) / CELL] = row
		_plots = ShaderMaterial.new()
		_plots.shader = preload("res://map/rice_plot.gdshader")
		_plots.set_shader_parameter("pattern",preload("res://assets/terrain/sea_sky_noise.png"))
		_quad = QuadMesh.new()
		_quad.size = Vector2.ONE
		break

func set_camera(zoom: float, offset: Vector2, viewport: Vector2, mode: String) -> void:
	var detail_zoom := Detail.visual_zoom(zoom)
	visible = _source != null and Detail.enabled and detail_zoom > 7.0 and mode in ["Political","Terrain","Provinces","Ownership (polygons)"]
	if not visible: return
	_plots.set_shader_parameter("camera_view", Vector4(offset.x,offset.y,zoom,detail_zoom))
	modulate.a = smoothstep(7.0,12.5,detail_zoom)
	if _batches.is_empty(): return
	var bounds := Rect2(-offset / zoom, viewport / zoom).grow(6.)
	var start := Vector2i((bounds.position / CELL).floor())
	var end := Vector2i((bounds.end / CELL).ceil())
	var area := Rect2i(start,end-start)
	if area == _view: return
	_view = area
	for y in range(start.y,end.y):
		for x in range(start.x,end.x):
			var cell := Vector2i(x,y)
			if not _batches.has(cell): continue
			var row: Array = _batches[cell]
			_batches.erase(cell)
			_source.seek(int(row[2]))
			var mesh := MultiMesh.new()
			mesh.transform_format = MultiMesh.TRANSFORM_2D
			mesh.use_colors = true
			mesh.use_custom_data = true
			mesh.mesh = _quad
			mesh.instance_count = int(row[3])
			mesh.buffer = _source.get_buffer(mesh.instance_count * STRIDE).to_float32_array()
			var terrace := MultiMeshInstance2D.new()
			terrace.multimesh = mesh
			terrace.material = _plots
			add_child(terrace)
