extends VBoxContainer
## Finance content only. Main supplies the window, title bar and Close button.
## Native requests are emitted only after a drag or a debounced keyboard edit.

signal budget_requested(kind: String, value: int)
signal routes_requested(market_id: String, destination_id: String)
signal refresh_requested

const Style = preload("res://ui/economy_style.gd")
const View = preload("res://ui/trade_route_view.gd")
const COMMIT_DELAY := 0.24
const BUDGET_ROWS: Array[Dictionary] = [
	{"kind": "army_maintenance", "name": "Army Maintenance", "icon": "army", "default": 75},
	{"kind": "cultural", "name": "Cultural", "icon": "culture", "default": 25},
	{"kind": "development", "name": "Development", "icon": "development", "default": 50},
	{"kind": "diplomatic", "name": "Diplomatic", "icon": "diplomacy", "default": 25},
	{"kind": "taxation", "name": "Taxation", "icon": "tax", "default": 50},
]

var japanese_combat := false
var _totals: Dictionary = {}
var _sliders: Dictionary = {}
var _percentages: Dictionary = {}
var _committed: Dictionary = {}
var _pending: Dictionary = {}
var _dragging: Dictionary = {}
var _debounce: Timer
var _tree: Tree
var _picker: OptionButton
var _edit_button: Button
var _route_icon: Texture2D
var _rows: Array[Dictionary] = []
var _market_indices: Dictionary = {}
var _sort_column := 0
var _sort_descending := false
var _building := false
var _tariff: Label
var _merchant_label: Label
var _rights_label: Label


func setup(finance: Dictionary, budget: Dictionary, rows: Array[Dictionary], markets: Array[Dictionary], selected_market: String = "", merchant: Dictionary = {}) -> void:
	_building = true
	if is_instance_valid(_debounce):
		_debounce.stop()
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	_totals.clear()
	_sliders.clear()
	_percentages.clear()
	_committed.clear()
	_pending.clear()
	_dragging.clear()
	_rows.clear()
	_market_indices.clear()
	for row: Dictionary in rows:
		_rows.append(row.duplicate(true))
	theme = Style.make_theme()
	custom_minimum_size.x = 660
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 8)
	_debounce = Timer.new()
	_debounce.name = "BudgetCommitDebounce"
	_debounce.one_shot = true
	_debounce.wait_time = COMMIT_DELAY
	_debounce.process_mode = Node.PROCESS_MODE_ALWAYS
	_debounce.timeout.connect(_commit_pending)
	add_child(_debounce)
	_build_summary()
	if japanese_combat:
		_tariff = Style.label("", 16, Style.GOLD)
		_tariff.name = "ShogunalTariff"
		_tariff.mouse_filter = MOUSE_FILTER_STOP
		_tariff.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		add_child(_tariff)
	_build_budgets(budget)
	_build_routes(markets, selected_market)
	_update_merchant(merchant)
	update_totals(finance)
	_building = false


func update_routes(rows: Array[Dictionary], markets: Array[Dictionary], merchant: Dictionary) -> void:
	# Never rebuild budget controls during a live ledger refresh.
	_rows.assign(rows)
	var selected := str(_picker.get_item_metadata(_picker.selected)) if not _picker.disabled and _picker.selected >= 0 else ""
	_fill_markets(markets, selected)
	_update_merchant(merchant)
	_populate_routes()


func _update_merchant(summary: Dictionary) -> void:
	_merchant_label.text = View.merchant_text(summary)
	_merchant_label.tooltip_text = View.merchant_tooltip(summary)


func update_totals(finance: Dictionary) -> void:
	# Updating the asynchronous ledger must not rebuild the table or reset sliders.
	if _totals.is_empty():
		return
	var income := float(finance.get("income", finance.get("gross", 0.0)))
	var upkeep := float(finance.get("upkeep", finance.get("cost", 0.0)))
	var net := float(finance.get("net", income - upkeep))
	(_totals["income"] as Label).text = "%.2f" % income
	(_totals["income"] as Label).tooltip_text = "After estate embellishment: %.2f diverted to estate wealth this month." % float(finance.get("estate_diversion", 0.0))
	(_totals["upkeep"] as Label).text = "%.2f" % upkeep
	if japanese_combat:
		_tariff.visible = finance.has("shogun_tag")
		if _tariff.visible:
			var revenue := float(finance.shogun_tariff)
			var receives := int(finance.shogun_force_bonus)>0
			var source := "%d contributing clans" % finance.shogun_payers if receives else "paid to Kyoto"
			_tariff.text = "Shogunal tariff  ·  %d%%  ·  %s  ·  %+.2f gold / month" % [finance.shogun_tariff_pct,source,revenue]
			_tariff.add_theme_color_override("font_color",Style.POSITIVE if receives else Style.NEGATIVE)
			_tariff.tooltip_text = "Each other clan pays %d%% of production and positive trade income before tax and budget adjustments. The legal owner of Kyoto receives the total." % finance.shogun_tariff_pct
			_tariff.tooltip_text += "\nIncluded in income. The shogun also gains +%d army capacity." % finance.shogun_force_bonus if receives else "\nIncluded in upkeep."
		(_totals["upkeep"] as Label).tooltip_text="Includes %.2f gold per month for improved roads." % finance.get("road_upkeep",0.)
		(_totals["income"] as Label).tooltip_text+="\nLocal road trade before national modifiers: +%.2f gold/month." % finance.get("road_local_trade",0.)
	var net_label := _totals["net"] as Label
	net_label.text = "%.2f" % net
	net_label.add_theme_color_override("font_color", Style.POSITIVE if net >= 0.0 else Style.NEGATIVE)


func flush_pending_budget_changes() -> void:
	# Main calls this before closing Finance or opening its Trade window.
	if is_instance_valid(_debounce):
		_debounce.stop()
	for spec: Dictionary in BUDGET_ROWS:
		var kind := str(spec.kind)
		if _sliders.has(kind):
			_pending[kind] = int((_sliders[kind] as HSlider).value)
	_commit_pending(true)


func _build_summary() -> void:
	var cards := HBoxContainer.new()
	cards.name = "MonthlySummary"
	cards.add_theme_constant_override("separation", 12)
	add_child(cards)
	_add_card(cards, "income", "Monthly Income", "income", Style.INK)
	_add_card(cards, "upkeep", "Upkeep", "army", Style.NEGATIVE)
	_add_card(cards, "net", "Net", "scale", Style.POSITIVE)


func _add_card(parent: HBoxContainer, key: String, title: String, symbol: String, color: Color) -> void:
	var panel: PanelContainer = Style.panel("card")
	panel.name = key.capitalize() + "Card"
	panel.custom_minimum_size.y = 78
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.size_flags_stretch_ratio = 1.12 if key == "income" else 1.0
	parent.add_child(panel)
	var content := HBoxContainer.new()
	content.add_theme_constant_override("separation", 18)
	content.alignment = BoxContainer.ALIGNMENT_CENTER
	panel.add_child(content)
	var symbol_icon: TextureRect = Style.icon(symbol, 42)
	symbol_icon.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	content.add_child(symbol_icon)
	var numbers := VBoxContainer.new()
	numbers.add_theme_constant_override("separation", 0)
	numbers.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	content.add_child(numbers)
	numbers.add_child(Style.label(title, 20, Style.INK, true))
	var amount: Label = Style.label("0.00", 28, color, true)
	amount.name = "Amount"
	if japanese_combat:
		amount.mouse_filter = Control.MOUSE_FILTER_STOP
	numbers.add_child(amount)
	_totals[key] = amount


func _section(title: String, symbol: String = "") -> VBoxContainer:
	var panel: PanelContainer = Style.panel("section")
	panel.name = title.replace(" ", "") + "Section"
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_child(panel)
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 3)
	panel.add_child(content)
	var heading: PanelContainer = Style.panel("header")
	heading.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	heading.custom_minimum_size.x = 315
	content.add_child(heading)
	var heading_row := HBoxContainer.new()
	heading_row.add_theme_constant_override("separation", 12)
	heading.add_child(heading_row)
	if not symbol.is_empty():
		heading_row.add_child(Style.icon(symbol, 24))
	heading_row.add_child(Style.label(title, 20, Style.INK, true))
	return content


func _build_budgets(budget: Dictionary) -> void:
	var section := _section("Budget Allocation")
	var list := VBoxContainer.new()
	list.name = "BudgetSliders"
	list.add_theme_constant_override("separation", 1)
	section.add_child(list)
	for index in BUDGET_ROWS.size():
		var spec: Dictionary = BUDGET_ROWS[index]
		var kind := str(spec.kind)
		var line := HBoxContainer.new()
		line.name = kind
		line.custom_minimum_size.y = 36
		line.add_theme_constant_override("separation", 12)
		list.add_child(line)
		var icon_frame: PanelContainer = Style.panel("field")
		icon_frame.custom_minimum_size = Vector2(38, 36)
		icon_frame.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		icon_frame.add_child(Style.icon(str(spec.icon), 24))
		line.add_child(icon_frame)
		var title: Label = Style.label(str(spec.name), 20, Style.INK, true)
		title.custom_minimum_size.x = 224
		title.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		line.add_child(title)
		var slider := HSlider.new()
		slider.name = "BudgetSlider"
		slider.min_value = 0
		slider.max_value = 100
		slider.step = 1
		slider.custom_minimum_size = Vector2(120, 30)
		slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		slider.focus_mode = Control.FOCUS_ALL
		slider.tooltip_text = "%s: use the slider or arrow keys." % spec.name
		slider.set_value_no_signal(clampi(int(budget.get(kind, spec["default"])), 0, 100))
		if japanese_combat and kind == "army_maintenance":
			_update_maintenance_tip(slider,slider.value)
		line.add_child(slider)
		var value_frame: PanelContainer = Style.panel("field")
		value_frame.custom_minimum_size.x = 76
		value_frame.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		line.add_child(value_frame)
		var percentage: Label = Style.label("%d%%" % int(slider.value), 20, Style.INK, true)
		percentage.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		value_frame.add_child(percentage)
		_sliders[kind] = slider
		_percentages[kind] = percentage
		_committed[kind] = int(slider.value)
		slider.value_changed.connect(func(value: float): _on_budget_changed(kind, value))
		slider.drag_started.connect(func(): _dragging[kind] = true)
		slider.drag_ended.connect(func(_changed: bool):
			_dragging.erase(kind)
			_commit_budget(kind))
		slider.focus_exited.connect(func():
			if not _dragging.has(kind):
				_commit_budget(kind))


func _texture(symbol: String, px: int) -> Texture2D:
	var node: TextureRect = Style.icon(symbol, px)
	var texture: Texture2D = node.texture
	node.free()
	return texture


func _build_routes(markets: Array[Dictionary], selected_market: String) -> void:
	var section := _section("Trade Routes", "ship")
	section.size_flags_vertical = Control.SIZE_EXPAND_FILL
	(section.get_parent() as PanelContainer).size_flags_vertical = Control.SIZE_EXPAND_FILL
	var pool_row := HBoxContainer.new()
	section.add_child(pool_row)
	_merchant_label = Style.label("", 17, Style.GOLD)
	_merchant_label.name = "MerchantPool"
	_merchant_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	pool_row.add_child(_merchant_label)
	var refresh := Style.button("Refresh")
	refresh.name = "RefreshFinance"
	refresh.tooltip_text = "Refresh live income, routes and merchant capacity without resetting budget edits."
	refresh.pressed.connect(func(): refresh_requested.emit())
	pool_row.add_child(refresh)
	_tree = Tree.new()
	_tree.name = "TradeLedger"
	_tree.columns = 3
	_tree.hide_root = true
	_tree.column_titles_visible = true
	_tree.select_mode = Tree.SELECT_ROW
	_tree.custom_minimum_size.y = 172
	_tree.add_theme_constant_override("v_separation", 3)
	_tree.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_tree.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_tree.set_column_expand(0, true)
	_tree.set_column_custom_minimum_width(0, 260)
	for column in [1, 2]:
		_tree.set_column_expand(column, false)
		_tree.set_column_custom_minimum_width(column, 145)
		_tree.set_column_title_alignment(column, HORIZONTAL_ALIGNMENT_CENTER)
	_tree.column_title_clicked.connect(_sort_routes)
	_tree.item_activated.connect(_edit_selected_route)
	_tree.item_selected.connect(_select_route_source)
	section.add_child(_tree)
	_route_icon = _texture("crate", 20)
	var footer := HBoxContainer.new()
	footer.name = "TradeActions"
	footer.add_theme_constant_override("separation", 24)
	section.add_child(footer)
	_picker = OptionButton.new()
	_picker.name = "OwnedMarket"
	_picker.custom_minimum_size.y = 48
	_picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_picker.add_theme_font_size_override("font_size", 20)
	_picker.add_theme_constant_override("icon_max_width", 28)
	_picker.tooltip_text = "Choose an owned source market centre. Its legal owner controls its routes."
	footer.add_child(_picker)
	_edit_button = Style.button("Edit Trade Routes", true, "ship")
	_edit_button.name = "EditTradeRoutes"
	_edit_button.custom_minimum_size.y = 48
	_edit_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_edit_button.pressed.connect(_open_trade_routes)
	footer.add_child(_edit_button)
	_rights_label = Style.label("", 16, Style.MUTED)
	_rights_label.name = "RouteOwnershipReason"
	_rights_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	section.add_child(_rights_label)
	_fill_markets(markets, selected_market)
	_populate_routes()


func _fill_markets(markets: Array[Dictionary], selected_market: String) -> void:
	_market_indices.clear()
	_picker.clear()
	var market_icon := _texture("market", 26)
	var selected := 0
	for market: Dictionary in markets:
		var market_id := str(market.get("id", ""))
		_picker.add_icon_item(market_icon, str(market.get("name", market_id)))
		var index := _picker.item_count - 1
		_picker.set_item_metadata(index, market_id)
		_market_indices[market_id] = index
		if market_id == selected_market: selected = index
	_picker.disabled = markets.is_empty()
	if markets.is_empty(): _picker.add_item("No owned source market centre")
	else: _picker.select(selected)
	_edit_button.disabled = markets.is_empty()
	_edit_button.tooltip_text = "Choose a destination, activate or switch this source's route, or restore automatic routing." if not markets.is_empty() else "Only the source market centre's legal owner can change its routes."
	_rights_label.text = "Only the source centre's legal owner controls its routes. You currently own no source centre." if markets.is_empty() else "Select a route or source, then Edit Trade Routes. One active route uses one merchant."


func _populate_routes() -> void:
	var selected_id := ""
	if _tree.get_selected() != null:
		selected_id = str(_tree.get_selected().get_metadata(0))
	_rows.sort_custom(_route_less)
	_tree.clear()
	var root := _tree.create_item()
	var headings: Array[String] = ["Current route", "Exports", "Your profit / mo"]
	for column in headings.size():
		var arrow := "  ▾" if _sort_descending else "  ▴"
		_tree.set_column_title(column, headings[column] + (arrow if column == _sort_column else "  ↕"))
	for index in _rows.size():
		var row: Dictionary = _rows[index]
		var item := _tree.create_item(root)
		var id := str(row.get("id", ""))
		item.set_metadata(0, id)
		item.set_metadata(1, row)
		item.set_text(0, str(row.get("name", id)))
		var tip := View.actual_tooltip(row) + ("\nDouble-click to edit this source's routes." if _market_indices.has(row.get("source")) else "\nThis source is controlled by another country's legal owner.")
		for column in 3: item.set_tooltip_text(column, tip)
		item.set_icon(0, _route_icon)
		item.set_icon_max_width(0, 22)
		item.set_text(1, "%.2f" % float(row.get("export", 0.0)))
		var profit := View.exact(row, "player_profit")
		item.set_text(2, View.signed_money(profit))
		if row.get("merchant_limited", false): item.set_text(0, str(row.get("name", id)) + " · paused: merchant limit")
		item.set_custom_color(2, Style.POSITIVE if profit > 0.0 else Style.NEGATIVE if profit < 0.0 else Style.INK)
		item.set_text_alignment(1, HORIZONTAL_ALIGNMENT_CENTER)
		item.set_text_alignment(2, HORIZONTAL_ALIGNMENT_CENTER)
		item.set_custom_minimum_height(26)
		if index % 2 == 0:
			for column in 3:
				item.set_custom_bg_color(column, Color("#30383b"))
		if id == selected_id and not selected_id.is_empty():
			item.select(0)
	if _rows.is_empty():
		var empty := _tree.create_item(root)
		empty.set_text(0, "No trade routes available.")
		empty.set_custom_color(0, Style.MUTED)
		for column in 3:
			empty.set_selectable(column, false)


func _route_less(a: Dictionary, b: Dictionary) -> bool:
	var a_name := str(a.get("name", a.get("id", "")))
	var b_name := str(b.get("name", b.get("id", "")))
	if _sort_column == 0:
		var comparison := a_name.naturalnocasecmp_to(b_name)
		if comparison != 0:
			return comparison > 0 if _sort_descending else comparison < 0
	else:
		var key := "export" if _sort_column == 1 else "player_profit"
		var a_value := View.exact(a, key)
		var b_value := View.exact(b, key)
		if a_value != b_value:
			return a_value > b_value if _sort_descending else a_value < b_value
	var tie := a_name.naturalnocasecmp_to(b_name)
	return tie < 0 if tie != 0 else str(a.get("id", "")) < str(b.get("id", ""))


func _sort_routes(column: int, mouse_button: int) -> void:
	if mouse_button != MOUSE_BUTTON_LEFT:
		return
	if column == _sort_column:
		_sort_descending = not _sort_descending
	else:
		_sort_column = column
		_sort_descending = column != 0
	_populate_routes()


func _update_maintenance_tip(slider: HSlider, value: float) -> void:
	slider.tooltip_text = "Army maintenance at %d%%\nMorale resistance in battle: %.1f%% before tradition%s.\nHigher resistance reduces morale loss. 75%% maintenance gives 100%% resistance." % [roundi(value),70.0+0.4*value," and research" if japanese_combat else ""]


func _on_budget_changed(kind: String, value: float) -> void:
	if _building:
		return
	var amount := clampi(int(round(value)), 0, 100)
	(_percentages[kind] as Label).text = "%d%%" % amount
	if japanese_combat and kind == "army_maintenance":
		_update_maintenance_tip(_sliders[kind],value)
	_pending[kind] = amount
	if not _dragging.has(kind):
		_debounce.start()


func _commit_budget(kind: String, force: bool = false) -> void:
	if _building or not _pending.has(kind) or (not force and _dragging.has(kind)):
		return
	var amount := int(_pending[kind])
	_pending.erase(kind)
	if int(_committed.get(kind, amount)) == amount:
		return
	_committed[kind] = amount
	budget_requested.emit(kind, amount)


func _commit_pending(force: bool = false) -> void:
	for spec: Dictionary in BUDGET_ROWS:
		_commit_budget(str(spec.kind), force)


func _edit_selected_route() -> void:
	var item := _tree.get_selected()
	if item == null or not item.get_metadata(1) is Dictionary:
		return
	var route: Dictionary = item.get_metadata(1)
	var market_id := str(route.get("source", ""))
	if not _market_indices.has(market_id):
		return
	_picker.select(int(_market_indices[market_id]))
	_open_trade_routes(str(route.get("target", "")))


func _select_route_source() -> void:
	var item := _tree.get_selected()
	if item == null or not item.get_metadata(1) is Dictionary: return
	var route: Dictionary = item.get_metadata(1)
	var source := str(route.get("source", ""))
	if _market_indices.has(source): _picker.select(int(_market_indices[source]))


func _open_trade_routes(destination_id: String = "") -> void:
	if _picker.disabled or _picker.selected < 0:
		return
	flush_pending_budget_changes()
	var item := _tree.get_selected()
	if destination_id.is_empty() and item != null and item.get_metadata(1) is Dictionary:
		var route: Dictionary = item.get_metadata(1)
		if str(route.get("source", "")) == str(_picker.get_item_metadata(_picker.selected)):
			destination_id = str(route.get("target", ""))
	routes_requested.emit(str(_picker.get_item_metadata(_picker.selected)), destination_id)


func _exit_tree() -> void:
	if is_instance_valid(_debounce):
		_debounce.stop()
