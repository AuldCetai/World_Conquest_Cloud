extends RefCounted
## Close-up Japanese army standard. All sizes are in overlay pixels and all
## intelligence (including the caption and ETA) comes from the marker record.
const EDGE := Color("#d3ae68")
const IVORY := Color("#fff3d4")
const INK := Color("#0c1516")
const COUNT_SIZE := 18
const DAYS_SIZE := 14
const HEIGHT := 34.0
const SIDE_SPACE := 69.0
var face := SystemFont.new()

func _init() -> void:
	face.font_names = PackedStringArray(["Segoe UI", "Arial"])
	face.font_weight = 700
	face.hinting = TextServer.HINTING_LIGHT

func dimensions(caption: String, eta: String) -> Vector2:
	var width := ceilf(face.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, COUNT_SIZE).x)
	var extra := 0.0 if eta.is_empty() else ceilf(face.get_string_size(eta, HORIZONTAL_ALIGNMENT_LEFT, -1, DAYS_SIZE).x) + 14.0
	return Vector2(clampf(width, 35, 88) + SIDE_SPACE, extra)

func _plate(canvas: Control, rect: Rect2, lacquer: Color, edge: Color, selected: bool) -> void:
	var a := rect.position
	var b := rect.end
	var corners := PackedVector2Array([a + Vector2(4, 0), Vector2(b.x - 4, a.y),
		Vector2(b.x, a.y + 4), b - Vector2(0, 4), b - Vector2(4, 0),
		Vector2(a.x + 4, b.y), Vector2(a.x, b.y - 4), a + Vector2(0, 4)])
	var light := lacquer.lightened(0.1)
	var shade := lacquer.darkened(0.35)
	canvas.draw_polygon(corners, PackedColorArray([light, light, lacquer, shade, shade, shade, shade, lacquer]))
	corners.append(corners[0])
	canvas.draw_polyline(corners, Color(0.02, 0.04, 0.03, 0.86), 5 if selected else 3.5, true)
	canvas.draw_polyline(corners, Color("#ffe592") if selected else edge, 2.5 if selected else 1.2, true)
	canvas.draw_line(a + Vector2(5, 1.5), Vector2(b.x - 5, a.y + 1.5), Color(1, 0.95, 0.72, 0.2))

func _standard(canvas: Control, owner: String, origin: Vector2) -> void:
	var flag: Texture2D = canvas.data.flag(owner)
	var cloth := Rect2(origin + Vector2(5, 4), Vector2(24, 24))
	canvas.draw_rect(cloth.grow(1), INK)
	if flag == null:
		canvas.draw_rect(cloth, canvas.data.country_color(owner))
	else:
		# Japanese flags are 240x160 with the mon centred above a small
		# identification tag. Display the crest at full height without the tag.
		var source := Rect2(Vector2(56, 6), Vector2(128, 128))
		if flag.get_size() != Vector2(240, 160):
			source = Rect2(Vector2.ZERO, flag.get_size())
		canvas.draw_texture_rect_region(flag, cloth, source)
	var cap := origin + Vector2(3, 3.5)
	canvas.draw_line(cap, cap + Vector2(28, 0), EDGE, 1.5)
	canvas.draw_rect(Rect2(origin + Vector2(5, 28), Vector2(24, 1)), EDGE)
	for x in [3, 31]:
		canvas.draw_circle(origin + Vector2(x, 3.5), 1.4, IVORY, true, -1, true)

func _kabuto(canvas: Control, at: Vector2) -> void:
	# Front silhouette with a crescent crest and flared neck guards.
	canvas.draw_circle(at, 6, EDGE, true, -1, true)
	canvas.draw_circle(at + Vector2(0, 1), 5, Color("#88572e"), true, -1, true)
	canvas.draw_line(at + Vector2(-7, 0), at + Vector2(7, 0), EDGE, 2)
	canvas.draw_rect(Rect2(at + Vector2(-4, 1), Vector2(8, 6)), INK)
	for side in [-1, 1]:
		canvas.draw_colored_polygon(PackedVector2Array([at + Vector2(4 * side, 1),
			at + Vector2(6 * side, 1), at + Vector2(10 * side, 7), at + Vector2(3 * side, 5)]), EDGE)
		canvas.draw_line(at + Vector2(1 * side, 2), at + Vector2(3 * side, 1.5), IVORY, 1, true)
		canvas.draw_colored_polygon(PackedVector2Array([at + Vector2(0, -1),
			at + Vector2(7 * side, -5), at + Vector2(10 * side, -11),
			at + Vector2(5 * side, -6), at + Vector2(0, -4)]), Color("#ffe6a1"))
	canvas.draw_circle(at + Vector2(0, -2), 1.6, IVORY, true, -1, true)

func _text(canvas: Control, text: String, rect: Rect2, pixels: int) -> void:
	var baseline := rect.position.y + (rect.size.y + face.get_ascent(pixels) - face.get_descent(pixels)) * 0.5
	canvas.draw_string(face, Vector2(rect.position.x, roundf(baseline)), text, HORIZONTAL_ALIGNMENT_CENTER, rect.size.x, pixels, IVORY)

func paint(canvas: Control, record: Dictionary, allegiance: Color) -> void:
	var rect: Rect2 = record.body_rect
	rect.position = rect.position.round()
	var lacquer := Color("#12352f") if record.friendly else Color("#5d2123") if record.hostile else Color("#27333e")
	var trim := Color("#ed8672") if record.hostile else EDGE
	_plate(canvas, rect, lacquer, trim, record.selected)
	_standard(canvas, record.owner, rect.position)
	_kabuto(canvas, rect.end - Vector2(16, 18))
	var count := Rect2(rect.position + Vector2(35, 1), Vector2(rect.size.x - SIDE_SPACE, 24 if record.detailed else 30))
	_text(canvas, record.caption, count, COUNT_SIZE)
	var bar := Rect2(rect.position + Vector2(34, 26), Vector2(rect.size.x - 41, 3))
	if record.detailed:
		canvas.draw_rect(bar.grow(1), INK)
		canvas.draw_rect(bar, Color("#59584d"))
		var morale := clampf(float(record.army.get("morale", 1.0)), 0.0, 1.0)
		bar.size.x = roundf(bar.size.x * morale)
		if bar.size.x > 0.0:
			canvas.draw_rect(bar, Color("#fa7156").lerp(Color("#91dc90"), morale))
	else:
		canvas.draw_rect(Rect2(rect.end - Vector2(25, 8), Vector2(18, 2)), allegiance)
	var eta: Rect2 = record.eta_rect
	if eta.has_area():
		eta.position = eta.position.round()
		_plate(canvas, eta, Color("#15252c"), allegiance, false)
		_text(canvas, record.eta_text, eta, DAYS_SIZE)
