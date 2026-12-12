extends Control
## Compact clock HUD. Main owns the timer, selected speed and Space shortcut.

signal speed_requested(level: int)
signal pause_requested

const MAX_LEVEL := 5
const BASE_SIZE := Vector2(217, 40)
const PAUSE_RECT := Rect2(176, 2, 39, 36)
const GOLD := Color("#d9b469")
const HIGHLIGHT := Color("#f8df9a")
static var _grain: Texture2D

var _level := 1
var _paused := true
var _speed_buttons: Array[Button] = []
var _pause_button: Button

func _init() -> void:
	custom_minimum_size = BASE_SIZE
	size_flags_vertical = Control.SIZE_SHRINK_CENTER
	mouse_filter = Control.MOUSE_FILTER_STOP

func _ready() -> void:
	if _grain == null:
		var image := Image.create(32, 32, false, Image.FORMAT_RGBA8)
		for y in range(32):
			for x in range(32):
				var value := 0.96 + float((x * 37 + y * 17 + x * y % 19) % 23) / 575.0
				image.set_pixel(x, y, Color(value, value, value))
		_grain = ImageTexture.create_from_image(image)
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	for index in range(MAX_LEVEL):
		var requested := index + 1
		var tooltip := "Speed %d" % requested
		if requested == MAX_LEVEL:
			tooltip += " · As fast as the simulation can run"
		var button := _hit_button(tooltip)
		button.name = "Speed%d" % requested
		button.pressed.connect(func(): speed_requested.emit(requested))
		_speed_buttons.append(button)
	_pause_button = _hit_button("")
	_pause_button.name = "PauseResume"
	_pause_button.pressed.connect(func(): pause_requested.emit())
	resized.connect(_layout_buttons)
	_layout_buttons()
	set_clock(_level, _paused)

func _get_minimum_size() -> Vector2:
	return BASE_SIZE

func set_clock(level: int, paused: bool, action: String = "") -> void:
	_level = clampi(level, 1, MAX_LEVEL)
	_paused = paused
	if is_instance_valid(_pause_button):
		var key := preload("res://ui/keybindings.gd").caption("pause")
		_pause_button.tooltip_text = action if not action.is_empty() else ("Resume" if paused else "Pause") + " (" + key + ")"
	queue_redraw()

func _hit_button(tooltip: String) -> Button:
	var button := Button.new()
	button.tooltip_text = tooltip
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	# Clicking a speed must leave the global Space shortcut and map keyboard
	# focus available; buttons only emit pointer requests, never handle keys.
	button.focus_mode = Control.FOCUS_NONE
	for state: String in ["normal", "hover", "pressed", "disabled", "focus"]:
		button.add_theme_stylebox_override(state, StyleBoxEmpty.new())
	button.mouse_entered.connect(queue_redraw)
	button.mouse_exited.connect(queue_redraw)
	button.button_down.connect(queue_redraw)
	button.button_up.connect(queue_redraw)
	add_child(button)
	return button

func _segment_rect(index: int) -> Rect2:
	return Rect2(8 + index * 33, 14, 28, 21)

func _layout_buttons() -> void:
	var factor := size / BASE_SIZE
	for index in range(_speed_buttons.size()):
		var rect := _segment_rect(index)
		_speed_buttons[index].position = rect.position * factor
		_speed_buttons[index].size = rect.size * factor
	if is_instance_valid(_pause_button):
		_pause_button.position = PAUSE_RECT.position * factor
		_pause_button.size = PAUSE_RECT.size * factor
	queue_redraw()

func _draw() -> void:
	if size.x <= 0.0 or size.y <= 0.0:
		return
	draw_set_transform(Vector2.ZERO, 0.0, size / BASE_SIZE)
	var bezel := PackedVector2Array([Vector2(2, 14), Vector2(7, 10), Vector2(179, 2),
		Vector2(212, 2), Vector2(215, 5), Vector2(215, 35), Vector2(212, 38), Vector2(6, 38), Vector2(2, 34)])
	_fill(bezel, Color("#1b2b35"), Color("#070e14"))
	_outline(bezel, Color("#775426"), 2.5)
	_outline(bezel, GOLD, 1.0)
	draw_line(Vector2(7, 11), Vector2(177, 3), HIGHLIGHT, 0.8, true)
	draw_line(Vector2(6, 36.5), Vector2(179, 36.5), Color("#f4cd7d"), 0.75, true)
	for index in range(MAX_LEVEL):
		var active := index < _level
		var hot := index < _speed_buttons.size() and _speed_buttons[index].is_hovered()
		var down := index < _speed_buttons.size() and _speed_buttons[index].is_pressed()
		_plate(_segment_rect(index), active, hot, down)
	var hot := is_instance_valid(_pause_button) and _pause_button.is_hovered()
	var down := is_instance_valid(_pause_button) and _pause_button.is_pressed()
	_plate(PAUSE_RECT, true, hot, down)
	var center := PAUSE_RECT.get_center() + (Vector2(0, 0.8) if down else Vector2.ZERO)
	if _paused:
		var triangle := PackedVector2Array([center + Vector2(-4.5, -8), center + Vector2(-4.5, 8), center + Vector2(8.5, 0)])
		draw_colored_polygon(triangle, Color("#f9e9b5"))
		_outline(triangle, Color("#8b642a"), 0.8)
		draw_line(triangle[0], triangle[1], HIGHLIGHT, 0.8, true)
	else:
		for x in [-7.0, 2.5]:
			var bar := Rect2(center + Vector2(x, -8), Vector2(5, 16))
			draw_rect(bar.grow(0.7), Color("#86612d"))
			draw_rect(bar, Color("#f9e9b5"))
			draw_line(bar.position, bar.position + Vector2(0, bar.size.y), Color("#fff4ce"), 0.8, true)

func _plate(rect: Rect2, active: bool, hot: bool, pressed: bool) -> void:
	var top := Color("#d8ae59") if active else Color("#15232b")
	var bottom := Color("#a37a31") if active else Color("#071117")
	if hot:
		top = top.lightened(0.13)
		bottom = bottom.lightened(0.10)
	if pressed:
		top = top.darkened(0.22)
		bottom = bottom.darkened(0.12)
	var points := _chamfer(rect, 2.5)
	_fill(points, top, bottom)
	_outline(points, Color("#070d10"), 3.0)
	_outline(points, HIGHLIGHT if active or hot else GOLD, 1.2)
	var inset := _chamfer(rect.grow(-1.6), 1.8)
	_outline(inset, Color("#f3d48b") if active else Color("#6f582f"), 0.65)
	draw_line(rect.position + Vector2(3.0, 1.1), Vector2(rect.end.x - 3.0, rect.position.y + 1.1), HIGHLIGHT, 0.7, true)

func _chamfer(rect: Rect2, cut: float) -> PackedVector2Array:
	var a := rect.position
	var b := rect.end
	return PackedVector2Array([Vector2(a.x + cut, a.y), Vector2(b.x - cut, a.y),
		Vector2(b.x, a.y + cut), Vector2(b.x, b.y - cut), Vector2(b.x - cut, b.y),
		Vector2(a.x + cut, b.y), Vector2(a.x, b.y - cut), Vector2(a.x, a.y + cut)])

func _fill(points: PackedVector2Array, top: Color, bottom: Color) -> void:
	var colors := PackedColorArray()
	var uvs := PackedVector2Array()
	var min_y := points[0].y
	var max_y := points[0].y
	for point: Vector2 in points:
		min_y = minf(min_y, point.y)
		max_y = maxf(max_y, point.y)
	for point: Vector2 in points:
		colors.append(top.lerp(bottom, (point.y - min_y) / maxf(1.0, max_y - min_y)))
		uvs.append(point / 32.0)
	draw_polygon(points, colors, uvs, _grain)

func _outline(points: PackedVector2Array, color: Color, width: float) -> void:
	var closed := points.duplicate()
	closed.append(points[0])
	draw_polyline(closed, color, width, true)
