extends Control
## Development-weighted shares: each slice has its own filled polygon. Avoid
## outline-arc/fill confusion and the zero-span 100% circle case.
var slices: Array = []
const BORDER := Color("#353b40")
var _shares: Dictionary = {}
var redraws := 0

func configure(shares: Dictionary) -> void:
	if shares == _shares and not slices.is_empty(): return
	_shares = shares.duplicate(true)
	redraws += 1
	slices.clear()
	var total := 0.0
	for value: Variant in shares.values(): total += maxf(0, float(value))
	for name: String in shares:
		var value := maxf(0, float(shares[name]))
		if value > 0 and total > 0: slices.append({"name": name, "share": value / total, "color": color_for(name)})
	if custom_minimum_size == Vector2.ZERO: custom_minimum_size = Vector2(180, 180)
	queue_redraw()

static func color_for(value: String) -> Color:
	return Color.from_hsv(float(value.sha256_text().left(8).hex_to_int()) / 4294967295.0, 0.58, 0.77)

func _draw() -> void:
	var center := size / 2.0
	var radius := minf(size.x, size.y) * 0.46
	var start := -PI / 2.0
	if slices.size() == 1:
		draw_circle(center, radius, slices[0].color)
		draw_arc(center, radius, 0, TAU, 128, BORDER, 1.5, true)
		return
	for slice: Dictionary in slices:
		var span: float = slice.share * TAU
		var polygon := PackedVector2Array([center])
		var steps := maxi(2, ceili(span * 30.0))
		for i in range(steps + 1): polygon.append(center + Vector2.from_angle(start + span * float(i) / steps) * radius)
		draw_colored_polygon(polygon, slice.color)
		start += span
	# Borders are separate strokes, never full-circle fills. No text is drawn.
	start = -PI / 2.0
	for slice: Dictionary in slices:
		draw_line(center, center + Vector2.from_angle(start) * radius, BORDER, 1.2, true)
		start += float(slice.share) * TAU
	if slices.is_empty(): draw_circle(center, radius, Color("#b6b3a9"))
	draw_arc(center, radius, 0, TAU, 128, BORDER, 1.5, true)
