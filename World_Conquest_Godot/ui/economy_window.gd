extends Window

const Style = preload("res://ui/economy_style.gd")
const WINDOW_SCALE := 0.75

var _title_label: Label
var _frame: PanelContainer
var _body: ScrollContainer
var _page: Control


func _init() -> void:
	visible = false
	borderless = true
	transient = true
	exclusive = true
	unresizable = true
	transparent_bg = true


func _ready() -> void:
	_frame = Style.panel("frame")
	_frame.theme = Style.make_theme()
	var frame_trim := _frame.get_theme_stylebox("panel").duplicate() as StyleBox
	frame_trim.set_content_margin(SIDE_TOP, 10.0)
	frame_trim.set_content_margin(SIDE_BOTTOM, 13.0)
	_frame.add_theme_stylebox_override("panel", frame_trim)
	add_child(_frame)
	# Keep the layout's minimum sizes and scale its drawing and input together.
	_frame.scale = Vector2.ONE * WINDOW_SCALE
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 10)
	_frame.add_child(column)

	var header := Style.panel("header")
	var heading_trim := header.get_theme_stylebox("panel").duplicate() as StyleBox
	heading_trim.set_content_margin(SIDE_TOP, 6.0)
	heading_trim.set_content_margin(SIDE_BOTTOM, 6.0)
	header.add_theme_stylebox_override("panel", heading_trim)
	column.add_child(header)
	var title_row := HBoxContainer.new()
	title_row.custom_minimum_size.y = 47
	header.add_child(title_row)
	var title_spacer := Control.new()
	title_spacer.custom_minimum_size.x = 45
	title_row.add_child(title_spacer)
	_title_label = Style.label("", 37, Style.INK, true)
	_title_label.name = "EconomyTitle"
	_title_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	title_row.add_child(_title_label)
	var cross := Style.button("×")
	cross.name = "EconomyDismiss"
	cross.custom_minimum_size = Vector2(45, 42)
	cross.add_theme_font_size_override("font_size", 29)
	for state_name in ["normal", "hover", "pressed"]:
		var tight := cross.theme.get_stylebox(state_name, "Button").duplicate() as StyleBox
		tight.set_content_margin(SIDE_TOP, 2.0)
		tight.set_content_margin(SIDE_BOTTOM, 2.0)
		cross.add_theme_stylebox_override(state_name, tight)
	cross.tooltip_text = "Close"
	cross.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	cross.pressed.connect(func(): close_requested.emit())
	title_row.add_child(cross)

	_body = ScrollContainer.new()
	_body.name = "EconomyContent"
	_body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(_body)

	var close_button := Style.button("Close")
	close_button.name = "EconomyClose"
	close_button.custom_minimum_size = Vector2(238, 50)
	close_button.add_theme_font_size_override("font_size", 23)
	close_button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	close_button.pressed.connect(func(): close_requested.emit())
	column.add_child(close_button)


func display_page(page: Control, heading: String) -> void:
	if is_instance_valid(_page):
		_body.remove_child(_page)
		_page.queue_free()
	_page = page
	_page.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_page.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_body.add_child(_page)
	_body.scroll_vertical = 0
	title = heading
	_title_label.text = heading
	if visible:
		fit_to_parent()
	else:
		popup_centered(_page_dimensions())


func fit_to_parent() -> void:
	if not visible:
		return
	var parent_window := get_parent().get_window()
	size = _page_dimensions()
	position = (Vector2i(parent_window.get_visible_rect().size) - size) / 2
	if not is_embedded():
		position += parent_window.position


func _page_dimensions() -> Vector2i:
	var available := Vector2i(get_parent().get_window().get_visible_rect().size)
	var content_height := _page.get_combined_minimum_size().y + 156.0 if is_instance_valid(_page) else 260.0
	var desired_height := maxf(float(available.y) / (3.0 * WINDOW_SCALE), content_height)
	var layout_size := Vector2(maxi(300, mini(1220, available.x - 52)),
		minf(desired_height, float(available.y - 56) / WINDOW_SCALE))
	_frame.size = layout_size
	return Vector2i((layout_size * WINDOW_SCALE).round())


func _unhandled_key_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		set_input_as_handled()
		close_requested.emit()
