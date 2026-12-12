extends VBoxContainer
## Side-by-side base statistics. Access and prices in recruitment follow the
## campaign, but the ratio here always uses the unmodified cost of one regiment.
const S = preload("res://ui/economy_style.gd")
const PopupLayout = preload("res://ui/popup_layout.gd")
const METRICS := [
	["gold", "Cost in gold", "%.2f", false],
	["days", "Training days", "%d", false],
	["travel", "March days", "%d", false],
	["fire", "Fire", "%.2f", true],
	["shock", "Shock", "%.2f", true],
	["upkeep", "Gold / month", "%.2f", false],
	["daily", "Provisions / day", "%.2f", false],
	["ratio", "Attack / gold", "%.3f", true],
]
var _units: Array
var pickers: Array[OptionButton] = []
var _details: Array[Label] = []
var _cells := {}

# A gilded tricolour shield marks the Dutch contingent in both pickers
# and on the two recruitment panels. Keep the texture at menu-icon size.
static var _dutch_badge: Texture2D
static func badge(unit: Dictionary) -> Texture2D:
	if unit.id != "dutch_musketeers": return null
	if _dutch_badge == null:
		var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="21" height="23" viewBox="0 0 42 46">' + \
			'<path fill="#f3c363" stroke="#382719" stroke-width="2.5" d="M2 4L21 1.5L40 4V21Q40 35 21 44Q2 35 2 21Z"/>' + \
			'<path fill="#1e4676" d="M6 7L21 5L36 7V20Q36 32 21 39Q6 32 6 20Z"/>' + \
			'<path fill="#d97823" d="M6 7L21 5L36 7V16H6Z"/><path fill="#fffae5" d="M6 16H36V20Q36 23 35 26H7Q6 23 6 20Z"/>' + \
			'<path fill="#ffffff" fill-opacity="0.15" d="M6 7L21 5V39Q6 32 6 20Z"/></svg>'
		var surface := Image.new()
		if surface.load_svg_from_string(svg) == OK:
			_dutch_badge = ImageTexture.create_from_image(surface)
	return _dutch_badge

func _band(style: String) -> HBoxContainer:
	var panel := S.panel(style)
	var plate := panel.get_theme_stylebox("panel").duplicate() as StyleBox
	plate.set_content_margin_all(6)
	panel.add_theme_stylebox_override("panel", plate)
	add_child(panel)
	var line := HBoxContainer.new()
	panel.add_child(line)
	return line

func _cell(line: HBoxContainer, text: String, color: Color, strong := false) -> Label:
	var label := S.label(text, 17, color, strong)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.size_flags_horizontal = SIZE_EXPAND_FILL
	line.add_child(label)
	return label

func open(host: Control, units: Array) -> void:
	if units.is_empty(): queue_free(); return
	_units = units
	var body: VBoxContainer = host._dialog("Compare regiments")
	name = "JapanUnitComparison"
	body.custom_minimum_size.x = 706
	var frame := S.panel("frame")
	body.add_child(frame)
	frame.add_child(self)
	add_theme_constant_override("separation", 2)
	var title := S.label("Base stats   ·   200 men per regiment", 19, S.GOLD, true)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(title)
	var choices := HBoxContainer.new()
	add_child(choices)
	for initial: String in ["infantry", "matchlock"]:
		var picker := OptionButton.new()
		picker.size_flags_horizontal = SIZE_EXPAND_FILL
		picker.add_theme_font_size_override("font_size", 17)
		choices.add_child(picker)
		pickers.append(picker)
		var popup := picker.get_popup()
		popup.add_theme_font_size_override("font_size", 16)
		popup.add_theme_constant_override("v_separation", 6)
		popup.max_size.y = maxi(240, int(host.get_viewport_rect().size.y) - 160)
		for unit: Dictionary in _units:
			var index := picker.item_count
			picker.add_item(unit.name)
			picker.set_item_metadata(index, unit.id)
			var emblem := badge(unit)
			if emblem: picker.set_item_icon(index, emblem)
			var need := str(unit.get("site_requirement", unit.requirement))
			popup.set_item_tooltip(index, unit.group.capitalize() + ("  ·  " + need if not need.is_empty() else ""))
			if unit.id == initial: picker.select(index)
		picker.item_selected.connect(_update)
	for i in METRICS.size():
		var metric: Array = METRICS[i]
		var accent: bool = metric[0] == "ratio"
		var band := _band("header" if accent else ("alternate" if i % 2 == 0 else "section"))
		var left := _cell(band, "", S.INK, accent)
		var label := _cell(band, metric[1], S.GOLD, accent)
		var right := _cell(band, "", S.INK, accent)
		label.size_flags_horizontal = SIZE_FILL
		label.custom_minimum_size.x = 180
		_cells[metric[0]] = [left, right]
	var details := _band("field")
	for i in 2:
		var info := _cell(details, "", S.INK)
		info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		info.add_theme_font_size_override("font_size", 15)
		_details.append(info)
	var note := S.label("Attack / gold = (Fire + Shock) / base cost. Both phases count equally.\nGreen marks the better base stat. Actual battle results depend on conditions.", 15)
	note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(note)
	_update()
	PopupLayout.show_body(body)

func refresh(units: Array) -> void:
	if units == _units: return
	_units = units
	_update()

func _update(_choice := 0) -> void:
	for i in 2:
		var unit: Dictionary = _units[pickers[i].selected]
		var can_recruit: bool = unit.available and unit.get("sites", 1) > 0
		var status := "Unlocked" if can_recruit else ("No site" if unit.available else "Tech locked")
		if unit.foreign: status += "   ·   Foreign tradition"
		if not unit.requirement.is_empty(): status += "\n" + str(unit.requirement)
		if unit.has("site_requirement"): status += "\n" + str(unit.site_requirement)
		if not unit.get("buildings", []).is_empty():
			status += "\n" + " + ".join(unit.buildings) + "   ·   Sites %d" % unit.sites
		_details[i].text = unit.group.capitalize() + "   ·   " + status
		_details[i].add_theme_color_override("font_color", S.POSITIVE if can_recruit else S.GOLD)
		_details[i].mouse_filter = MOUSE_FILTER_PASS
		_details[i].tooltip_text = unit.reason
		if unit.has("wait_months"):
			_details[i].tooltip_text = "A Dutch settlement forms after %d months of local control. No research required." % unit.wait_months
	for metric: Array in METRICS:
		var key: String = metric[0]
		var values := PackedFloat64Array()
		for picker: OptionButton in pickers:
			var unit: Dictionary = _units[picker.selected]
			values.append(float(unit.fire + unit.shock) / unit.gold if key == "ratio" else unit[key])
		for i in 2:
			var better := values[i] > values[1-i] if metric[3] else values[i] < values[1-i]
			var label: Label = _cells[key][i]
			label.text = metric[2] % values[i]
			label.add_theme_color_override("font_color", S.POSITIVE if better else S.INK)
