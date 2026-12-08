extends Node2D
const MapData = preload("res://map/map_data.gd")
## Source renderer's unexplored/explored colours. Visibility is explicitly
## supplied by simulation; this layer never calculates or reveals information.
var data: MapData

func configure(value: MapData) -> void:
	data = value
	queue_redraw()

func _draw() -> void:
	if data == null or data.visibility.is_empty():
		return
	for id: String in data.province_ids:
		var state := int(data.visibility.get(id, 2))
		if state >= 2:
			continue
		var color := Color(0.0314, 0.0588, 0.0941, 1.0) if state == 0 else Color(0.2235, 0.2627, 0.2902, 0.5)
		if data.meshes.has(id):
			draw_mesh(data.meshes[id], null, Transform2D.IDENTITY, color)
