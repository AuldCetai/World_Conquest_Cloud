extends VBoxContainer
## A single purchase applies to all intercity road sections inside the province.
const Native = preload("res://ui/native_campaign.gd")
const Style = preload("res://ui/campaign_style.gd")
const Layout = preload("res://ui/popup_layout.gd")
const GOOD := Color("#315932")
const BAD := Color("#8d3225")
const TIPS := [
	"The base road improves automatically at development 6. Post Roads and Imperial Highways are paid upgrades.",
	"Bonus to march speed. Movement between two provinces uses their average road bonus.",
	"Bonus on profit for a fully upgraded route. Partial coverage scales by land distance.\nLocal trade also earns 10% or 20% of positive provincial surplus on improved roads.",
	"Supply from the capital supports morale recovery, replacements and reinforcement training.\nThe full route, distance and control of each link matter.",
	"Total monthly maintenance in gold, paid by the province owner.",
	"One-time cost for this step, including inflation. Each level requires the previous one."
]
var app: Control
var dialog: AcceptDialog
var province := ""
var _treasury: Label
var _place: Label
var _tiers: Array[Array] = []
var _table: VBoxContainer
var _summary: Label
var _reason: Label
var _buy: Button
var _offer: Dictionary
var _pending := false

func setup(host: Control) -> void:
	app = host
	var body: VBoxContainer = app._dialog("Provincial Roads")
	dialog = body.get_meta("dialog")
	dialog.name = "JapanRoadDialog"
	body.custom_minimum_size.x = 700
	body.add_child(self)
	var frame := Style.frame("strip")
	add_child(frame)
	var banner := HBoxContainer.new()
	frame.add_child(banner)
	banner.add_child(Style.icon("castle",30))
	_place = app._label(banner)
	_place.add_theme_font_size_override("font_size",22)
	_place.size_flags_horizontal = SIZE_EXPAND_FILL
	_place.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	banner.add_child(Style.icon("coins",27))
	_treasury = app._label(banner)
	_treasury.add_theme_color_override("font_color",Style.GOLD)
	var scope: Label = app._label(self,"One upgrade covers all intercity roads within this province.")
	scope.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	scope.add_theme_font_size_override("font_size",16)
	_table = VBoxContainer.new()
	add_child(_table)
	_table.add_theme_constant_override("separation",0)
	var headings := _table_row(_table,Style.NAVY,true)
	for i in headings.size():
		headings[i].text = ["Road grade","Speed","Trade","Supply","Upkeep","Cost"][i]
	for i in 3:
		_tiers.append(_table_row(_table,Color("#ebdec0") if i%2 == 0 else Color("#f4e8d0"),false))
	var hint: Label = app._label(_table,"March speed averages the two endpoints. Trade bonuses scale with route coverage.")
	hint.add_theme_font_size_override("font_size",15)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.add_theme_color_override("font_color",Style.PAPER_MUTED)
	hint.custom_minimum_size.y = 31
	_summary = app._label(self)
	_summary.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_summary.add_theme_font_size_override("font_size",18)
	_reason = app._label(self)
	_reason.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_reason.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_reason.add_theme_color_override("font_color",BAD)
	_buy = app._button(self,"Upgrade",_purchase,false)
	_buy.name = "UpgradeRoad"
	_buy.custom_minimum_size.y = 42
	_buy.theme_type_variation = "EconomyGoldButton"
	for key: String in ["font_color","font_hover_color","font_pressed_color","font_focus_color"]:
		_buy.add_theme_color_override(key,Style.PAPER_INK)
	_buy.add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
	_buy.add_theme_color_override("font_disabled_color",Color("#dfcfaf"))

func _table_row(parent: Control, background: Color, header: bool) -> Array[Label]:
	var panel := PanelContainer.new()
	var box := StyleBoxFlat.new()
	box.bg_color = background
	box.content_margin_left = 12
	box.content_margin_right = 8
	panel.add_theme_stylebox_override("panel",box)
	parent.add_child(panel)
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation",0)
	panel.add_child(line)
	var columns: Array[Label] = []
	for i in TIPS.size():
		var label: Label = app._label(line)
		label.custom_minimum_size = Vector2([222,80,80,84,92,98][i],34 if header else 38)
		label.mouse_filter = MOUSE_FILTER_STOP
		label.tooltip_text = TIPS[i]
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT if i == 0 else HORIZONTAL_ALIGNMENT_CENTER
		if i == 0:
			label.size_flags_horizontal = SIZE_EXPAND_FILL
		if header:
			label.add_theme_color_override("font_color",Style.GOLD)
		elif i != 0:
			label.add_theme_font_override("font",ThemeDB.fallback_font)
			label.add_theme_font_size_override("font_size",16)
		columns.append(label)
	return columns

func open(id: String) -> void:
	province = id
	_place.text = str(app.map_catalog.provinces.get(id,{}).get("name",id))
	_place.tooltip_text = _place.text
	_pending = false
	_present(_quote())
	Layout.show_body(get_parent())

func _quote() -> Dictionary:
	if int(app.world_map.data.visibility.get(province,0)) != 2:
		return {"ok":false,"reason":"This road is outside current sight."}
	return Native.invoke("road_quote",{"province":province})

func refresh() -> void:
	if dialog.visible and not _pending and not dialog.is_queued_for_deletion():
		_present(_quote())

func _present(offer: Dictionary) -> void:
	_offer = offer
	var treasury := float(app.state.countries[app.state.player_tag].get("treasury",0))
	_treasury.text = "Treasury  %.2f" % treasury
	var valid: bool = offer.get("ok",false) and offer.get("tiers",[]).size() == 3
	var level := int(offer.get("level",0))
	var next := int(offer.get("next_level",0))
	var maximum := valid and level == 2
	var enabled := valid and not maximum and bool(offer.get("can_upgrade",false))
	_buy.disabled = not enabled
	_buy.text = "Upgrade unavailable"
	_summary.visible = valid
	_table.visible = valid
	_reason.text = str(offer.get("reason",offer.get("message","")))
	if not valid and _reason.text.is_empty():
		_reason.text = "Road information is unavailable for this province."
	_reason.visible = not _reason.text.is_empty() and (not maximum or app.state.territory_owner.get(province) != app.state.player_tag)
	_buy.tooltip_text = _reason.text
	if not valid:
		return
	for tier: Dictionary in offer.tiers:
		var i := int(tier.level)
		var cells := _tiers[i]
		var current := i == level
		var upcoming := i == next and not maximum
		var ink := GOOD if current else Style.PAPER_INK if i > level else Style.PAPER_MUTED
		for cell: Label in cells:
			cell.add_theme_color_override("font_color",ink)
		cells[0].text = str(tier.name) + ("   ·   Current" if current else "   ·   Next" if upcoming else "")
		cells[1].text = "%+d%%" % int(tier.speed_percent)
		cells[2].text = "%+d%%" % int(tier.trade_percent)
		cells[3].text = "%d%%" % int(tier.supply_percent)
		cells[4].text = "%.2f" % float(tier.upkeep)
		cells[5].text = "%.2f" % float(tier.cost) if i > level else "–"
	if maximum:
		_summary.text = "Monthly maintenance   %.2f gold" % float(offer.upkeep)
		_buy.text = "Highest road grade reached"
		return
	var cost := float(offer.cost)
	if not enabled and cost > treasury and app.state.territory_owner.get(province) == app.state.player_tag:
		_reason.text += "  Short by %.2f gold." % (cost-treasury)
		_buy.tooltip_text = _reason.text
	_summary.text = "Maintenance   %.2f  →  %.2f gold / month    (+%.2f)" % [float(offer.upkeep),
		float(offer.upkeep)+float(offer.extra_upkeep),float(offer.extra_upkeep)]
	_buy.text = "Upgrade to %s    ·    %.2f gold" % [offer.tiers[next].name,cost]
	if enabled:
		_buy.tooltip_text = "Pay %.2f gold now. The treasury will have %.2f gold left." % [cost,treasury-cost]

func _purchase() -> void:
	if _pending or _buy.disabled or not dialog.visible:
		return
	_pending = true
	_buy.disabled = true
	app._after_day(self,_commit.bind(province,int(_offer.next_level),float(_offer.cost)))

func _commit(id: String, level: int, cost: float) -> void:
	if not dialog.visible or dialog.is_queued_for_deletion() or province != id:
		return
	var current := _quote()
	# Wait out the running day, then verify the price and the exact level shown.
	if current.get("ok",false) and current.get("can_upgrade",false) and int(current.next_level) == level and is_equal_approx(float(current.cost),cost):
		app._act("upgrade_road",{"province":id,"level":level})
		current = _quote()
		if int(current.get("level",-1)) == level:
			dialog.hide()
			dialog.queue_free()
			return
	_pending = false
	_present(current)
	if not _buy.disabled:
		_reason.text = "The offer has changed. Check the new terms before building."
		_reason.show()
