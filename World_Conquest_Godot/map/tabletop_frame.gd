extends Node2D
## A non-interactive rim in map coordinates. Use the complete campaign extent
## (including any negative origin), never the size of the original Japan image.
const RAIL := 124.0
const LIP := 0.38 * RAIL
var inner_rect := Rect2()
var outer_rect := Rect2()
var _reach := 0.0


func configure(chart: Rect2) -> void:
	name = "TabletopFrame"
	inner_rect = chart
	outer_rect = chart.grow(RAIL)
	var varnish := ShaderMaterial.new()
	varnish.shader = preload("res://map/tabletop_frame.gdshader")
	varnish.set_shader_parameter("corner", load("res://Assets/terrain/tabletop_corner.png"))
	varnish.set_shader_parameter("silk", load("res://Assets/terrain/tabletop_silk.png"))
	varnish.set_shader_parameter("center", chart.get_center())
	varnish.set_shader_parameter("half_size", outer_rect.size * 0.5)
	varnish.set_shader_parameter("rail", RAIL)
	material = varnish
	queue_redraw()


func set_camera(camera: Transform2D, viewport_size: Vector2) -> void:
	transform = camera
	var view := camera.affine_inverse() * Rect2(Vector2.ZERO, viewport_size)
	visible = not inner_rect.grow(-LIP).encloses(view)
	if not visible: return
	# Keep the same four quads when panning. A larger window or smaller
	# zoom can extend their reach without allocating a map-sized texture.
	var reach := maxf(view.size.x, view.size.y)
	if reach > _reach:
		_reach = reach * 1.15
		queue_redraw()


func _draw() -> void:
	# Leave the entire playing surface out of the shader except the lip shadow.
	var opening := inner_rect.grow(-LIP)
	var cover := outer_rect.grow(_reach)
	var pad := opening.position - cover.position
	draw_rect(Rect2(cover.position, Vector2(cover.size.x, pad.y)), Color.WHITE)
	draw_rect(Rect2(cover.position.x, opening.end.y, cover.size.x, pad.y), Color.WHITE)
	draw_rect(Rect2(cover.position.x, opening.position.y, pad.x, opening.size.y), Color.WHITE)
	draw_rect(Rect2(opening.end.x, opening.position.y, pad.x, opening.size.y), Color.WHITE)
