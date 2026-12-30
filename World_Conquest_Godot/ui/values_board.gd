extends Control
## Static artwork; redraw only when values or layout change.
const ART := "res://Assets/backgrounds/values_renaissance_v273.png"
var values: Dictionary
var axes: Array
var labels: Array[String] = []
var buttons: Array[Button] = []
var ornaments: Array[TextureRect] = []
var painting: Texture2D
var _center := Vector2.ZERO
var _radius := 0.

func configure(data: Dictionary, definitions: Array) -> void:
	values = data; axes = definitions
	name = "ValuesBoard"
	labels.clear()
	for axis: Dictionary in axes: labels.append(str(axis.positive))
	for axis: Dictionary in axes: labels.append(str(axis.negative))
	custom_minimum_size = Vector2(640, 420)
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	painting = load(ART) as Texture2D
	tooltip_text = "Five tiers in each direction. Opposing values share an axis; laws and reforms shift the active position. Neutral is the centre."
	for i in labels.size():
		var button := Button.new()
		button.name = "Value_" + str(axes[i % 4].id) + ("_positive" if i < 4 else "_negative")
		button.text = labels[i]
		button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		button.focus_mode = Control.FOCUS_NONE
		button.mouse_default_cursor_shape = Control.CURSOR_ARROW
		button.add_theme_color_override("font_color", Color.WHITE)
		button.add_theme_font_size_override("font_size", 14)
		for state: String in ["normal", "hover", "pressed", "focus"]:
			var style := StyleBoxFlat.new()
			style.bg_color = Color("#443c32eb") if state == "normal" else Color("#685b48f5")
			style.border_color = Color("#c9b993")
			style.set_border_width_all(2)
			style.shadow_color=Color("#21170bba");style.shadow_size=3
			style.set_corner_radius_all(6)
			style.content_margin_left = 5; style.content_margin_right = 5
			button.add_theme_stylebox_override(state, style)
		button.tooltip_text = _effect_tooltip(i)
		add_child(button); buttons.append(button)
		var decoration:=TextureRect.new();decoration.name="ValueOrnament";decoration.texture=load("res://Assets/ui/laws/"+["administration","subjects","commerce","conscription","faith","subjects","commerce","administration"][i]+".png") as Texture2D
		decoration.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;decoration.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED;decoration.mouse_filter=Control.MOUSE_FILTER_IGNORE
		button.add_child(decoration);ornaments.append(decoration)
	resized.connect(_layout)
	_layout()

func _effect_tooltip(index: int) -> String:
	var direction := 1. if index < 4 else -1.
	var axis: Dictionary = axes[index % 4]
	var lines := PackedStringArray([labels[index], "Per tier:"])
	var titles := {"income_multiplier": "National income", "army_upkeep_multiplier": "Army maintenance cost", "manpower_multiplier": "Manpower capacity", "authority_bonus": "National Authority"}
	for key: String in axis.get("per_tier_effects", {}):
		var amount: float = float(axis.per_tier_effects[key]) * direction
		lines.append("%s: %+.0f%s" % [titles.get(key, key), amount if key == "authority_bonus" else amount * 100., " points" if key == "authority_bonus" else "%"])
	var tier := maxi(0, int(values.get(axis.id, 0) * direction))
	lines.append("Current tier: %d / 5" % tier)
	if str(axis.id)=="authority" and direction<0:lines.append("Tier 3: unadvised Claims. Tier 4: unadvised Permanent Claims.")
	if str(axis.id)=="progress" and direction>0:lines.append("Tier 3: Master Armory building and Fine weapon production with the Fine priority.")
	if str(axis.id)=="society" and direction<0:lines.append("Tier 3: one extra estate privilege slot.")
	lines.append("The opposite direction reverses both effects. Change values through laws and reforms.")
	return "\n".join(lines)

func _layout() -> void:
	_center = size / 2.
	_radius = minf(size.x * .23, size.y * .27)
	for i in buttons.size():
		var ray := Vector2.from_angle(-PI / 2. + i * TAU / 8.)
		var button := buttons[i]
		button.size = Vector2(136, 48)
		var point := _center + ray * (_radius + 84.) - button.size / 2.
		button.position = Vector2(clampf(point.x, 10., size.x - button.size.x - 10.), clampf(point.y, 10., size.y - button.size.y - 10.))
		if i<ornaments.size():
			var ornament:=ornaments[i];ornament.size=Vector2(26,26)
			ornament.position=Vector2(button.size.x*.5-13,-15) if i==0 else Vector2(button.size.x*.5-13,button.size.y-11) if i==4 else Vector2(-11,-13) if ray.x<0 else Vector2(button.size.x-15,-13)
	queue_redraw()

func _draw() -> void:
	if axes.size() != 4 or labels.size() != 8: return
	if painting != null: draw_texture_rect(painting, Rect2(Vector2.ZERO, size), false)
	draw_circle(_center, _radius + 14., Color("#e9dfcce8"))
	for tier in range(1, 6):
		var points := PackedVector2Array()
		for i in 9: points.append(_center + Vector2.from_angle(-PI / 2. + i * TAU / 8.) * _radius * (.15 + .85 * tier / 5.))
		draw_polyline(points, Color("#8b7959"), 1., true)
	var data := PackedVector2Array()
	for i in 8:
		var ray := Vector2.from_angle(-PI / 2. + i * TAU / 8.)
		draw_line(_center, _center + ray * _radius, Color("#9a896e"), 1., true)
		var value := float(values.get(str(axes[i % 4].id), 0)) * (1 if i < 4 else -1)
		data.append(_center + ray * _radius * (.15 + .85 * maxf(0, value) / 5.))
		if value > 0: draw_circle(data[-1], 4., Color("#a7711b"))
	if data.size() == 8:
		draw_colored_polygon(data, Color(.25, .48, .36, .34))
		var border := data.duplicate(); border.append(border[0]); draw_polyline(border, Color("#315b45"), 2., true)
	draw_circle(_center, 3., Color("#5b4b30"))
