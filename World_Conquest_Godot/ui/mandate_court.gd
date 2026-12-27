extends Control
## Same viewport fit as Imperial Court, with independent scrollable columns.
const Native = preload("res://ui/native_campaign.gd")
const DESIGN := Vector2(1672, 941)
var app: Control
var dialog: AcceptDialog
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
	for edge: String in ["left", "right", "top", "bottom"]: margin.add_theme_constant_override("margin_" + edge, 20)
	add_child(margin)
	var body := VBoxContainer.new()
	margin.add_child(body)
	var heading := HBoxContainer.new()
	body.add_child(heading)
	var balance := Control.new()
	balance.custom_minimum_size.x = 80
	heading.add_child(balance)
	var banner := PanelContainer.new()
	banner.name = "MandateTitleBanner"
	banner.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var trim := StyleBoxFlat.new()
	trim.bg_color = Color("#263b3dec")
	trim.border_color = Color("#d2b579")
	trim.set_border_width_all(2)
	trim.set_corner_radius_all(4)
	trim.set_content_margin_all(8)
	banner.add_theme_stylebox_override("panel",trim)
	heading.add_child(banner)
	var title: Label = app._label(banner, "Mandate of Heaven")
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 26)
	title.add_theme_color_override("font_color", Color.WHITE)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var close: Button = app._button(heading, "Close", dialog.queue_free)
	close.custom_minimum_size.x = 80
	var columns := HBoxContainer.new()
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	columns.add_theme_constant_override("separation", 14)
	body.add_child(columns)
	var emperor := column(columns, "Emperor", "EmperorColumn", 1.)
	var holder := str(mandate.holder)
	var identity: Button = app._nation_flag(emperor, holder)
	identity.name = "EmperorCountryIdentity"
	identity.custom_minimum_size.y = 52
	identity.add_theme_constant_override("icon_max_width", 48)
	text(emperor, str(mandate.emperor))
	text(emperor, "Dynasty: " + str(mandate.dynasty))
	var seat := str(mandate.capital)
	app._button(emperor, str(app.map_catalog.provinces.get(seat, {}).get("name", "Imperial seat")), func():
		dialog.queue_free(); app.world_map.focus_province(seat, 2.2))
	var center := column(columns, "Imperial reforms", "ReformsColumn", 2.1)
	var reforms := preload("res://ui/mandate_reforms.gd").new()
	center.add_child(reforms)
	reforms.configure(app, mandate, dialog, false)
	var spacer := Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	emperor.add_child(spacer)
	if app.world_map._ming_heritage != null:
		app._mandate_places(emperor, dialog, "Great Wall", app.world_map._ming_heritage.gates)
		app._mandate_places(emperor, dialog, "Landmarks", app.world_map._ming_heritage.monuments)
		var works := VBoxContainer.new()
		emperor.add_child(works)
		app._button(emperor, "Imperial Works", func():
			if works.get_child_count() == 0: app._imperial_works(works, dialog)
			else: works.visible = not works.visible)
	var subjects := column(columns, "Tributaries", "TributaryColumn", 1.1)
	var tributaries: Array = mandate.get("tributaries", [])
	if tributaries.is_empty(): text(subjects, "No tributaries")
	for tag: String in tributaries:
		var button: Button = app._nation_flag(subjects, tag)
		var data: Dictionary = Native.invoke("diplomacy", {"country": tag})
		var desire: Dictionary = data.get("liberty_desire", {})
		var value := float(desire.get("value", 0.))
		button.text += "  %.1f%%" % value
		button.tooltip_text += "\nLiberty desire: %.1f%%" % value
		button.custom_minimum_size.x = 0
		button.clip_text = true
		if value < 50.:
			for role: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]: button.add_theme_color_override(role, Color("#f2796e"))
	var commands: Array = mandate.get("vassals", [])
	if not commands.is_empty():
		text(subjects, "Vassal commands")
		for tag: String in commands: app._nation_flag(subjects, tag)
	app.get_window().size_changed.connect(fit_window)
	fit_window()
func text(parent: Control, value: String) -> Label:
	var label: Label = app._label(parent, value)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_color_override("font_color", Color.WHITE)
	return label
func column(parent: Control, title: String, id: String, weight: float) -> VBoxContainer:
	var panel := PanelContainer.new()
	panel.name = id
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.size_flags_stretch_ratio = weight
	var style := StyleBoxFlat.new()
	style.bg_color = Color("#20262bd9")
	style.border_color = Color("#c8af79")
	style.set_border_width_all(1)
	style.content_margin_left = 12; style.content_margin_right = 12
	style.content_margin_top = 12; style.content_margin_bottom = 12
	panel.add_theme_stylebox_override("panel", style)
	parent.add_child(panel)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panel.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)
	text(list, title).add_theme_font_size_override("font_size", 20)
	return list
func fit_window() -> void:
	var available := app.get_window().get_visible_rect().size
	var ratio := (available * .82) / DESIGN
	dialog.size = Vector2i(DESIGN * minf(ratio.x, ratio.y))
	dialog.position = Vector2i((available - Vector2(dialog.size)) / 2.)
func present() -> void:
	fit_window()
	dialog.popup()
