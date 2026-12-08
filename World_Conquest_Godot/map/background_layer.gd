extends Node2D
const MapData = preload("res://map/map_data.gd")
## Original terrain illustration, with the original scenario dimensions.
var data: MapData

func configure(value: MapData) -> void:
	data = value
	queue_redraw()

func _draw() -> void:
	if data == null:
		return
	if data.background != null:
		draw_texture_rect(data.background, Rect2(Vector2.ZERO, data.map_size), false)
	else:
		draw_rect(Rect2(Vector2.ZERO, data.map_size), Color("#283c46"))
