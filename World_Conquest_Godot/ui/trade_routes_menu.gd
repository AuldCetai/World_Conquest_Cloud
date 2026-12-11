extends VBoxContainer
## Trade-route editor. Destination IDs, percentages and computed profits remain
## separate from formatted text, so sorting never changes the proposed policy.

signal manual_requested(shares: Dictionary)
signal automatic_requested

const Style = preload("res://ui/economy_style.gd")
const MAX_ALLOCATION := 100.0000001

var _market_name := ""
var _rows: Array[Dictionary] = []
var _shares: Dictionary = {}
var _saved_shares: Dictionary = {}
var _editors: Dictionary = {}
var _shown_text: Dictionary = {}
var _edited: Dictionary = {}
var _profit_fields: Array[Control] = []
var _headers: Dictionary = {}
var _manual := false
var _sort_key := "name"
var _sort_ascending := true
var _built := false
var _awaiting_result := false
var _share_width := 180.0
var _profit_width := 195.0
var _scroll: ScrollContainer
var _list: VBoxContainer
var _total: Label
var _mode: Label
var _status: Label
var _apply: Button
var _automatic: Button


func _ready() -> void:
	_ensure_ui()
	_update_column_widths()


func setup(market_name: String, rows: Array[Dictionary], manual: bool) -> void:
	_ensure_ui()
	_market_name = market_name
	_manual = manual
	_rows.clear()
	_shares.clear()
	for source: Dictionary in rows:
		var id := str(source.get("id", ""))
		if id.is_empty() or _shares.has(id):
			continue
		var share := float(source.get("share", 0.0))
		_rows.append({"id": id, "name": str(source.get("name", id)),
			"share": share, "profit": float(source.get("profit", 0.0))})
		_shares[id] = share
	_saved_shares = _shares.duplicate()
	_awaiting_result = false
	_apply.disabled = _rows.is_empty()
	_automatic.disabled = false
	_status.text = ""
	_status.hide()
	_rebuild_rows()
	_refresh_totals()


func refresh_market(rows: Array[Dictionary], manual: bool) -> void:
	setup(_market_name, rows, manual)


func focus_destination(id: String) -> void:
	if _editors.has(id):
		var editor: SpinBox = _editors[id]
		editor.get_line_edit().grab_focus.call_deferred()


func show_result(message: String, success: bool) -> void:
	_ensure_ui()
	_awaiting_result = false
	_apply.disabled = _rows.is_empty()
	_automatic.disabled = false
	_status.text = message
	_status.add_theme_color_override("font_color", Style.POSITIVE if success else Style.NEGATIVE)
	_status.visible = not message.is_empty()


func _ensure_ui() -> void:
	if _built:
		return
	_built = true
	theme = Style.make_theme()
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	custom_minimum_size = Vector2(520, 425)
	add_theme_constant_override("separation", 10)
	resized.connect(_update_column_widths)

	var table := Style.panel("section")
	table.name = "RoutesTable"
	table.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(table)
	var table_body := VBoxContainer.new()
	table_body.add_theme_constant_override("separation", 5)
	table.add_child(table_body)

	var header := Style.panel("header")
	header.name = "ColumnHeaders"
	table_body.add_child(header)
	var header_row := HBoxContainer.new()
	header_row.add_theme_constant_override("separation", 12)
	header.add_child(header_row)
	_make_header(header_row, "name", "Destination", "market")
	_make_header(header_row, "share", "Export %")
	_make_header(header_row, "profit", "Profit")
	var scrollbar_space := Control.new()
	scrollbar_space.custom_minimum_size.x = 18
	header_row.add_child(scrollbar_space)

	_scroll = ScrollContainer.new()
	_scroll.name = "DestinationsScroll"
	_scroll.custom_minimum_size.y = 175
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_scroll.follow_focus = true
	table_body.add_child(_scroll)
	_list = VBoxContainer.new()
	_list.name = "DestinationRows"
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 3)
	_scroll.add_child(_list)

	var totals := HBoxContainer.new()
	add_child(totals)
	_mode = Style.label("", 17, Style.MUTED)
	_mode.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	totals.add_child(_mode)
	_total = Style.label("Total: 0.00%", 19, Style.GOLD, true)
	_total.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	totals.add_child(_total)

	_apply = Style.button("Apply Manual Shares", false, "income")
	_apply.name = "ApplyManualShares"
	_apply.custom_minimum_size.y = 52
	_apply.tooltip_text = "Apply these export percentages. The combined allocation may not exceed 100%."
	_apply.pressed.connect(_apply_manual_shares)
	add_child(_apply)
	_automatic = Style.button("Use Automatic Routes", true, "ship")
	_automatic.name = "UseAutomaticRoutes"
	_automatic.custom_minimum_size.y = 52
	_automatic.tooltip_text = "Let the market choose export allocations automatically."
	_automatic.pressed.connect(_use_automatic_routes)
	add_child(_automatic)

	_status = Style.label("", 17, Style.MUTED)
	_status.name = "NativeStatus"
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.hide()
	add_child(_status)
	_update_header_labels()


func _make_header(parent: HBoxContainer, key: String, title: String, symbol: String = "") -> void:
	var button := Style.button(title, false, symbol)
	button.name = "Sort" + key.capitalize()
	button.flat = true
	button.custom_minimum_size.y = 32
	button.add_theme_font_size_override("font_size", 22)
	button.add_theme_color_override("font_color", Color.WHITE)
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL if key == "name" else Control.SIZE_FILL
	button.alignment = HORIZONTAL_ALIGNMENT_LEFT if key == "name" else HORIZONTAL_ALIGNMENT_CENTER
	button.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	button.tooltip_text = "Sort destinations by name" if key == "name" else (
		"Export % allocates this market’s exports. Click to sort numerically." if key == "share" else "Profit is a read-only computed estimate. Click to sort numerically.")
	button.pressed.connect(_sort_by.bind(key))
	parent.add_child(button)
	_headers[key] = button


func _sort_by(key: String) -> void:
	_commit_editor_text()
	if _sort_key == key:
		_sort_ascending = not _sort_ascending
	else:
		_sort_key = key
		_sort_ascending = key == "name"
	_rebuild_rows()


func _row_before(a: Dictionary, b: Dictionary) -> bool:
	if _sort_key == "name":
		var compared := str(a.name).naturalnocasecmp_to(str(b.name))
		if compared != 0:
			return compared < 0 if _sort_ascending else compared > 0
	else:
		var left := float(_shares.get(str(a.id), 0.0)) if _sort_key == "share" else float(a.profit)
		var right := float(_shares.get(str(b.id), 0.0)) if _sort_key == "share" else float(b.profit)
		if left != right:
			return left < right if _sort_ascending else left > right
	var names := str(a.name).naturalnocasecmp_to(str(b.name))
	return names < 0 if names != 0 else str(a.id) < str(b.id)


func _rebuild_rows() -> void:
	if not _built:
		return
	for child: Node in _list.get_children():
		_list.remove_child(child)
		child.queue_free()
	_editors.clear()
	_shown_text.clear()
	_edited.clear()
	_profit_fields.clear()
	var ordered: Array[Dictionary] = _rows.duplicate()
	ordered.sort_custom(_row_before)
	for index in range(ordered.size()):
		_build_row(ordered[index], index)
	if ordered.is_empty():
		var empty := Style.label("No export destinations are available for this market.", 19, Style.MUTED)
		empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		empty.custom_minimum_size.y = 80
		_list.add_child(empty)
	_update_header_labels()
	_update_column_widths()


func _build_row(record: Dictionary, index: int) -> void:
	var id := str(record.id)
	var row := Style.panel("alternate" if index % 2 == 0 else "section")
	row.name = "Route_" + id.validate_node_name()
	row.set_meta("destination_id", id)
	# Keep alternating plates the same height despite their different theme padding.
	var row_style := row.get_theme_stylebox("panel").duplicate() as StyleBox
	for side in [SIDE_TOP, SIDE_BOTTOM]:
		row_style.set_content_margin(side, 3)
	for side in [SIDE_LEFT, SIDE_RIGHT]:
		row_style.set_content_margin(side, 10)
	row.add_theme_stylebox_override("panel", row_style)
	_list.add_child(row)
	var body := HBoxContainer.new()
	body.add_theme_constant_override("separation", 12)
	row.add_child(body)
	body.add_child(Style.icon("crate", 30))
	var destination := Style.label(str(record.name), 22, Style.INK, true)
	destination.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	destination.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	destination.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	destination.tooltip_text = str(record.name)
	body.add_child(destination)

	var editor := SpinBox.new()
	editor.name = "ExportShare"
	editor.min_value = 0.0
	editor.max_value = 100.0
	editor.step = 0.01
	editor.custom_arrow_step = 1.0
	editor.suffix = "%"
	editor.alignment = HORIZONTAL_ALIGNMENT_CENTER
	editor.custom_minimum_size = Vector2(_share_width, 44)
	editor.value = float(_shares[id])
	editor.tooltip_text = "Type an export percentage for %s or use the arrows to adjust by 1%%." % record.name
	body.add_child(editor)
	_editors[id] = editor
	_shown_text[id] = editor.get_line_edit().text
	editor.get_line_edit().select_all_on_focus = true
	editor.get_line_edit().text_changed.connect(_mark_text_edited.bind(id))
	editor.value_changed.connect(_share_changed.bind(id))

	var profit_field := Style.panel("field")
	profit_field.name = "ComputedProfit"
	profit_field.custom_minimum_size = Vector2(_profit_width, 44)
	profit_field.tooltip_text = "Computed route profit: %.8f ducats. This field is read-only." % float(record.profit)
	body.add_child(profit_field)
	_profit_fields.append(profit_field)
	var profit := float(record.profit)
	var amount := Style.label("%.2f" % profit, 22,
		Style.POSITIVE if profit > 0.0 else (Style.NEGATIVE if profit < 0.0 else Style.INK), true)
	amount.name = "ProfitValue"
	amount.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	amount.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	profit_field.add_child(amount)


func _mark_text_edited(_text: String, id: String) -> void:
	_edited[id] = true
	var editor: SpinBox = _editors[id]
	_normalize_decimal_separator(editor.get_line_edit())


func _normalize_decimal_separator(field: LineEdit) -> void:
	if not field.text.contains(","):
		return
	var normalized := field.text.replace(",", ".")
	if not normalized.strip_edges().trim_suffix("%").strip_edges().is_valid_float():
		return
	var caret := field.caret_column
	field.text = normalized
	field.caret_column = caret


func _share_changed(value: float, id: String) -> void:
	_shares[id] = value
	# A spinner step already changed the Range. Do not reapply a LineEdit string
	# that Godot has not reformatted yet in this same input frame.
	_edited.erase(id)
	if _editors.has(id):
		var editor: SpinBox = _editors[id]
		_shown_text[id] = editor.get_line_edit().text
	_refresh_totals()


func _commit_editor_text() -> void:
	# SpinBox may still hold its previous Range value while the user is typing.
	# Apply before reading it, including when a mouse click immediately submits.
	for id: String in _editors:
		var editor: SpinBox = _editors[id]
		if not is_instance_valid(editor):
			continue
		if _edited.has(id) or editor.get_line_edit().text != str(_shown_text.get(id, "")):
			_normalize_decimal_separator(editor.get_line_edit())
			editor.apply()
			_shares[id] = editor.value
			_shown_text[id] = editor.get_line_edit().text
	_edited.clear()
	_refresh_totals()


func _allocation_total() -> float:
	var total := 0.0
	for value in _shares.values():
		total += float(value)
	return total


func _refresh_totals() -> void:
	if not _built:
		return
	var total := _allocation_total()
	_total.text = "Total: %.2f%%" % total
	_total.add_theme_color_override("font_color", Style.NEGATIVE if total > MAX_ALLOCATION else Style.GOLD)
	var changed := _shares != _saved_shares
	_mode.text = "Unsaved manual shares" if changed else ("Manual routes · Edit Export %" if _manual else "Automatic routes · Set Export %")
	_mode.tooltip_text = "Export policy for %s. Apply manual shares to save your edits." % _market_name
	_mode.add_theme_color_override("font_color", Style.GOLD if changed else Style.MUTED)


func _update_header_labels() -> void:
	for key: String in _headers:
		var base: String = {"name": "Destination", "share": "Export %", "profit": "Profit"}[key]
		_headers[key].text = base + ("  ▲" if _sort_ascending else "  ▼") if _sort_key == key else base + "  ↕"


func _update_column_widths() -> void:
	if not _built:
		return
	_share_width = 180.0 if size.x >= 900.0 else (155.0 if size.x >= 720.0 else 130.0)
	_profit_width = 195.0 if size.x >= 900.0 else (170.0 if size.x >= 720.0 else 145.0)
	_headers["share"].custom_minimum_size.x = _share_width
	_headers["profit"].custom_minimum_size.x = _profit_width
	for editor: SpinBox in _editors.values():
		editor.custom_minimum_size.x = _share_width
	for field: Control in _profit_fields:
		field.custom_minimum_size.x = _profit_width


func _apply_manual_shares() -> void:
	if _awaiting_result:
		return
	_commit_editor_text()
	if _allocation_total() > MAX_ALLOCATION:
		show_result("Export shares can total at most 100%.", false)
		return
	_awaiting_result = true
	_apply.disabled = true
	_automatic.disabled = true
	manual_requested.emit(_shares.duplicate())


func _use_automatic_routes() -> void:
	if _awaiting_result:
		return
	_commit_editor_text()
	_awaiting_result = true
	_apply.disabled = true
	_automatic.disabled = true
	automatic_requested.emit()
