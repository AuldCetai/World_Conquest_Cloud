extends Node2D
const MapData = preload("res://map/map_data.gd")
## Only the inspected/hovered province redraws. Shared source edges prevent
## internal filled-part cuts from appearing as selection outlines.
var data: MapData
var border_layer: Node2D
var selected_id := ""
var hovered_id := ""
var view_zoom := 1.0

func configure(value: MapData, borders: Node2D) -> void:
	data = value
	border_layer = borders
	queue_redraw()

func _draw() -> void:
	if data == null:
		return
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
		var lines: PackedVector2Array = border_layer.province_outline(id)
		color.a = 1.0
		if not lines.is_empty():
			draw_multiline(lines, color, 2.0 / maxf(view_zoom, 0.01), true)
