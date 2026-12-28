extends Control
## Population shares: each slice has its own filled polygon. Avoid
## outline-arc/fill confusion and the zero-span 100% circle case.
var slices: Array = []
const BORDER := Color("#353b40")
var _shares: Dictionary = {}
var redraws := 0
var _population := -1
const PALETTE := ["#56b4a1","#d59b57","#769bd3","#c97768","#ac90cc","#a2b868","#cb959e","#6caabf"]

static func count_text(value: int) -> String:
	var digits := str(value)
	for i in range(digits.length() - 3, 0, -3):
		digits = digits.insert(i, ",")
	return digits

# The province inspector keeps its compact filled pies and name-based colors.
func configure_national(shares: Dictionary, population: int) -> void:
	_population = population
	configure(shares)
	custom_minimum_size = Vector2(180, 214)
	for i in slices.size():
		if i < PALETTE.size(): slices[i].color = Color(PALETTE[i])
	accessibility_name = "Population  " + count_text(population)
	queue_redraw()

func _get_tooltip(at_position: Vector2) -> String:
	if _population < 0: return tooltip_text
	var delta := at_position - size * 0.5
	var radius := minf(size.x, size.y) * 0.44
	if delta.length() > radius: return ""
	if delta.length() <= radius * 0.73: return accessibility_name
	var phase := fposmod(delta.angle() + PI * 0.5, TAU) / TAU
	for slice: Dictionary in slices:
		phase -= float(slice.share)
		if phase <= 0.0: return "%s   %.2f%%" % [slice.name, 100.0 * float(slice.share)]
	return ""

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
	if _population >= 0:
		_draw_national(center)
		return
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

func _draw_national(center: Vector2) -> void:
	var radius := minf(size.x, size.y) * 0.44
	var inner := radius * 0.73
	var gold := Color("#ebc275")
	var ink := Color("#0c191f")
	draw_circle(center + Vector2(0, 3), radius + 6, Color("#00000060"), true, -1, true)
	draw_circle(center, radius + 4, ink, true, -1, true)
	draw_arc(center, radius + 4, 0, TAU, 160, gold, 1.5, true)
	var start := -PI * 0.5
	for slice: Dictionary in slices:
		var span := float(slice.share) * TAU
		var middle := (radius + inner) * 0.5
		var gap := minf(0.012, span * 0.15) if slices.size() > 1 else 0.0
		draw_arc(center, middle, start + gap, start + span - gap, maxi(3, ceili(span * 28)), slice.color, radius - inner, true)
		start += span
	draw_circle(center, inner, ink, true, -1, true)
	draw_arc(center, inner - 3, 0, TAU, 128, gold, 1.2, true)
	for angle in [0.0, PI * 0.5, PI, PI * 1.5]:
		var point := center + Vector2.from_angle(angle) * (radius + 4)
		draw_colored_polygon(PackedVector2Array([point + Vector2.UP * 4, point + Vector2.RIGHT * 4, point + Vector2.DOWN * 4, point + Vector2.LEFT * 4]), gold)
	var font := get_theme_default_font()
	var count := count_text(_population)
	var px := 23
	while px > 13 and font.get_string_size(count,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x > 1.7 * inner:
		px -= 1
	draw_string(font, Vector2(0,center.y - 8), "Population", HORIZONTAL_ALIGNMENT_CENTER, size.x, 15, gold)
	draw_string(font, Vector2(0,center.y + 19), count, HORIZONTAL_ALIGNMENT_CENTER, size.x, px, Color("#fff1d2"))
