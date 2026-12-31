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
var _ledger: Dictionary
var _reforms: VBoxContainer
var _district: VBoxContainer
var _tag := ""
var _balances := {}
var _summary: Label
var _term: Label
var _order_buttons: Array[Button] = []
var _pool: Dictionary
var _review: Button
var _reserve_rows := {}
var _requests := {}
var _reserve_status: Label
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
	_ledger = mandate.get("provincial_book", {})
	_pool = mandate.get("reserves", {})
	_review = app._button(stage,"Imperial reserves  ›",_open_reserves,false)
	_review.name = "ReviewImperialReserves"
	_review.position = Vector2(1027,38)
	_review.size = Vector2(243,44)
	_review.visible = not _pool.is_empty()
	_review.tooltip_text = "Compare resources under direct control with the empire's total. Review the annual call."
	_reforms = reforms
	reforms.refreshed.connect(_on_ledger)
	_district = VBoxContainer.new()
	_district.name = "CouncilDetail"
	_district.add_theme_constant_override("separation", 9)
	_district.hide()
	center.add_child(_district)
	var subjects := column(columns, "Imperial jurisdictions" if not _ledger.get("districts",{}).is_empty() else "Tributaries", "TributaryColumn", .32)
	search = LineEdit.new()
	search.name = "SearchTributaries"
	search.placeholder_text = "Find a seat or office"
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
		var office: Dictionary = _ledger.get("districts",{}).get(tag,{})
		var desire: Dictionary = office.liberty if not office.is_empty() else Native.invoke("diplomacy", {"country": tag}).get("liberty_desire", {})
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
		row.set_meta("search", (button.text + " " + str(office.get("title","Tributary"))).to_lower())
		if not office.is_empty():
			var inspect: Button = app._button(line, "Council ›", _open_district.bind(tag), false)
			inspect.name = "Council_" + tag
			inspect.add_theme_font_size_override("font_size", 17)
			inspect.tooltip_text = str(office.title) + " · Review local powers and annual orders"
		var percent := text(line, "%.1f%%" % value, 21)
		percent.autowrap_mode = TextServer.AUTOWRAP_OFF
		percent.custom_minimum_size.x = 82
		percent.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		percent.add_theme_color_override("font_color", Color("#ef897a") if value > 50. else Style.GOLD)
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
		if not office.is_empty():
			_balances[tag] = [row,percent,bar]
			_update_pressure(tag,office)
	_sort_rows(false)
	app.get_window().size_changed.connect(fit_window)
	fit_window()
func _update_pressure(tag: String, entry: Dictionary) -> void:
	var refs: Array = _balances[tag]
	var value := float(entry.liberty.value)
	refs[0].set_meta("liberty",value)
	refs[1].text = "%.1f%%" % value
	refs[1].add_theme_color_override("font_color",Color("#ef897a") if value > 50. else Style.GOLD)
	refs[2].value = value
	refs[2].get_theme_stylebox("fill").bg_color = Color("#b44b40") if value>50 else Color("#c49436")
	var lines := PackedStringArray(["%s · %.1f%% Liberty Desire" % [entry.title,value]])
	for source: String in entry.liberty.breakdown:
		lines.append("%s   %+.1f" % [source,entry.liberty.breakdown[source]])
	lines.append("Above 50% the seat withholds dues and keeps its troops at home.")
	refs[1].tooltip_text = "\n".join(lines)

func _on_ledger(data: Dictionary) -> void:
	_ledger = data.get("provincial_book", {})
	_pool = data.get("reserves",{})
	for tag: String in _balances:
		var entry: Dictionary = _ledger.get("districts",{}).get(tag,{})
		if not entry.is_empty(): _update_pressure(tag,entry)
		else: _balances[tag][0].hide()
	_update_district()

func _close_district() -> void:
	_tag = ""
	_district.hide()
	_reforms.show()

func _clear_detail() -> void:
	_reforms.hide()
	for child in _district.get_children():
		_district.remove_child(child)
		child.queue_free()
	_order_buttons.clear()
	_requests.clear()
	_reserve_rows.clear()
	_district.show()
	_district.get_parent().get_parent().set_deferred("scroll_vertical",0)

func _open_district(tag: String) -> void:
	if not _ledger.get("districts",{}).has(tag): return
	_tag = tag
	_clear_detail()
	var row := HBoxContainer.new()
	_district.add_child(row)
	var seal := TextureRect.new()
	seal.texture = app.world_map.data.flag(tag)
	seal.custom_minimum_size = Vector2(58,36)
	seal.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	seal.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	row.add_child(seal)
	var title := text(row, str(app.map_catalog.countries[tag].get("name",tag)), 27)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	app._button(row, "‹ Reforms", _close_district, false)
	_summary = text(_district,"",19)
	_term = text(_district,"",19)
	_term.add_theme_color_override("font_color",Style.GOLD)
	for order: Dictionary in _ledger.orders:
		var button: Button = app._button(_district,order.name,_issue.bind(tag,order.id))
		button.name = "Charge_" + str(order.id)
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		var art := {"relief":"administration","muster":"conscription","audit":"commerce"}
		button.icon = app._texture("res://Assets/ui/laws/%s.png" % art[order.id])
		button.add_theme_constant_override("icon_max_width",32)
		button.custom_minimum_size.y = 48
		_order_buttons.append(button)
		var effect := "Dues %+.0f pp   ·   Liberty %+.0f pp   ·   Unrest %+.0f" % [order.dues,order.liberty,order.unrest]
		if order.hiring != 0: effect += "   ·   Hiring %+.0f%%" % order.hiring
		text(_district,effect,16)
	_update_district()

func _update_district() -> void:
	if _tag.is_empty(): return
	if _tag == "_pool":
		_update_reserves()
		return
	var entry: Dictionary = _ledger.get("districts",{}).get(_tag,{})
	if entry.is_empty():
		_close_district()
		return
	var seat := str(app.map_catalog.provinces.get(entry.seat,{}).get("name",""))
	var crisis := "\nJingnan struggle · Yan disputes the succession until 1403." if entry.crisis else ""
	_summary.text = "%s   ·   %s%s\nLiberty Desire %.1f%%   ·   Dues %.0f%% of gross%s\nLocal unrest %+.1f   ·   Recruitment and hiring %+.0f%%" % [
		entry.title,seat,crisis,entry.liberty.value,entry.dues," (withheld)" if entry.suspended else "",entry.unrest,entry.hiring]
	var reason := str(entry.block)
	_term.text = "%s   ·   %d days left" % [entry.annual,entry.days] if entry.days > 0 else reason if not reason.is_empty() else "One annual order   ·   " + ("25 local gold" if entry.local else "2 Mandate")
	for button in _order_buttons:
		button.disabled = not reason.is_empty()
		button.tooltip_text = reason if not reason.is_empty() else "Issue for 365 days. Changes to dues and liberty are in percentage points."

func _issue(tag: String, order: String) -> void:
	if tag != _tag: return
	await app._act("ming_commission",{"country":tag,"order":order})
	if is_instance_valid(_reforms): _reforms._refresh_score()

func _open_reserves() -> void:
	if _pool.is_empty(): return
	_tag = "_pool"
	_clear_detail()
	var line := HBoxContainer.new()
	_district.add_child(line)
	text(line,"Imperial reserves",27).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	app._button(line,"‹ Reforms",_close_district,false)
	_summary = text(_district,"",18)
	_summary.add_theme_color_override("font_color",Style.GOLD)
	var table := GridContainer.new()
	table.columns = 3
	table.add_theme_constant_override("h_separation",15)
	table.add_theme_constant_override("v_separation",6)
	_district.add_child(table)
	for header: String in ["Register","Direct rule","Entire empire"]:
		var title := text(table,header,18)
		title.add_theme_color_override("font_color", Style.GOLD)
		title.autowrap_mode = TextServer.AUTOWRAP_OFF
		title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		if header!="Register":title.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var rows := {"population":"Residents","troops":"Troops","manpower":"Manpower","gold":"Treasury"}
	for key: String in rows:
		text(table,rows[key],19)
		_reserve_rows[key] = []
		for i in 2:
			var number := text(table,"",19)
			number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			number.autowrap_mode = TextServer.AUTOWRAP_OFF
			_reserve_rows[key].append(number)
	_district.add_child(HSeparator.new())
	text(_district,"Annual requisition",23)
	_reserve_status = text(_district,"",18)
	for key: String in ["silver","reserves"]:
		var button: Button = app._button(_district,"",_call_reserves.bind(key))
		button.name = "Request_" + key
		button.custom_minimum_size.y = 44
		button.add_theme_font_size_override("font_size",19)
		_requests[key] = button
	var note := text(_district,"War, occupation or Liberty Desire above 50% suspends contributions. Distance and low Mandate reduce deliveries. Troops stay under local command.",16)
	note.tooltip_text = "A district retains at least 50 gold or three months of military upkeep and at least 200 men or half its manpower capacity, whichever is greater. The throne can request 5–15% of the surplus before distance reduces the amount."
	note.add_theme_color_override("font_color",Style.MUTED.lightened(.18))
	_update_reserves()

func _update_reserves() -> void:
	if _pool.is_empty():
		_close_district()
		return
	_summary.text = "%d of %d districts cooperating   ·   %.1f%% of residents under direct rule" % [_pool.cooperating,_pool.districts,100. * float(_pool.crown.population) / maxf(1.,float(_pool.total.population))]
	for key: String in _reserve_rows:
		for i in 2:
			var value: float = _pool.crown[key] if i==0 else _pool.total[key]
			_reserve_rows[key][i].text = "%.2f" % value if key=="gold" else _grouped(roundi(value))
	_reserve_status.text = "One call costs %d Mandate. Contributors gain 4 points of Liberty Desire for a year." % _pool.mandate_cost
	if _pool.cooldown>0: _reserve_status.text = "Next call in %d days. Contributors have +4 Liberty Desire." % _pool.cooldown
	elif not _pool.ruler: _reserve_status.text = "Only the Emperor can issue the annual call."
	for key: String in _requests:
		var button: Button = _requests[key]
		var quote: Dictionary = _pool[key]
		var amount := "%.2f gold" % quote.amount if key=="silver" else "%s manpower" % _grouped(int(quote.amount))
		button.text = "Request %s   ·   %d districts" % [amount,quote.contributors]
		if key=="reserves" and str(quote.block)=="Imperial manpower reserves are full.":
			button.text = "Manpower reserves full"
		elif _pool.cooldown>0:
			button.text = "Silver call on cooldown" if key=="silver" else "Manpower call on cooldown"
		button.disabled = not str(quote.block).is_empty()
		button.tooltip_text = str(quote.block) if button.disabled else "Transfer the listed amount from local reserves. Both options share a one-year cooldown."

func _grouped(value: int) -> String:
	var raw := str(value)
	for i in range(raw.length()-3,0,-3): raw = raw.insert(i,",")
	return raw

func _call_reserves(kind: String) -> void:
	if _tag != "_pool": return
	await app._act("imperial_call",{"type":kind})
	if is_instance_valid(_reforms):_reforms._refresh_score()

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
