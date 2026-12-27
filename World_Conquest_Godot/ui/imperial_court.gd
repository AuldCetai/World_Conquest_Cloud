extends Control
## Artwork coordinates are shared by the painting, hit targets and painted trim.
const Native = preload("res://ui/native_campaign.gd")
const Card = preload("res://ui/character_card.gd")
const Ink = preload("res://ui/title_style.gd")
const DESIGN := Vector2(1672, 941)
const GOLD := Color("#edc478")
const PAPER := Color("#fff0cb")
const INK := Color("#362213")
const SEAL := Color("#8b271b")
const ROW_HEIGHT := 41

var app: Control
var dialog: AcceptDialog
var canvas := Control.new()
var painting: Texture2D
var roll := ScrollContainer.new()
var ledger := Control.new()
var support: Label
var fill := ColorRect.new()
var shogun := Button.new()
var shogun_id := ""
var title_banner := PanelContainer.new()
var emperor := Button.new()
var audience := Button.new()
var petition := Button.new()
var depose := Button.new()
var monthly: Label
var emperor_id := ""
var last_rows: Array = []
var day := -1
var pending := false
var submitting := false


func configure(host: Control) -> void:
	name = "ImperialCourt"
	app = host
	dialog = get_parent() as AcceptDialog
	painting = app._texture("res://Assets/backgrounds/imperial_council.png")
	canvas.size = DESIGN
	canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(canvas)
	canvas.draw.connect(_paint)
	resized.connect(_fit_art)
	app.get_window().size_changed.connect(_fit_window)
	_caption(canvas, "Imperial Court", Rect2(606, 13, 460, 71), 49, PAPER)
	_caption(canvas, "S H O G U N", Rect2(690, 601, 282, 29), 17, GOLD)
	_button(shogun,"ShogunPerson",Rect2(681,621,300,45),func():Card.open(app,shogun_id))
	shogun.clip_text=true
	shogun.add_theme_font_size_override("font_size",27)
	shogun.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	_build_scroll()
	_build_banner()
	var close := Button.new()
	_button(close, "CloseCourt", Rect2(1599, 15, 56, 56), dialog.hide)
	close.text = "×"
	close.tooltip_text = "Close Imperial Court (Esc)"
	close.add_theme_font_size_override("font_size", 37)


func present() -> void:
	dialog.show()
	_fit_window()
	dialog.grab_focus()
	_request_refresh()


func _fit_window() -> void:
	if not dialog.visible: return
	var available := app.get_window().get_visible_rect().size
	var ratio := (available * 0.82) / DESIGN
	dialog.size = Vector2i(DESIGN * minf(ratio.x, ratio.y))
	dialog.position = Vector2i((available - Vector2(dialog.size)) * 0.5)
	_fit_art()


func _fit_art() -> void:
	canvas.scale = size / DESIGN


func _caption(parent: Control, title: String, rect: Rect2, points: int, color: Color, align := HORIZONTAL_ALIGNMENT_CENTER) -> Label:
	var label := Label.new()
	label.text = title
	label.clip_text = true
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.horizontal_alignment = align
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.add_theme_font_override("font", Ink.serif())
	label.add_theme_font_size_override("font_size", points)
	label.add_theme_color_override("font_color", color)
	label.add_theme_constant_override("line_spacing", 0)
	parent.add_child(label)
	label.position = rect.position
	label.size = rect.size
	return label


func _button(button: Button, key: String, rect: Rect2, action: Callable) -> void:
	button.name = key
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	button.add_theme_font_override("font", Ink.serif())
	button.add_theme_color_override("font_color", PAPER)
	button.add_theme_color_override("font_hover_color", Color.WHITE)
	button.add_theme_color_override("font_focus_color", PAPER)
	button.add_theme_color_override("font_pressed_color", GOLD)
	button.add_theme_stylebox_override("normal", Ink.plate("#681e13f0", "#d9a353", 2))
	button.add_theme_stylebox_override("hover", Ink.plate("#98381f", "#ffda85", 2))
	button.add_theme_stylebox_override("pressed", Ink.plate("#451711", "#ffd38a", 2))
	button.add_theme_stylebox_override("disabled", Ink.plate("#191f30d0", "#907555", 2))
	button.add_theme_stylebox_override("focus", Ink.plate("#00000000", "#f7d8a0", 3))
	button.pressed.connect(action)
	canvas.add_child(button)
	button.position = rect.position
	button.size = rect.size


func _build_scroll() -> void:
	_caption(canvas, "Court Standings", Rect2(141, 301, 373, 52), 35, INK)
	_caption(canvas, "Clan", Rect2(164, 353, 180, 34), 21, SEAL, HORIZONTAL_ALIGNMENT_LEFT)
	_caption(canvas, "Support", Rect2(362, 353, 120, 34), 21, SEAL, HORIZONTAL_ALIGNMENT_RIGHT)
	roll.name = "CourtStandings"
	roll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	roll.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	var bar := roll.get_v_scroll_bar()
	bar.add_theme_stylebox_override("scroll", Ink.plate("#76472136", "#76472144", 1, 7))
	for part in ["grabber", "grabber_highlight", "grabber_pressed"]:
		bar.add_theme_stylebox_override(part, Ink.plate("#953320" if part == "grabber" else "#b74b25", "#f2c488", 1, 6))
	canvas.add_child(roll)
	roll.position = Vector2(145, 390)
	roll.size = Vector2(366, ROW_HEIGHT * 8)
	roll.add_child(ledger)
	ledger.size_flags_horizontal = SIZE_EXPAND_FILL
	support = _caption(canvas, "", Rect2(166, 728, 311, 43), 23, SEAL)
	var track := ColorRect.new()
	track.color = Color("#5832104f")
	track.mouse_filter = MOUSE_FILTER_IGNORE
	canvas.add_child(track)
	track.position = Vector2(195, 775)
	track.size = Vector2(250, 9)
	fill.color = SEAL
	fill.mouse_filter = MOUSE_FILTER_IGNORE
	track.add_child(fill)
	monthly=preload("res://ui/court_support_label.gd").new()
	monthly.name="MonthlyCourtSupport"
	monthly.add_theme_font_override("font",Ink.serif())
	monthly.add_theme_font_size_override("font_size",20)
	monthly.add_theme_color_override("font_color",INK)
	monthly.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
	monthly.mouse_filter=MOUSE_FILTER_STOP
	canvas.add_child(monthly)
	monthly.position=Vector2(157,787);monthly.size=Vector2(323,38)


func _build_banner() -> void:
	_caption(canvas, "E M P E R O R", Rect2(1300, 159, 246, 30), 18, GOLD)
	_button(emperor, "Emperor", Rect2(1305, 187, 235, 44), _open_emperor)
	emperor.clip_text = true
	emperor.add_theme_font_size_override("font_size", 27)
	emperor.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
	emperor.add_theme_stylebox_override("hover", Ink.plate("#d2a85625", "#d9a353", 1))
	_button(audience,"Audience",Rect2(1310,245,225,58),_order.bind("influence"))
	audience.text="Sponsor an audience"
	audience.add_theme_font_size_override("font_size",22)
	_button(petition,"Petition",Rect2(1310,317,225,58),_order.bind("petition"))
	petition.text="Petition"
	petition.add_theme_font_size_override("font_size",22)
	_button(depose,"DeposeEmperor",Rect2(1310,389,225,52),_order.bind("depose"))
	depose.text="Depose Emperor"
	depose.add_theme_font_size_override("font_size",23)
	title_banner.name="ShogunateBanner"
	title_banner.add_theme_stylebox_override("panel",Ink.plate("#351a12ed","#edc478",2,8))
	canvas.add_child(title_banner)
	title_banner.position=Vector2(1300,461);title_banner.size=Vector2(245,68)

func _title_holder(holder: String) -> void:
	if str(title_banner.get_meta("holder","unset"))==holder:return
	title_banner.set_meta("holder",holder)
	for child: Node in title_banner.get_children():title_banner.remove_child(child);child.queue_free()
	if holder.is_empty():
		var label:=Label.new();label.text="Shogunate vacant";label.add_theme_color_override("font_color",Color.WHITE);title_banner.add_child(label);return
	var flag: Button=app._nation_flag(title_banner,holder)
	flag.name="ShogunateHolderFlag"
	flag.custom_minimum_size=Vector2(0,48);flag.clip_text=true
	flag.tooltip_text="Shogunate: "+str(app.state.countries.get(holder,{}).get("short_name",holder))+"\nClick: capital\nRight-click: diplomacy"
	flag.gui_input.connect(func(event: InputEvent):
		if event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_RIGHT and not event.shift_pressed:
			flag.accept_event();app._after_day(flag,app._diplomacy.bind(holder)))


func _open_emperor() -> void:
	app._after_day(self, func(): Card.open(app, emperor_id))


func _order(action: String) -> void:
	if submitting: return
	submitting = true
	audience.disabled = true
	petition.disabled = true
	depose.disabled = true
	await app._act("imperial_order", {"action":action})
	submitting = false
	refresh()


func _process(_delta: float) -> void:
	if is_visible_in_tree() and day != int(app.state.get("day", 0)):
		_request_refresh()


func _request_refresh() -> void:
	if pending or submitting: return
	pending = true
	app._after_day(self, refresh)


func refresh() -> void:
	pending = false
	if not dialog.visible or app.state.is_empty() or submitting: return
	day = int(app.state.day)
	var data := Native.invoke("imperial_court")
	var player := str(app.state.player_tag)
	var holder := str(data.get("holder", ""))
	var rows: Array = data.get("standings", [])
	if rows != last_rows:
		last_rows = rows
		_update_ledger(rows.duplicate(), player)
	shogun_id=str(data.get("shogun_person",""))
	shogun.text=str(data.get("shogun_name","Vacant"))
	if shogun.text.is_empty():shogun.text="Vacant"
	shogun.disabled=shogun_id.is_empty()
	shogun.tooltip_text="View the current shogun: "+shogun.text
	Card.bind_person(shogun,app,shogun_id)
	_title_holder(holder)
	if emperor_id != str(data.get("emperor", "")) or emperor.text.is_empty():
		emperor_id = str(data.get("emperor", ""))
		var person := Native.invoke("character", {"person":emperor_id})
		emperor.text = str(person.get("person", {}).get("name", "Vacant")).trim_prefix("Emperor ")
		emperor.tooltip_text = "View Emperor " + emperor.text
		emperor.add_theme_font_size_override("font_size", 22 if emperor.text.length() > 13 else 27)
		emperor.disabled = not person.get("ok", false)
		Card.bind_person(emperor, app, emperor_id)
	var value := float(data.get("support", 0))
	monthly.update_sources(float(data.get("monthly_change",0)),data.get("breakdown",{}))
	support.text = "Your support   %.1f / 100" % value
	fill.size = Vector2(2.5 * clampf(value, 0, 100), 9)
	var inflation := clampf(float(app.state.countries[player].get("inflation", 0)), 0, 1000)
	var gold := String.num(roundf(25 * (100 + inflation)) / 100, 2).trim_suffix(".0")
	var price_text: String="%s gold, 5 prestige" % gold
	var audience_block := str(data.get("influence_reason", ""))
	var petition_block := str(data.get("petition_reason", ""))
	_availability(audience, audience_block, "Gain support based on diplomacy and Infamy.\nAvailable once every three months.\nCost with inflation: " + price_text)
	_availability(petition, petition_block, "Requires 60 support, at least 10 more than the incumbent,\nand 25 prestige. Investiture costs 20 prestige.\nAt least a year must pass between appointments.")
	_availability(depose, str(data.get("depose_reason", "")), "Own and core Kyoto. Cost: 80 prestige and 40 ruler legitimacy.\nInstall a new Emperor of your clan. The former sponsor and its allies receive -100 opinion, recovering 1 per month.")


func _availability(button: Button, reason: String, help: String) -> void:
	button.disabled = not reason.is_empty()
	button.mouse_default_cursor_shape = CURSOR_ARROW if button.disabled else CURSOR_POINTING_HAND
	button.tooltip_text = (reason + "\n" if button.disabled else "") + help
	button.accessibility_description = button.tooltip_text


func _update_ledger(rows: Array, player: String) -> void:
	rows.sort_custom(func(a: Dictionary, b: Dictionary):
		if a.support == b.support: return a.name.naturalnocasecmp_to(b.name) < 0
		return a.support > b.support)
	for child in ledger.get_children():
		ledger.remove_child(child)
		child.queue_free()
	ledger.custom_minimum_size = Vector2(343, ROW_HEIGHT * rows.size())
	for i in rows.size():
		var entry: Dictionary = rows[i]
		var own: bool = entry.tag == player
		var row := ColorRect.new()
		row.position.y = i * ROW_HEIGHT
		row.size = Vector2(345, ROW_HEIGHT - 1)
		row.color = Color("#b1371c30") if own else Color("#7d480c0d" if i % 2 else "#00000000")
		row.mouse_filter = MOUSE_FILTER_PASS
		row.tooltip_text = "%s%s    %.1f / 100" % [entry.name, " (you)" if own else "", entry.support]
		row.tooltip_text += "\n" + str(entry.get("ruler_name", "")) + "\nMonthly support: %+.2f" % float(entry.get("monthly_change", 0))
		for cause: String in entry.get("breakdown", {}):
			row.tooltip_text += "\n%s: %+.2f" % [cause, float(entry.breakdown[cause])]
		ledger.add_child(row)
		_caption(row, str(i + 1), Rect2(0, 0, 34, 40), 19, Color("#724529"))
		var flag := TextureRect.new()
		flag.texture = app.world_map.data.flag(entry.tag)
		flag.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		flag.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		flag.mouse_filter = MOUSE_FILTER_IGNORE
		row.add_child(flag)
		flag.position = Vector2(38, 8)
		flag.size = Vector2(35, 24)
		_caption(row, entry.name, Rect2(83, 0, 190, 40), 23, SEAL if own else INK, HORIZONTAL_ALIGNMENT_LEFT)
		_caption(row, "%.1f" % entry.support, Rect2(270, 0, 67, 40), 22, SEAL if own else INK, HORIZONTAL_ALIGNMENT_RIGHT)


func _paint() -> void:
	if painting:
		canvas.draw_texture_rect(painting, Rect2(Vector2.ZERO, DESIGN), false)
	canvas.draw_rect(Rect2(Vector2(2, 2), DESIGN - Vector2(4, 4)), Color("#351908"), false, 4)
	canvas.draw_rect(Rect2(Vector2(5, 5), DESIGN - Vector2(10, 10)), GOLD, false, 2)
	_plaque(Rect2(591, 12, 490, 78), 13)
	_plaque(Rect2(673, 597, 316, 74), 10)
	_rule(153, 500, 351, SEAL)
	_rule(153, 500, 725, SEAL)
	canvas.draw_line(Vector2(145, 387), Vector2(510, 387), Color("#643312a0"), 1.5)
	# A sixteen-petal chrysanthemum on the hanging silk.
	var center := Vector2(1422, 125)
	for i in 16:
		var angle := i * TAU / 16
		var petal := PackedVector2Array()
		for j in 18:
			var t := j * TAU / 18
			petal.append(center + Vector2(20 + 13 * cos(t), 3.5 * sin(t)).rotated(angle))
		canvas.draw_colored_polygon(petal, GOLD)
	canvas.draw_circle(center, 6, GOLD)
	for x in [1316, 1463]:
		canvas.draw_line(Vector2(x, 125), Vector2(x + 65, 125), GOLD, 1.4)


func _rule(left: int, right: int, y: int, color: Color) -> void:
	var mid := Vector2((left + right) * 0.5, y)
	canvas.draw_line(Vector2(left, y), mid - Vector2(11, 0), color, 1.5)
	canvas.draw_line(mid + Vector2(11, 0), Vector2(right, y), color, 1.5)
	canvas.draw_colored_polygon(PackedVector2Array([mid + Vector2(-8, 0), mid + Vector2(0, -4), mid + Vector2(8, 0), mid + Vector2(0, 4)]), color)


func _plaque(area: Rect2, cut: int) -> void:
	for inset in [0, 5]:
		var rect := area.grow(-inset)
		var a := rect.position
		var b := rect.end
		var edge := PackedVector2Array([
			a + Vector2(cut, 0), Vector2(b.x - cut, a.y), Vector2(b.x, a.y + cut),
			b - Vector2(0, cut), b - Vector2(cut, 0), Vector2(a.x + cut, b.y),
			Vector2(a.x, b.y - cut), a + Vector2(0, cut)])
		if inset == 0: canvas.draw_colored_polygon(edge, Color("#1b100cf5"))
		edge.append(edge[0])
		canvas.draw_polyline(edge, GOLD if inset == 0 else Color("#bc843b"), 2.5 if inset == 0 else 1.0, true)
