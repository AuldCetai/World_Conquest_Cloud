extends Node2D
const MapData = preload("res://map/map_data.gd")
const BorderLayer = preload("res://map/border_layer.gd")
## Only the inspected/hovered province redraws. Shared source edges prevent
## internal filled-part cuts from appearing as selection outlines.
var data: MapData
var border_layer: Node2D
var restoration_ids: Array[String] = []
var selected_id := ""
var hovered_id := ""
var _outlines: Array[MeshInstance2D] = []
var _mesh_cache: Dictionary = {}
var view_zoom := 1.0:
	set(value):
		if is_equal_approx(view_zoom, value):
			return
		view_zoom = value
		for outline in _outlines:
			(outline.material as ShaderMaterial).set_shader_parameter("view_zoom", value)

func configure(value: MapData, borders: Node2D) -> void:
	data = value
	border_layer = borders
	_mesh_cache.clear()
	restoration_ids.clear()
	for outline in _outlines:
		remove_child(outline)
		outline.queue_free()
	_outlines.clear()
	if data.scenario.get("id") == "japan_1400":
		selected_id = ""
		hovered_id = ""
		# Keep selection above the pointer when adjacent outlines coincide.
		_add_outline("Hover", Color("#c7f6ff"), 1.5, 0.9)
		_add_outline("Selection", Color("#ffcf46"), 2.45, 1.15)
	queue_redraw()

func _add_outline(label: String, ink: Color, width: float, rim: float) -> void:
	var outline := MeshInstance2D.new()
	outline.name = label
	var mat := ShaderMaterial.new()
	mat.shader = BorderLayer.JAPAN_STROKE
	mat.set_shader_parameter("view_zoom", view_zoom)
	mat.set_shader_parameter("stroke_width", width)
	mat.set_shader_parameter("stroke_color", ink)
	mat.set_shader_parameter("rim_width", rim)
	mat.set_shader_parameter("rim_color", Color("#172125c0"))
	outline.material = mat
	add_child(outline)
	_outlines.append(outline)

func _display_outline(outline: MeshInstance2D, id: String) -> void:
	if id.is_empty() or not data.meshes.has(id):
		outline.mesh = null
		return
	# Pointer and selection share geometry. Camera motion changes uniforms,
	# never the cached edge arrays or their tessellation.
	if not _mesh_cache.has(id):
		if _mesh_cache.size() >= 16:
			_mesh_cache.erase(_mesh_cache.keys()[0])
		_mesh_cache[id] = border_layer.make_stroke_mesh(border_layer.province_outline(id))
	if outline.mesh != _mesh_cache[id]:
		outline.mesh = _mesh_cache[id]

func _draw() -> void:
	if data == null:
		return
	if not _outlines.is_empty():
		_display_outline(_outlines[0], hovered_id if hovered_id != selected_id else "")
		_display_outline(_outlines[1], selected_id)
	for id: String in restoration_ids:
		if data.meshes.has(id):draw_mesh(data.meshes[id],null,Transform2D.IDENTITY,Color(0.35,0.9,0.7,0.45))
	var ids: Array[String] = []
	if hovered_id != selected_id:
		ids.append(hovered_id)
	ids.append(selected_id)
	for id: String in ids:
		if id.is_empty() or not data.meshes.has(id):
			continue
		var selected := id == selected_id
		var color := Color(1.0, 0.78, 0.22, 0.17) if selected else Color(0.65, 0.94, 1.0, 0.09)
		draw_mesh(data.meshes[id], null, Transform2D.IDENTITY, color)
		if not _outlines.is_empty():
			continue
		var lines: PackedVector2Array = border_layer.province_outline(id)
		color.a = 1.0
		if not lines.is_empty():
			draw_multiline(lines, color, 2.0 / maxf(view_zoom, 0.01), true)
