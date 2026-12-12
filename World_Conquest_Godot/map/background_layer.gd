extends Node2D
const MapData = preload("res://map/map_data.gd")
## Original terrain illustration, with the original scenario dimensions.
var data: MapData
var landscape: Texture2D

func configure(value: MapData, landscape_texture: Texture2D = null) -> void:
	data = value
	landscape = landscape_texture
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS if landscape != null else CanvasItem.TEXTURE_FILTER_LINEAR
	queue_redraw()

func _draw() -> void:
	if data == null:
		return
	if landscape != null:
		draw_texture_rect(landscape, Rect2(Vector2.ZERO, data.map_size), false)
	elif data.background != null:
		draw_texture_rect(data.background, Rect2(Vector2.ZERO, data.map_size), false)
	else:
		draw_rect(Rect2(Vector2.ZERO, data.map_size), Color("#283c46"))
