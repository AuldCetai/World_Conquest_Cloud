extends Control
## Fixed design canvas scales as a whole; every column scrolls independently.
const Native = preload("res://ui/native_campaign.gd")
const Style = preload("res://ui/mandate_style.gd")
const DESIGN := Vector2(1440, 810)
var app: Control
var dialog: AcceptDialog
var stage: Control
var tributary_rows: Array[Control] = []
var search: LineEdit
var liberty_descending := true
func configure(host: Control, mandate: Dictionary) -> void:
	app = host
	dialog = get_parent() as AcceptDialog
	name = "MandateCourt"
	theme = Style.theme_for_court()
	theme.set_stylebox("panel", "AcceptDialog", StyleBoxEmpty.new())
	dialog.theme = theme
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stage = Control.new()
	stage.name = "CourtCanvas"
	stage.size = DESIGN
	add_child(stage)
	var painting := TextureRect.new()
	painting.name = "MandateBackground"
	painting.texture = app._texture("res://Assets/backgrounds/mandate_court_v290.png")
	painting.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	painting.stretch_mode = TextureRect.STRETCH_SCALE
	painting.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	painting.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stage.add_child(painting)
	var heading := Label.new()
	heading.text = "Mandate of Heaven"
	heading.add_theme_font_size_override("font_size", 37)
	heading.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	heading.position = Vector2(410, 20)
	heading.size = Vector2(620, 77)
	heading.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	stage.add_child(heading)
	var close: Button = app._button(stage, "×", dialog.queue_free)
	close.name = "CloseMandate"
	close.position = Vector2(DESIGN.x - 62, 18)
	close.size = Vector2(40, 40)
	close.tooltip_text = "Close"
	var columns := HBoxContainer.new()
	columns.position = Vector2(23, 137)
	columns.size = Vector2(1394, 614)
	columns.add_theme_constant_override("separation", 12)
	stage.add_child(columns)
	var emperor := column(columns, "Emperor", "EmperorColumn", .25)
	var portrait := TextureRect.new()
	portrait.name = "EmperorPainting"
	var portrait_source: Texture2D = app._texture("res://Assets/backgrounds/mandate_emperor_v290.png")
	var portrait_crop := AtlasTexture.new()
	portrait_crop.atlas = portrait_source
	portrait_crop.region = Rect2(0, 0, portrait_source.get_width(), portrait_source.get_height() * .56)
	portrait.texture = portrait_crop
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	portrait.custom_minimum_size.y = 230
	portrait.size_flags_vertical = Control.SIZE_EXPAND_FILL
	portrait.tooltip_text = "Imperial portrait · representative artwork"
	emperor.add_child(portrait)
	var holder := str(mandate.holder)
	var identity: Button = app._nation_flag(emperor, holder)
	identity.name = "EmperorCountryIdentity"
	identity.custom_minimum_size.y = 45
	identity.add_theme_constant_override("icon_max_width", 38)
	var ruler := text(emperor, str(mandate.emperor), 22)
	preload("res://ui/character_card.gd").bind_person(ruler, app, str(mandate.get("person", "")))
	text(emperor, str(mandate.dynasty) + " Dynasty", 18)
	var seat := str(mandate.capital)
	app._button(emperor, "★  " + str(app.map_catalog.provinces.get(seat, {}).get("name", "Imperial seat")), func():
		dialog.queue_free(); app.world_map.focus_province(seat, 2.2))
	if app.world_map._ming_heritage != null:
		app._mandate_places(emperor, dialog, "Great Wall", app.world_map._ming_heritage.gates)
		app._mandate_places(emperor, dialog, "Landmarks", app.world_map._ming_heritage.monuments)
		var works: Button = app._button(emperor, "Imperial Works  ›", func():
			var list: VBoxContainer = app._dialog("Imperial Works")
			app._imperial_works(list, list.get_meta("dialog"))
			app.PopupLayout.show_body(list))
		works.name = "ImperialWorks"
	var center := column(columns, "", "ReformsColumn", .43)
	var reforms := preload("res://ui/mandate_reforms.gd").new()
	center.add_child(reforms)
	reforms.configure(app, mandate, dialog, false)
	var subjects := column(columns, "Tributaries", "TributaryColumn", .32)
	search = LineEdit.new()
	search.name = "SearchTributaries"
	search.placeholder_text = "Search tributaries"
	search.custom_minimum_size.y = 37
	subjects.add_child(search)
	search.text_changed.connect(_filter)
	var sort: Button = app._button(subjects, "State                 Liberty Desire ▼", _sort_rows)
	sort.name = "SortTributaryLiberty"
	sort.alignment = HORIZONTAL_ALIGNMENT_LEFT
	sort.tooltip_text = "Sort tributaries by Liberty Desire"
	var rows := VBoxContainer.new()
	rows.name = "TributaryRows"
	subjects.add_child(rows)
	var tributaries: Array = mandate.get("tributaries", [])
	if tributaries.is_empty(): text(rows, "No tributaries")
	for tag: String in tributaries:
		var data: Dictionary = Native.invoke("diplomacy", {"country": tag})
		var desire: Dictionary = data.get("liberty_desire", {})
		var value := float(desire.get("value", 0.))
		var row := VBoxContainer.new()
		row.name = "Tributary_" + tag
		row.set_meta("liberty", value)
		row.add_theme_constant_override("separation", 3)
		rows.add_child(row)
		tributary_rows.append(row)
		var line := HBoxContainer.new()
		row.add_child(line)
		var button: Button = app._nation_flag(line, tag)
		button.custom_minimum_size.x = 0
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.clip_text = true
		button.flat = true
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.add_theme_constant_override("icon_max_width", 34)
		row.set_meta("search", button.text.to_lower())
		var percent := text(line, "%.1f%%" % value, 21)
		percent.autowrap_mode = TextServer.AUTOWRAP_OFF
		percent.custom_minimum_size.x = 82
		percent.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		percent.add_theme_color_override("font_color", Color("#ef897a") if value < 50. else Style.GOLD)
		percent.tooltip_text = "Liberty Desire: %.1f%%\nSubjects above 50%% withhold tribute and remain in their homeland during wars." % value
		var bar := ProgressBar.new()
		bar.name = "LibertyDesire"
		bar.max_value = 100
		bar.value = value
		bar.show_percentage = false
		bar.custom_minimum_size.y = 5
		var track := Style.plate(Color("#303c36"), Color("#506153"), 0)
		track.set_content_margin_all(0)
		bar.add_theme_stylebox_override("background", track)
		var fill := Style.plate(Color("#b44b40") if value > 75 else Color("#c49436"), Color.TRANSPARENT, 0)
		fill.set_content_margin_all(0)
		bar.add_theme_stylebox_override("fill", fill)
		row.add_child(bar)
	_sort_rows(false)
	app.get_window().size_changed.connect(fit_window)
	fit_window()
func _filter(query: String) -> void:
	for row: Control in tributary_rows: row.visible = query.is_empty() or query.to_lower() in str(row.get_meta("search"))
func _sort_rows(toggle: bool = true) -> void:
	if toggle: liberty_descending = not liberty_descending
	tributary_rows.sort_custom(func(a: Control, b: Control):
		return float(a.get_meta("liberty")) > float(b.get_meta("liberty")) if liberty_descending else float(a.get_meta("liberty")) < float(b.get_meta("liberty")))
	for row: Control in tributary_rows: row.get_parent().move_child(row, -1)
	if is_instance_valid(search):
		var sorter := search.get_parent().get_node("SortTributaryLiberty") as Button
		sorter.text = "State                 Liberty Desire " + ("▼" if liberty_descending else "▲")
func text(parent: Control, value: String, px: int = 20) -> Label:
	var label: Label = app._label(parent, value)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size", px)
	label.add_theme_color_override("font_color", Style.IVORY)
	return label
func column(parent: Control, title: String, id: String, weight: float) -> VBoxContainer:
	var panel := PanelContainer.new()
	panel.name = id
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.size_flags_stretch_ratio = weight
	panel.add_theme_stylebox_override("panel", Style.plate(Color("#102826e8")))
	parent.add_child(panel)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panel.add_child(scroll)
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 7)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)
	if not title.is_empty(): text(list, title, 27)
	return list
func fit_window() -> void:
	var available := app.get_window().get_visible_rect().size
	var factor := minf(available.x * .94 / DESIGN.x, available.y * .90 / DESIGN.y)
	dialog.size = Vector2i(DESIGN * factor)
	dialog.position = Vector2i((available - Vector2(dialog.size)) / 2.)
	stage.scale = Vector2.ONE * factor
func present() -> void:
	fit_window()
	dialog.popup()
