extends VBoxContainer
## Select a source and destination; Native owns allocation, forecasting and limits.
signal manual_requested(shares: Dictionary)
signal automatic_requested
signal source_requested(id: String)
signal refresh_requested

const Style = preload("res://ui/economy_style.gd")
const View = preload("res://ui/trade_route_view.gd")
const DestinationButton = preload("res://ui/trade_destination_button.gd")
const MAX_ALLOCATION := 100.0000001

var _market_name := ""
var _source := ""
var _rows: Array[Dictionary] = []
var _shares: Dictionary = {}
var _saved_shares: Dictionary = {}
var _drafts: Dictionary = {}
var _editors: Dictionary = {}
var _edited: Dictionary = {}
var _headers: Dictionary = {}
var _row_buttons: Dictionary = {}
var _merchant: Dictionary = {}
var _observed: Array = []
var _read_only := false
var _selected := ""
var _manual := false
var _sort_key := "name"
var _sort_ascending := true
var _built := false
var _awaiting_result := false
var _advanced := false
var _scroll: ScrollContainer
var _list: VBoxContainer
var _total: Label
var _mode: Label
var _status: Label
var _pool: Label
var _detail: RichTextLabel
var _picker: OptionButton
var _apply: Button
var _activate: Button
var _stop: Button
var _automatic: Button
var _split: CheckButton


func _ready() -> void:
	_ensure_ui()


func setup(market_name: String, rows: Array[Dictionary], manual: bool, context: Dictionary = {}) -> void:
	_ensure_ui()
	var next_source := str(context.get("source", _source))
	if not _source.is_empty() and next_source != _source:
		_commit_editor_text()
		_save_draft()
	_source = next_source
	_market_name = market_name
	_observed = context.get("observed", [])
	_read_only = context.has("observed")
	_activate.get_parent().visible = not _read_only
	_automatic.visible = not _read_only
	_split.visible = not _read_only
	_mode.get_parent().visible = not _read_only
	_manual = manual
	_merchant = context.get("merchant", _merchant).duplicate()
	if context.has("markets"):
		_picker.clear()
		for market: Dictionary in context.markets:
			_picker.add_item(str(market.get("name", market.id)))
			var index := _picker.item_count - 1
			_picker.set_item_metadata(index, str(market.id))
			if str(market.id) == _source:
				_picker.select(index)
		_picker.disabled = _picker.item_count == 0
		if _read_only: _picker.text = "Regional trade   ·   No owned centre"
	_rows.clear()
	_shares.clear()
	for record: Dictionary in rows:
		var id := str(record.get("id", ""))
		if id.is_empty() or _shares.has(id):
			continue
		_rows.append(record.duplicate(true))
		_shares[id] = float(record.get("share", 0.0))
	_saved_shares = _shares.duplicate()
	if _drafts.has(_source):
		for id: String in _shares:
			_shares[id] = float(_drafts[_source].get(id, _shares[id]))
	_awaiting_result = false
	_status.hide()
	_pool.text = View.merchant_text(_merchant)
	_pool.tooltip_text = View.merchant_tooltip(_merchant)
	if not _has_destination(_selected):
		_selected = ""
		for row: Dictionary in _rows:
			if row.get("active", false) or float(row.get("share", 0.0)) > 0.0:
				_selected = str(row.id)
				break
		if _selected.is_empty() and not _rows.is_empty():
			_selected = str(_rows.front().id)
	_rebuild_rows()
	_refresh_totals()
	_update_selection()


func refresh_market(rows: Array[Dictionary], manual: bool, context: Dictionary = {}) -> void:
	_commit_editor_text()
	_save_draft()
	var scroll := _scroll.scroll_vertical
	var focused_id := ""
	var caret := 0
	for id: String in _editors:
		var field: LineEdit = _editors[id].get_line_edit()
		if field.has_focus():
			focused_id = id
			caret = field.caret_column
	setup(_market_name, rows, manual, context)
	_scroll.set_deferred("scroll_vertical", scroll)
	if not focused_id.is_empty() and _editors.has(focused_id):
		_restore_focus.call_deferred(focused_id, caret)


func accept_policy() -> void:
	# Only a successful Native write discards the submitted draft.
	_drafts.erase(_source)
	_shares = _saved_shares.duplicate()


func _restore_focus(id: String, caret: int) -> void:
	if _editors.has(id):
		var field: LineEdit = _editors[id].get_line_edit()
		field.grab_focus()
		field.caret_column = caret


func focus_destination(id: String) -> void:
	if not id.is_empty() and _has_destination(id):
		_selected = id
		_update_selection()
		_focus_row.call_deferred(id)


func _focus_row(id: String) -> void:
	if _row_buttons.has(id) and is_instance_valid(_row_buttons[id]) and _row_buttons[id].is_inside_tree():
		_row_buttons[id].grab_focus()


func show_result(message: String, success: bool) -> void:
	_awaiting_result = false
	_status.text = message
	_status.add_theme_color_override("font_color", Style.POSITIVE if success else Style.NEGATIVE)
	_status.visible = not message.is_empty()
	_update_selection()


func _ensure_ui() -> void:
	if _built:
		return
	_built = true
	theme = Style.make_theme()
	custom_minimum_size = Vector2(600, 500)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 8)
	var source_row := HBoxContainer.new()
	add_child(source_row)
	source_row.add_child(Style.label("From", 18, Style.GOLD, true))
	_picker = OptionButton.new()
	_picker.name = "SourceMarket"
	_picker.custom_minimum_size = Vector2(230, 40)
	_picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_picker.tooltip_text = "Choose an owned source market centre. Its legal owner controls exports."
	_picker.item_selected.connect(func(index: int): source_requested.emit(str(_picker.get_item_metadata(index))))
	source_row.add_child(_picker)
	var refresh := Style.button("Refresh", false, "market")
	refresh.name = "RefreshTradeForecast"
	refresh.tooltip_text = "Refresh live profits and merchant capacity; keep unsaved export shares."
	refresh.pressed.connect(func(): refresh_requested.emit())
	source_row.add_child(refresh)
	_pool = Style.label("", 17, Style.GOLD)
	_pool.name = "MerchantPool"
	add_child(_pool)

	var table := Style.panel("section")
	table.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(table)
	var table_body := VBoxContainer.new()
	table.add_child(table_body)
	var header := HBoxContainer.new()
	table_body.add_child(header)
	for key: String in ["name", "share", "profit"]:
		var button := Style.button("")
		button.name = "Sort" + key.capitalize()
		button.flat = true
		button.custom_minimum_size = Vector2(110 if key == "share" else 190 if key == "profit" else 250, 32)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL if key == "name" else Control.SIZE_FILL
		button.pressed.connect(_sort_by.bind(key))
		header.add_child(button)
		_headers[key] = button
	_scroll = ScrollContainer.new()
	_scroll.name = "DestinationsScroll"
	_scroll.custom_minimum_size.y = 185
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.follow_focus = true
	table_body.add_child(_scroll)
	_list = VBoxContainer.new()
	_list.name = "DestinationRows"
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 3)
	_scroll.add_child(_list)
	var detail_panel := Style.panel("field")
	add_child(detail_panel)
	_detail = RichTextLabel.new()
	_detail.name = "SelectedDestinationForecast"
	_detail.bbcode_enabled = true
	_detail.fit_content = true
	_detail.scroll_active = false
	_detail.add_theme_font_size_override("normal_font_size", 17)
	detail_panel.add_child(_detail)
	var actions := HBoxContainer.new()
	add_child(actions)
	_activate = Style.button("Activate route", true, "ship")
	_activate.name = "ActivateDestination"
	_activate.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_activate.pressed.connect(_activate_destination)
	actions.add_child(_activate)
	_stop = Style.button("Stop exports", false)
	_stop.name = "StopExports"
	_stop.tooltip_text = "Disable this source's exports and release its route merchants. Other sources stay unchanged."
	_stop.pressed.connect(func(): _submit({}))
	actions.add_child(_stop)
	_automatic = Style.button("Use Automatic Routes", false, "ship")
	_automatic.name = "UseAutomaticRoutes"
	_automatic.tooltip_text = "Let Native choose routes within the shared merchant limit."
	_automatic.pressed.connect(_use_automatic_routes)
	add_child(_automatic)
	var totals := HBoxContainer.new()
	add_child(totals)
	_mode = Style.label("", 16, Style.MUTED)
	_mode.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	totals.add_child(_mode)
	_total = Style.label("", 16, Style.GOLD)
	totals.add_child(_total)
	_split = CheckButton.new()
	_split.text = "Split exports manually"
	_split.name = "ShowManualShares"
	_split.tooltip_text = "Optional: divide exports among several destinations. Each active route requires its own merchant."
	_split.toggled.connect(func(value: bool): _commit_editor_text(); _advanced = value; _rebuild_rows(); _refresh_totals())
	add_child(_split)
	_apply = Style.button("Apply Manual Shares", false, "income")
	_apply.name = "ApplyManualShares"
	_apply.pressed.connect(_apply_manual_shares)
	_apply.hide()
	add_child(_apply)
	_status = Style.label("", 17, Style.MUTED)
	_status.name = "NativeStatus"
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.hide()
	add_child(_status)


func _has_destination(id: String) -> bool:
	return _rows.any(func(row: Dictionary): return str(row.id) == id)


func _selected_record() -> Dictionary:
	for row: Dictionary in _rows:
		if str(row.id) == _selected:
			return row
	return {}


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
		var comparison := str(a.name).naturalnocasecmp_to(str(b.name))
		if comparison != 0:
			return comparison < 0 if _sort_ascending else comparison > 0
	else:
		var left := float(_shares.get(str(a.id), 0.0)) if _sort_key == "share" else View.exact(a, "forecast_player_profit") if a.has("forecast_player_profit") else -INF
		var right := float(_shares.get(str(b.id), 0.0)) if _sort_key == "share" else View.exact(b, "forecast_player_profit") if b.has("forecast_player_profit") else -INF
		if left != right:
			return left < right if _sort_ascending else left > right
	var names := str(a.name).naturalnocasecmp_to(str(b.name))
	return names < 0 if names != 0 else str(a.id) < str(b.id)


func _rebuild_rows() -> void:
	for child: Node in _list.get_children():
		_list.remove_child(child)
		child.queue_free()
	_editors.clear()
	_edited.clear()
	_row_buttons.clear()
	var ordered: Array[Dictionary] = _rows.duplicate()
	ordered.sort_custom(_row_before)
	for index in ordered.size():
		_build_row(ordered[index], index)
	if ordered.is_empty() and not _read_only:
		_list.add_child(Style.label("No eligible destinations. The source centre's legal owner controls its routes.", 17, Style.MUTED))
	if _read_only:
		var active: Array = _observed.filter(func(r: Dictionary): return r.get("active",false))
		active.sort_custom(func(a: Dictionary,b: Dictionary):
			if _sort_key=="profit":
				var amount_a := View.exact(a,"player_profit")
				var amount_b := View.exact(b,"player_profit")
				if amount_a!=amount_b: return amount_a<amount_b if _sort_ascending else amount_a>amount_b
			return _row_before(a,b))
		if active.is_empty(): _list.add_child(Style.label("No active routes this month.",17,Style.MUTED))
		for row: Dictionary in active:
			var card := Style.panel("field")
			_list.add_child(card)
			var line := HBoxContainer.new()
			card.add_child(line)
			line.add_child(Style.icon("ship",30))
			var label := Style.label(str(row.name), 18, Style.INK,true)
			label.size_flags_horizontal = SIZE_EXPAND_FILL
			line.add_child(label)
			line.add_child(Style.label("Exports  %.2f   ·   Route profit  %.2f" % [row.export,row.get("profit",0.0)],16,Style.MUTED))
			var amount := View.exact(row,"player_profit")
			var value := Style.label(View.signed_money(amount),19,View.profit_color(amount),true)
			value.custom_minimum_size.x = 130
			value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			line.add_child(value)
	for key: String in _headers:
		var base: String = {"name": "Destination", "share": "Export %", "profit": "Your profit / mo"}[key]
		_headers[key].text = base + ("  ▲" if _sort_ascending else "  ▼") if _sort_key == key else base + "  ↕"
		_headers[key].tooltip_text = "Your expected monthly share if this destination receives 100% of this source's exports. Sort using the exact, unrounded forecast." if key == "profit" else "Sort by destination" if key == "name" else "Sort by the unsaved export allocation"
	if _read_only:
		_headers["name"].text = "Active route" + ("  ▲" if _sort_ascending else "  ▼") if _sort_key == "name" else "Active route  ↕"
		_headers["profit"].tooltip_text = "Sort by your actual share of each active route before national modifiers."
	_headers["share"].visible = _advanced and not _read_only
	_update_selection()


func _build_row(record: Dictionary, index: int) -> void:
	var id := str(record.id)
	var row := Style.panel("alternate" if index % 2 == 0 else "section")
	row.name = "Route_" + id.validate_node_name()
	row.set_meta("destination_id", id)
	var trim := row.get_theme_stylebox("panel").duplicate() as StyleBox
	for side in [SIDE_TOP, SIDE_BOTTOM]: trim.set_content_margin(side, 3)
	for side in [SIDE_LEFT, SIDE_RIGHT]: trim.set_content_margin(side, 6)
	row.add_theme_stylebox_override("panel", trim)
	row.tooltip_text = View.potential_tooltip(record)
	_list.add_child(row)
	var body := HBoxContainer.new()
	body.add_theme_constant_override("separation", 8)
	row.add_child(body)
	var destination := DestinationButton.new()
	destination.text = str(record.name)
	destination.forecast = record
	var emblem: TextureRect = Style.icon("crate", 22)
	destination.icon = emblem.texture
	emblem.free()
	destination.name = "SelectDestination"
	destination.toggle_mode = true
	destination.alignment = HORIZONTAL_ALIGNMENT_LEFT
	destination.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	destination.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	destination.clip_text = true
	destination.tooltip_text = View.potential_tooltip(record)
	destination.pressed.connect(focus_destination.bind(id))
	body.add_child(destination)
	_row_buttons[id] = destination
	var state := "BLOCKED" if record.get("blocked", false) else "PAUSED · merchant limit" if record.get("merchant_limited", false) else "ACTIVE" if record.get("active", false) else "Inactive"
	if record.has("historic_freight_pct"):
		destination.text = "◆ " + destination.text
		destination.tooltip_text += "\n◆ Historical corridor in service."
	destination.text += "  · " + state
	var editor := SpinBox.new()
	editor.name = "ExportShare"
	editor.min_value = 0.0
	editor.max_value = 100.0
	editor.step = 0.01
	editor.custom_arrow_step = 1.0
	editor.suffix = "%"
	editor.alignment = HORIZONTAL_ALIGNMENT_CENTER
	editor.custom_minimum_size = Vector2(110, 40)
	editor.value = float(_shares[id])
	editor.visible = _advanced
	editor.tooltip_text = "Each nonzero active destination needs one merchant; combined shares cannot exceed 100%."
	body.add_child(editor)
	_editors[id] = editor
	editor.get_line_edit().text_changed.connect(func(_value: String): _edited[id] = true)
	editor.value_changed.connect(func(value: float): _shares[id] = value; _edited.erase(id); _refresh_totals())
	var figures := VBoxContainer.new()
	figures.custom_minimum_size.x = 190
	figures.mouse_filter = Control.MOUSE_FILTER_STOP
	figures.tooltip_text = View.potential_tooltip(record)
	body.add_child(figures)
	var potential := View.exact(record, "forecast_player_profit")
	var amount := Style.label(View.signed_money(potential) + " / mo" if record.has("forecast_player_profit") else "Forecast unavailable", 18, Style.POSITIVE if potential > 0.0 else Style.NEGATIVE if potential < 0.0 else Style.INK, true)
	amount.name = "ProfitValue"
	amount.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	amount.mouse_filter = Control.MOUSE_FILTER_IGNORE
	figures.add_child(amount)
	var road := Style.label(View.road_text(record), 14, Style.MUTED)
	road.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	road.mouse_filter = Control.MOUSE_FILTER_IGNORE
	figures.add_child(road)


func _update_selection() -> void:
	if not _built: return
	_picker.disabled = _awaiting_result or _picker.item_count == 0
	for id: String in _row_buttons:
		_row_buttons[id].set_pressed_no_signal(id == _selected)
	var record := _selected_record()
	var has_routes := _rows.any(func(row: Dictionary): return row.get("active", false) or row.get("merchant_limited", false) or float(row.get("share", 0.0)) > 0.0)
	# Native already credits released routes when forecasting a source switch.
	var available: bool = not record.get("forecast_requires_merchant", false) or record.get("merchant_available", false)
	_activate.disabled = _awaiting_result or record.is_empty() or record.get("blocked", false) or not record.get("candidate_available", false) or not available or _picker.disabled
	_activate.text = "Switch route" if has_routes else "Activate route"
	_activate.tooltip_text = "Use 100% of this source's exports for the selected destination, releasing other routes from this source." if available else "No free merchant. Stop another route or cancel a merchant task."
	if record.get("blocked", false): _activate.tooltip_text = "Blocked by war, occupation or a route blockade. No traffic can flow until the route is open."
	_stop.disabled = _awaiting_result or not has_routes or _picker.disabled
	_automatic.disabled = _awaiting_result or _picker.disabled
	_apply.disabled = _awaiting_result or _rows.is_empty() or _picker.disabled
	_split.disabled = _picker.item_count == 0
	if _picker.item_count == 0:
		_detail.tooltip_text = ""
		_detail.text = "You do not own a market centre. Acquire a centre province to manage its exports.\nYou can still earn a share of trade in your region."
		return
	var profit_color := View.profit_color(View.exact(record, "forecast_player_profit")).to_html(false)
	var road_color := View.profit_color(View.exact(record, "forecast_player_road_bonus_income")).to_html(false)
	_detail.text = "%s → %s\n%s" % [_market_name.replace("[", "[lb]"), str(record.get("name", "Choose a destination")).replace("[", "[lb]"), "Your expected share [color=#%s]%s[/color] gold/month · road extra [color=#%s]%s[/color] included" % [profit_color, View.signed_money(View.exact(record, "forecast_player_profit")), road_color, View.signed_money(View.exact(record, "forecast_player_road_bonus_income"))] if record.has("forecast_player_profit") else "Live forecast unavailable — refresh to request it."]
	_detail.tooltip_text = View.potential_tooltip(record)
	_detail.text += "\n" + ("Blocked: war, occupation or a route blockade prevents traffic." if record.get("blocked", false) else "Paused: merchant capacity limit. Free a merchant or switch to one route." if record.get("merchant_limited", false) else "100% of this source only · before country tax, budget and estate modifiers")


func _commit_editor_text() -> void:
	for id: String in _editors:
		var editor: SpinBox = _editors[id]
		if _edited.has(id):
			var field := editor.get_line_edit()
			var numeric := field.text.replace(",", ".").strip_edges().trim_suffix("%").strip_edges()
			editor.apply()
			# SpinBox's expression parser does not accept every locale/suffix form.
			if numeric.is_valid_float(): editor.value = numeric.to_float()
			_shares[id] = editor.value
	_edited.clear()
	_refresh_totals()


func _allocation_total() -> float:
	var total := 0.0
	for value in _shares.values(): total += float(value)
	return total


func _save_draft() -> void:
	if _shares != _saved_shares: _drafts[_source] = _shares.duplicate()
	else: _drafts.erase(_source)


func _refresh_totals() -> void:
	if not _built: return
	var changed := _shares != _saved_shares
	_total.text = "Draft total: %.2f%%" % _allocation_total() if _advanced else ""
	_total.add_theme_color_override("font_color", Style.NEGATIVE if _allocation_total() > MAX_ALLOCATION else Style.GOLD)
	_mode.text = ("Unsaved split preserved · " if changed else "") + ("Manual routes" if _manual else "Automatic routes")
	_apply.visible = _advanced and not _read_only


func _submit(shares: Dictionary) -> void:
	if _awaiting_result: return
	_awaiting_result = true
	_update_selection()
	manual_requested.emit(shares.duplicate())


func _activate_destination() -> void:
	if _activate.disabled or _selected.is_empty(): return
	_submit({_selected: 100.0})


func _apply_manual_shares() -> void:
	_commit_editor_text()
	if _allocation_total() > MAX_ALLOCATION:
		show_result("Export shares can total at most 100%.", false)
		return
	_submit(_shares)


func _use_automatic_routes() -> void:
	if _awaiting_result: return
	_awaiting_result = true
	_update_selection()
	automatic_requested.emit()
