extends Control
## Painted court with three independently scrollable columns.
const Native = preload("res://ui/native_campaign.gd")
const DESIGN := Vector2(1672, 941)
const GOLD := Color("#eed093")
const LOW := Color("#f2796e")
const LIBERTY := "Liberty desire below 50% is shown in red. Above 50%, a subject withholds tribute."
var app: Control
var dialog: AcceptDialog
var _holder: String
var _seat: String
var _capital: Button
var _ruler: Label
var _dynasty: Label
var _subjects: VBoxContainer
var _subject_title: Label
var _tribute_rows: Dictionary = {}
var _roster: Array = []
var _month := -1

func configure(host: Control, mandate: Dictionary) -> void:
	app = host
	dialog = get_parent() as AcceptDialog
	name = "MandateCourt"
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var painting := TextureRect.new()
	painting.name = "MandateBackground"
	painting.texture = app._texture("res://Assets/backgrounds/mandate_of_heaven_v268.png")
	painting.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	painting.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	painting.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	painting.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(painting)
	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for edge: String in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + edge, 16)
	add_child(margin)
	var body := VBoxContainer.new()
	margin.add_child(body)
	body.add_theme_constant_override("separation", 10)
	var heading := HBoxContainer.new()
	body.add_child(heading)
	var banner := PanelContainer.new()
	banner.name = "MandateTitleBanner"
	banner.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var trim: StyleBoxFlat = app._style("#0a2328f0", "#e7bb71", 7)
	trim.set_corner_radius_all(4)
	banner.add_theme_stylebox_override("panel",trim)
	heading.add_child(banner)
	var title: Label = app._label(banner, "Mandate of Heaven")
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 28)
	title.add_theme_color_override("font_color", Color.WHITE)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	# Keep the title centered on the window, independently of the Close button.
	var close: Button = app._button(title, "Close", dialog.queue_free)
	close.set_anchors_and_offsets_preset(Control.PRESET_CENTER_RIGHT)
	close.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	close.custom_minimum_size.x = 80
	close.offset_left = -80
	close.offset_right = 0
	var columns := HBoxContainer.new()
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	columns.add_theme_constant_override("separation", 12)
	body.add_child(columns)
	var emperor := column(columns, "Emperor", "EmperorColumn", 1.)
	_holder = str(mandate.holder)
	var identity: Button = app._nation_flag(emperor, _holder)
	identity.name = "EmperorCountryIdentity"
	identity.custom_minimum_size = Vector2(0, 48)
	identity.clip_text = true
	identity.add_theme_constant_override("icon_max_width", 48)
	identity.add_theme_font_size_override("font_size", 23)
	_ruler = text(emperor, "")
	_ruler.add_theme_font_size_override("font_size", 21)
	_dynasty = text(emperor, "")
	_dynasty.add_theme_color_override("font_color", GOLD)
	_dynasty.add_theme_font_size_override("font_size", 16)
	_capital = app._button(emperor, "", func():
		dialog.queue_free()
		app.world_map.focus_province(_seat, 2.2))
	_capital.clip_text = true
	var center := column(columns, "Imperial reforms", "ReformsColumn", 2.05)
	var reforms := preload("res://ui/mandate_reforms.gd").new()
	center.add_child(reforms)
	reforms.configure(app, mandate, dialog, false)
	# Display the original dragon throne as an inset instead of hiding it beneath the text.
	var frame := PanelContainer.new()
	frame.add_theme_stylebox_override("panel", app._style("#0d191b", "#aa8753", 3))
	frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	emperor.add_child(frame)
	var throne := TextureRect.new()
	var crop := AtlasTexture.new()
	crop.atlas = painting.texture
	crop.region = Rect2(0, 300, 424, 640)
	throne.texture = crop
	throne.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	throne.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	throne.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.add_child(throne)
	if app.world_map._ming_heritage != null:
		app._mandate_places(emperor, dialog, "Great Wall", app.world_map._ming_heritage.gates)
		app._mandate_places(emperor, dialog, "Landmarks", app.world_map._ming_heritage.monuments)
		var works := VBoxContainer.new()
		emperor.add_child(works)
		app._button(emperor, "Imperial Works", func():
			if works.get_child_count() == 0: app._imperial_works(works, dialog)
			else: works.visible = not works.visible)
	var subjects := column(columns, "Tributaries", "TributaryColumn", 1.14)
	_subject_title = subjects.get_child(0)
	var legend := text(subjects, "Liberty desire")
	legend.add_theme_font_size_override("font_size", 15)
	legend.mouse_filter = Control.MOUSE_FILTER_STOP
	legend.tooltip_text = LIBERTY
	_subjects = VBoxContainer.new()
	_subjects.add_theme_constant_override("separation", 2)
	subjects.add_child(_subjects)
	_refresh_court(mandate)
	reforms.refreshed.connect(_refresh_court)
	app.get_window().size_changed.connect(fit_window)
	fit_window()

func _refresh_court(mandate: Dictionary) -> void:
	if mandate.is_empty():
		dialog.queue_free()
		return
	if str(mandate.holder) != _holder:
		# A transfer also changes the flag's capital and diplomacy callbacks.
		app._open_mandate.call_deferred()
		return
	_ruler.text = str(mandate.emperor)
	_dynasty.text = "House of " + str(mandate.dynasty) if not str(mandate.dynasty).is_empty() else ""
	_seat = str(mandate.capital)
	_capital.text = "Capital  ·  " + str(app.map_catalog.provinces.get(_seat, {}).get("name", "Imperial seat"))
	_capital.disabled = not app.map_catalog.provinces.has(_seat)
	_capital.tooltip_text = "Show the imperial capital on the map"
	var tributaries: Array = mandate.get("tributaries", [])
	# The native vassals array includes both kinds of imperial subjects.
	var vassals: Array = mandate.get("vassals", []).filter(func(tag): return tag not in tributaries)
	var roster := [tributaries, vassals]
	var changed := roster != _roster
	if changed:
		_roster = roster
		_subject_title.text = "Tributaries  ·  %d" % tributaries.size()
		_tribute_rows.clear()
		for child in _subjects.get_children():
			_subjects.remove_child(child)
			child.queue_free()
		if tributaries.is_empty(): text(_subjects, "No tributaries")
		for tag: String in tributaries:
			var button: Button = app._nation_flag(_subjects, tag)
			button.custom_minimum_size = Vector2(0, 30)
			button.clip_text = true
			button.alignment = HORIZONTAL_ALIGNMENT_RIGHT
			button.add_theme_font_size_override("font_size", 16)
			button.add_theme_constant_override("icon_max_width", 28)
			var country: Label = app._label(button, button.text)
			country.mouse_filter = Control.MOUSE_FILTER_IGNORE
			country.clip_text = true
			country.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
			country.offset_left = 42
			country.offset_right = -72
			country.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			country.add_theme_font_size_override("font_size", 16)
			country.add_theme_color_override("font_color", Color.WHITE)
			button.set_meta("hint", country.text + "\n" + button.tooltip_text)
			button.mouse_entered.connect(func(): app._after_day(button, _refresh_desire.bind(tag)))
			_tribute_rows[tag] = button
		if not vassals.is_empty():
			text(_subjects, "Vassal commands").add_theme_color_override("font_color", GOLD)
			for tag: String in vassals: app._nation_flag(_subjects, tag)
	# A full diplomacy query includes every known clan. Sample the list on monthly
	# settlement or roster changes, and query a single row immediately on hover.
	var date: Dictionary = app.state.date
	var month := int(date.year) * 12 + int(date.month)
	if changed or month != _month:
		_month = month
		for tag: String in _tribute_rows: _refresh_desire(tag)

func _refresh_desire(tag: String) -> void:
	if not _tribute_rows.has(tag): return
	var button: Button = _tribute_rows[tag]
	var data: Dictionary = Native.invoke("diplomacy", {"country": tag})
	var desire: Dictionary = data.get("liberty_desire", {})
	var value := float(desire.get("value", 0.))
	var known := desire.has("value")
	button.text = "  %.1f%%" % value if known else "—"
	button.tooltip_text = str(button.get_meta("hint"))
	if known:
		button.tooltip_text += "\nLiberty desire: %.2f%%\n%s" % [value, LIBERTY]
		for factor: String in desire.get("breakdown", {}):
			button.tooltip_text += "\n%s: %+.2f" % [factor, desire.breakdown[factor]]
	else:
		button.tooltip_text += "\nLiberty desire unknown"
	for role: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
		button.add_theme_color_override(role, LOW if known and value < 50. else GOLD)

func text(parent: Control, value: String) -> Label:
	var label: Label = app._label(parent, value)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.add_theme_color_override("font_color", Color.WHITE)
	return label

func column(parent: Control, title: String, id: String, weight: float) -> VBoxContainer:
	var panel := PanelContainer.new()
	panel.name = id
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.size_flags_stretch_ratio = weight
	var style: StyleBoxFlat = app._style("#0b1c22ed", "#ccaa6d", 11)
	style.set_corner_radius_all(4)
	panel.add_theme_stylebox_override("panel", style)
	parent.add_child(panel)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panel.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)
	var heading := text(list, title)
	heading.add_theme_font_size_override("font_size", 22)
	heading.add_theme_color_override("font_color", GOLD)
	var line := ColorRect.new()
	line.color = Color("#b09058ac")
	line.custom_minimum_size.y = 1
	list.add_child(line)
	return list

func fit_window() -> void:
	var available := app.get_window().get_visible_rect().size
	var ratio := (available * .82) / DESIGN
	dialog.size = Vector2i(DESIGN * minf(ratio.x, ratio.y))
	dialog.position = Vector2i((available - Vector2(dialog.size)) / 2.)

func present() -> void:
	fit_window()
	dialog.popup()
