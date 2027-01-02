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
var _amounts: Dictionary = {}
var _budget_lines: Dictionary = {}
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
var _income_card: IncomeCard
var _tariff: Label
var _merchant_label: Label
var _rights_label: Label


# A single hover target for the icon, heading and amount. Keep the plain text
# available to accessibility tools, and only create the table while it is open.
class IncomeCard extends PanelContainer:
	const TITLE := "Korean counties · Gold per month"
	const SCOPE := "Owned includes occupied provinces, which stop producing.\nUpkeep covers buildings, households and roads.\nTrade, tariffs and national modifiers are excluded."
	var badge: Label
	var _rows: Array[PackedStringArray] = []
	var _notes := ""
	var _open_tip: VBoxContainer

	func _row(area: String, data: Dictionary) -> PackedStringArray:
		return PackedStringArray([area, str(int(data.count)), str(int(data.occupied)),
			"%.2f" % data.gross, "%.2f" % data.upkeep, View.signed_money(snappedf(data.net, .01))])

	func set_counties(counties: Dictionary, notes: String) -> void:
		if counties.is_empty() and _rows.is_empty():
			return
		var rows: Array[PackedStringArray] = []
		if not counties.is_empty():
			rows.append(PackedStringArray(["County", "Owned", "Occupied", "Production", "Upkeep", "Net"]))
			var total := {"count": 0, "occupied": 0, "gross": 0., "upkeep": 0., "net": 0.}
			var areas := counties.keys()
			areas.sort()
			for area: String in areas:
				var entry: Dictionary = counties[area]
				rows.append(_row(area, entry))
				for key: String in total:
					total[key] += entry[key]
			rows.append(_row("Total", total))
		if rows == _rows and notes == _notes:
			return
		_rows = rows
		_notes = notes
		badge.visible = not rows.is_empty()
		mouse_default_cursor_shape = CURSOR_HELP if badge.visible else CURSOR_ARROW
		var lines := PackedStringArray()
		if badge.visible:
			lines.append(TITLE)
			for row in rows:
				lines.append("  ·  ".join(row))
			lines.append(SCOPE)
			lines.append(notes)
		tooltip_text = "\n".join(lines)
		if is_instance_valid(_open_tip) and _open_tip.is_inside_tree():
			_fill_tip()

	func _make_custom_tooltip(_text: String) -> Object:
		if _rows.is_empty():
			return null
		var panel := Style.panel("section")
		panel.name = "CountyAccounts"
		_open_tip = VBoxContainer.new()
		_open_tip.add_theme_constant_override("separation", 6)
		panel.add_child(_open_tip)
		_fill_tip()
		return preload("res://ui/tooltip_numbers.gd").panel(panel)

	func _fill_tip() -> void:
		for child in _open_tip.get_children():
			_open_tip.remove_child(child)
			child.queue_free()
		if not _rows.is_empty():
			_open_tip.add_child(Style.label(TITLE, 19, Color.WHITE, true))
			var grid := GridContainer.new()
			grid.columns = _rows[0].size()
			grid.add_theme_constant_override("h_separation", 15)
			grid.add_theme_constant_override("v_separation", 3)
			_open_tip.add_child(grid)
			for i in _rows.size():
				var bold := i == 0 or i == _rows.size() - 1
				for j in grid.columns:
					var cell := Style.label(_rows[i][j], 16, Color.WHITE, bold)
					if j > 0:
						cell.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
					grid.add_child(cell)
			_open_tip.add_child(HSeparator.new())
			_open_tip.add_child(Style.label(SCOPE, 15, Color.WHITE))
			_open_tip.add_child(HSeparator.new())
		_open_tip.add_child(Style.label(_notes, 15, Color.WHITE))


func setup(finance: Dictionary, budget: Dictionary, rows: Array[Dictionary], markets: Array[Dictionary], selected_market: String = "", merchant: Dictionary = {}) -> void:
	set_meta("tax_cap",finance.get("revolt_tax_cap",100))
	_building = true
	if is_instance_valid(_debounce):
		_debounce.stop()
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	_totals.clear()
	_sliders.clear()
	_percentages.clear()
	_amounts.clear()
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
	if not japanese_combat: _build_routes(markets, selected_market)
	if not japanese_combat: _update_merchant(merchant)
	update_totals(finance)
	_building = false


func update_routes(rows: Array[Dictionary], markets: Array[Dictionary], merchant: Dictionary) -> void:
	# Never rebuild budget controls during a live ledger refresh.
	_rows.assign(rows)
	if not is_instance_valid(_picker):return
	var selected := str(_picker.get_item_metadata(_picker.selected)) if not _picker.disabled and _picker.selected >= 0 else ""
	_fill_markets(markets, selected)
	_update_merchant(merchant)
	_populate_routes()


func _update_merchant(summary: Dictionary) -> void:
	if not is_instance_valid(_merchant_label):return
	_merchant_label.text = View.merchant_text(summary)
	_merchant_label.tooltip_text = View.merchant_tooltip(summary)


func update_totals(finance: Dictionary) -> void:
	# Updating the asynchronous ledger must not rebuild the table or reset sliders.
	_budget_lines = finance.get("budget_lines", {})
	for kind: String in _amounts:
		var entry: Dictionary = _budget_lines.get(kind, {})
		var amount: Label = _amounts[kind]
		amount.text = ("+" if kind == "taxation" else "-") + "%.2f / mo" % float(entry.get("amount", 0.0))
		if kind == "development": amount.text = "0.00 / mo"
		var tip := "Current ledger: %s gold per month.\n" % amount.text.replace(" / mo", "")
		if kind in ["cultural", "diplomatic"]: tip += "Owned province count: %d. Inflation: %.2f%%.\n" % [int(finance.get("budget_provinces", 1)), float(finance.get("inflation", 0))]
		if kind == "army_maintenance": tip += "Research-adjusted regiment upkeep: %.2f\nFunding: %.2fx; laws/Values: %.2fx; advisors: %.2fx\nInflation: %.2f%%\n" % [entry.get("regiment_upkeep", 0), entry.get("funding_multiplier", 1), entry.get("law_multiplier", 1), entry.get("advisor_multiplier", 1), finance.get("inflation", 0)]
		if kind == "army_maintenance" and float(entry.get("shogun_multiplier",1))<1: tip += "Shogun: army maintenance -15% (0.85x).\n"
		if kind == "taxation": tip += "Revenue after national modifiers and %.2f estate diversion; excludes incoming Shogunal tariffs.\n" % entry.get("estate_diversion", 0)
		amount.tooltip_text = _wrap_budget_tip(tip + _budget_tooltip(kind, float((_sliders[kind] as HSlider).value)) + "\nAmounts update after the funding change is committed. Individual lines are rounded to cents; other expenses remain in total upkeep.")
	if _totals.is_empty():
		return
	var income := float(finance.get("income", finance.get("gross", 0.0)))
	var upkeep := float(finance.get("upkeep", finance.get("cost", 0.0)))
	var net := float(finance.get("net", income - upkeep))
	var income_label := _totals["income"] as Label
	income_label.text = "%.2f" % income
	var notes := "After estate embellishment: %.2f diverted to estate wealth this month." % float(finance.get("estate_diversion", 0.0))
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
		notes += "\nLocal road trade before national modifiers: +%.2f gold/month." % finance.get("road_local_trade",0.)
	var counties: Dictionary = finance.get("counties", {})
	_income_card.set_counties(counties, notes)
	income_label.tooltip_text = notes
	income_label.mouse_filter = MOUSE_FILTER_STOP if japanese_combat and counties.is_empty() else MOUSE_FILTER_IGNORE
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
	var panel: PanelContainer
	if key == "income":
		_income_card = IncomeCard.new()
		_income_card.add_theme_stylebox_override("panel", Style._plate("card"))
		panel = _income_card
	else:
		panel = Style.panel("card")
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
	if key == "income":
		content.mouse_filter = MOUSE_FILTER_IGNORE
		numbers.mouse_filter = MOUSE_FILTER_IGNORE
		var info := Style.label("i", 14, Style.GOLD, true)
		info.name = "CountyInfo"
		info.visible = false
		info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		info.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		info.size = Vector2(18, 18)
		info.position = Vector2(29, -5)
		info.add_theme_stylebox_override("normal", Style._rail(Style.NAVY, Style.GOLD, 0))
		symbol_icon.add_child(info)
		_income_card.badge = info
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
		title.custom_minimum_size.x = 204
		title.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		line.add_child(title)
		var slider := HSlider.new()
		slider.name = "BudgetSlider"
		slider.min_value = 0
		slider.max_value = minf(100,float(get_meta("tax_cap",100))) if kind=="taxation" else 100
		slider.step = 1
		slider.custom_minimum_size = Vector2(120, 30)
		slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		slider.focus_mode = Control.FOCUS_ALL
		slider.tooltip_text = _wrap_budget_tip(_budget_tooltip(kind, float(budget.get(kind, spec["default"]))))
		slider.set_value_no_signal(clampi(int(budget.get(kind, spec["default"])), 0, 100))
		line.add_child(slider)
		var value_frame: PanelContainer = Style.panel("field")
		value_frame.custom_minimum_size.x = 76
		value_frame.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		line.add_child(value_frame)
		var percentage: Label = Style.label("%d%%" % int(slider.value), 20, Style.INK, true)
		percentage.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		value_frame.add_child(percentage)
		var amount := Style.label("0.00 / mo", 16, Style.INK)
		amount.name = "MonthlyAmount"
		amount.custom_minimum_size.x = 135
		amount.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		amount.mouse_filter = Control.MOUSE_FILTER_STOP
		line.add_child(amount)
		_amounts[kind] = amount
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
	if not is_instance_valid(_tree):return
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


func _wrap_budget_tip(text: String) -> String:
	var lines: PackedStringArray=[]
	for paragraph: String in text.split("\n"):
		var line := ""
		for word: String in paragraph.split(" "):
			if line.length() + word.length() > 96:
				lines.append(line);line=""
			line += (" " if not line.is_empty() else "") + word
		lines.append(line)
	return "\n".join(lines)


func _budget_tooltip(kind: String, value: float) -> String:
	var heading := "%s: %d%%\n" % [kind.replace("_", " ").capitalize(), roundi(value)]
	match kind:
		"army_maintenance":
			var tip := heading + "Monthly cost: regiment upkeep (unit type and surviving men), multiplied by (0.25 + funding / 100). At this setting: %.2fx base upkeep. Research, Values/laws, advisors and inflation also modify this cost. Buildings, roads and loan interest are separate expenses." % (0.25 + value / 100.0)
			if japanese_combat:
				tip += "\nMorale resistance in battle: %.1f%% before tradition and research. Higher resistance reduces morale loss; 75%% funding gives 100%% resistance." % (70.0 + 0.4 * value)
			return tip
		"cultural":
			return heading + "Monthly cost before inflation: funding percentage x owned province count / 250 (minimum count 1). Funds cultural and religious integration and local unrest reduction; also supports clergy loyalty. This is separate from Diplomatic spending."
		"diplomatic":
			return heading + "Monthly cost before inflation: funding percentage x owned province count / 250 (minimum count 1). This diplomatic allocation is charged separately from Cultural spending. Agent assignments, treaties and diplomatic actions may have their own costs."
		"development":
			return heading + "No direct monthly gold charge in the current budget calculation. Controls development progress: base monthly progress = 0.018 + funding x 0.00055, then modified by the local development focus. Building construction and upkeep are paid separately."
		"taxation":
			return heading + "Revenue setting, not a spending cost. Production and positive trade revenue, including domestic tax research, are multiplied by (0.55 + taxation / 100): %.2fx here. Government, stability, Values/laws, advisors and estate diversion then apply. Taxation above 50%% lowers commoner/burgher loyalty and increases unrest." % (0.55 + value / 100.0)
	return heading


func _on_budget_changed(kind: String, value: float) -> void:
	if _building:
		return
	var amount := clampi(int(round(value)), 0, 100)
	(_percentages[kind] as Label).text = "%d%%" % amount
	(_sliders[kind] as HSlider).tooltip_text = _wrap_budget_tip(_budget_tooltip(kind, value))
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
