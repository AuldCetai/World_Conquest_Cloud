extends VBoxContainer
## Shared by the province and army inspectors. Native snapshots own all rules,
## eligibility and quotes. Keep controls alive to retain focus and scroll.
const Controls = preload("res://ui/imperial_controls.gd")
const S = preload("res://ui/economy_style.gd")
const Training = preload("res://ui/japan_training.gd")
const Comparison = preload("res://ui/japan_unit_comparison.gd")
const GROUPS := ["infantry", "ranged", "cavalry", "artillery"]
const RED := Color("#853822")
const GREEN := Color("#365c2a")
const MUTED := Color("#675940")
var app: Control
var _adjust: Callable
var _army := false
var _group := "infantry"
var _tabs := {}
var rows := {}
var _entries: Array = []
var _block: Label
var _activity: Button
var _activity_bar: ProgressBar
var _activity_sites: Array[String] = []
var _site_cursor := 0
var _orders: Button
var _queue: VBoxContainer
var _summary: Label
var _sites: VBoxContainer
var _cancel: Button
var toolbar: HBoxContainer
var _compare: Button
var _comparison: Comparison
var _render_key: Array = []
var _last_quote: Array = []
var _buildings: Dictionary = {}
var _province_id := ""

# Keep missing training facilities distinct from missing research, even when
# neither condition is met. Plain tooltip_text is retained for accessibility.
class UnitTip:
	var lines := PackedStringArray()
	var colors := PackedColorArray()

	func add(text: String, tint := Color.WHITE) -> void:
		lines.append(text)
		colors.append(tint)

	func draw() -> Control:
		var panel := VBoxContainer.new()
		panel.add_theme_constant_override("separation", 3)
		for index in lines.size():
			var label := Label.new()
			label.text = lines[index]
			label.custom_minimum_size.x = 364
			label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			label.add_theme_font_size_override("font_size", 17 if index == 0 else 16)
			label.add_theme_color_override("font_color", colors[index])
			panel.add_child(label)
		return panel

class UnitLabel extends Label:
	var tip: UnitTip
	func _make_custom_tooltip(_text: String) -> Object:
		return preload("res://ui/tooltip_numbers.gd").panel(tip.draw()) if tip else null

class UnitButton extends Button:
	var tip: UnitTip
	func _make_custom_tooltip(_text: String) -> Object:
		return preload("res://ui/tooltip_numbers.gd").panel(tip.draw()) if tip else null

static func display_name(military: Dictionary, id: String) -> String:
	for unit: Dictionary in military.get("unit_roster", []):
		if unit.id == id: return unit.name
	return id

static func local_reason(unit: Dictionary, army: bool, buildings: Dictionary = {}, province_id := "", count := 1) -> String:
	var requirements: Array = unit.get("buildings", [])
	if unit.has("site_ids"):
		if army:
			if unit.site_ids.is_empty(): return "You need a controlled Artificial Island with an established Dutch settlement."
			if unit.free_sites == 0: return "All Dutch settlements are training troops."
			if count > unit.free_sites: return "Each regiment needs its own free Dutch settlement."
		elif province_id not in unit.site_ids:
			if buildings.get("Artificial Island", 0) <= 0: return "Build an Artificial Island in this province."
			return "This province needs an established Dutch settlement."
	if army:
		if int(unit.get("sites", 1)) > 0: return ""
		if requirements.is_empty(): return "You need an owned, controlled training site."
		return "No training site. Build %s in one controlled province." % " + ".join(requirements)
	var missing := PackedStringArray()
	for building: String in requirements:
		if buildings.get(building, 0) <= 0: missing.append(building)
	return "" if missing.is_empty() else "Build %s in this province." % " + ".join(missing)

static func quoted(unit: Dictionary, military: Dictionary) -> Dictionary:
	return military.get("recruitment_prices", {}).get(unit.id, unit)

func _small_button(parent: Control, title: String, action: Callable) -> Button:
	var b := UnitButton.new()
	b.text = title
	b.pressed.connect(action)
	parent.add_child(b)
	b.add_theme_font_size_override("font_size", 15)
	return b

func _paper(parent: Control, text := "", pixel_size := 15) -> Label:
	var label := UnitLabel.new()
	label.text = text
	label.add_theme_font_size_override("font_size", pixel_size)
	label.mouse_filter = MOUSE_FILTER_PASS
	parent.add_child(label)
	return label

static func insignia(unit: Dictionary) -> Texture2D:
	var shield := Comparison.badge(unit)
	if shield: return shield
	var group := str(unit.get("group","infantry"))
	var symbol := ""
	var color := ""
	match group:
		"ranged":
			color="365b46"
			symbol='<path d="M5 5Q15 6 16 16L5 5M5 16L15 6M11 6h4v4"/>'
		"artillery":
			color="4f475f"
			symbol='<circle cx="8" cy="14" r="3"/><path d="M4 10l11-4 1 4-6 2m1 1 5 3"/>'
		"cavalry":
			color="773622"
			symbol='<path fill="url(#brass)" d="M6 17q5-4 4-7l-4 2-1-2 4-5V3l3 2q4 2 4 12Z"/><circle fill="#261c16" stroke="none" cx="10" cy="7" r="1"/>'
		_:
			color="223e53"
			symbol='<path d="M5 17 14 6M5 13l4 4m7-13-5 2 3 3Z"/>'
	return Controls._icon("field-"+group,21,23,'<path fill="#'+color+'" stroke="#8f6938" d="M1 3L10.5 1L20 3V11Q20 18 10.5 22Q1 18 1 11Z"/><g stroke="url(#brass)" stroke-width="1.5" stroke-linecap="round" fill="none">'+symbol+'</g>')

func setup(host: Control, adjust: Callable = Callable()) -> void:
	app = host
	_adjust = adjust
	_army = adjust.is_valid()
	name = "JapanUnitRoster"
	hide()
	add_theme_constant_override("separation", 3)
	toolbar = HBoxContainer.new()
	toolbar.add_theme_constant_override("separation",3)
	add_child(toolbar)
	_compare = _small_button(toolbar, "Compare units", _open_comparison)
	_compare.name = "CompareUnits"
	_compare.size_flags_horizontal = SIZE_EXPAND_FILL
	_compare.tooltip_text = "Compare base stats of any two regiments, including locked ones."
	_activity = _small_button(self, "", _focus_order)
	_activity.name = "CurrentTraining"
	_activity.hide()
	_activity.clip_text = true
	_activity.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_activity_bar = ProgressBar.new()
	_activity_bar.mouse_filter = MOUSE_FILTER_IGNORE
	_activity_bar.show_percentage = false
	_activity_bar.step = 0.1
	_activity_bar.add_theme_stylebox_override("background",Controls.plate("413620","2b261c",0,1))
	_activity_bar.add_theme_stylebox_override("fill",Controls.plate("a8dc87","7fba69",0,1))
	_activity.add_child(_activity_bar)
	_activity_bar.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	_activity_bar.offset_left = 9
	_activity_bar.offset_right = -9
	_activity_bar.offset_top = -6
	_activity_bar.offset_bottom = -3
	if not _army:
		_orders = _small_button(toolbar, "National queue", func(): _queue.visible = _orders.button_pressed)
		_orders.toggle_mode = true
		_orders.hide()
		_orders.size_flags_horizontal = SIZE_EXPAND_FILL
		_queue = VBoxContainer.new()
		_queue.hide()
		add_child(_queue)
		_summary = _paper(_queue)
		_summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_sites = VBoxContainer.new()
		_sites.name = "TrainingSites"
		_queue.add_child(_sites)
		_cancel = _small_button(_queue, "Cancel all recruitment", func(): app._act("cancel_recruit"))
		_cancel.tooltip_text = "Clear all orders, including reinforcements, in every province."
	_block = _paper(self)
	_block.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_block.add_theme_color_override("font_color", RED)
	var groups := HBoxContainer.new()
	groups.add_theme_constant_override("separation", 2)
	add_child(groups)
	for group: String in GROUPS:
		var b := _small_button(groups, group.capitalize(), _select_group.bind(group))
		b.toggle_mode = true
		b.size_flags_horizontal = SIZE_EXPAND_FILL
		b.set_pressed_no_signal(group == _group)
		_tabs[group] = b

func _select_group(group: String) -> void:
	_group = group
	for key: String in _tabs:
		_tabs[key].set_pressed_no_signal(group == key)
	for unit: Dictionary in _entries:
		rows[unit.id].row.visible = unit.group == group

func _make_row(unit: Dictionary) -> void:
	var row := HBoxContainer.new()
	row.name = unit.id
	row.add_theme_constant_override("separation", 3)
	add_child(row)
	row.visible = unit.group == _group
	var emblem := insignia(unit)
	if emblem:
		var badge := TextureRect.new()
		badge.name = "Badge"
		badge.texture = emblem
		badge.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
		badge.mouse_filter = MOUSE_FILTER_IGNORE
		row.add_child(badge)
	var title := _paper(row, unit.name, 16)
	title.size_flags_horizontal = SIZE_EXPAND_FILL
	title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	var price := _paper(row)
	price.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	price.add_theme_color_override("font_color", MUTED)
	var controls := {"row": row, "title": title, "price": price}
	if _army:
		controls.minus = _small_button(row, "−", _adjust.bind(unit.id, -1))
		controls.quantity = _paper(row, "0")
		controls.quantity.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		controls.quantity.custom_minimum_size.x = 16
		controls.plus = _small_button(row, "+", _adjust.bind(unit.id, 1))
		controls.lock = _paper(row, "Locked")
		controls.lock.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		controls.lock.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		controls.lock.custom_minimum_size = Vector2(90, 30)
		controls.lock.add_theme_color_override("font_color", RED)
	else:
		controls.plus = _small_button(row, "Recruit", _hire.bind(unit.id))
		controls.plus.custom_minimum_size.x = 80
	rows[unit.id] = controls

func _hire(id: String) -> void:
	app._act("recruit", {"unit": id, "province": app.selected_province})

func _open_comparison() -> void:
	if _entries.is_empty(): return
	if is_instance_valid(_comparison) and not _comparison.get_window().is_queued_for_deletion():
		_comparison.get_window().grab_focus()
		return
	_comparison = Comparison.new()
	_comparison.open(app, _entries)

func _focus_order() -> void:
	if _activity_sites.is_empty(): return
	if _army:
		app.world_map.focus_province(_activity_sites[_site_cursor])
		_site_cursor=(_site_cursor+1)%_activity_sites.size()
	else:
		_orders.button_pressed = not _orders.button_pressed
		_queue.visible = _orders.button_pressed

# Follow the first active order, keeping the complete queue available in one click.
func show_training(orders: Array, army_id := "") -> void:
	var local_sites: Array[String] = []
	var lines := PackedStringArray()
	var first := {}
	for order: Dictionary in orders:
		var site := str(order.province)
		if _army:
			if str(order.get("reinforce_army","")) != army_id: continue
		elif site != _province_id: continue
		if not site in local_sites: local_sites.append(site)
		if first.is_empty() or (first.eta == 0 and order.eta > 0): first = order
		var place := str(app.map_catalog.provinces.get(site,{}).get("name",site))
		var status := "Waiting" if order.waiting else "%d days left"%order.eta if order.eta>0 else str(order.reason)
		lines.append("%s · %s · %s\n%d / %d training days · %.2f gold on completion" % [order.name,place,status,order.get("training_days",0),order.days,order.gold])
	if local_sites != _activity_sites:
		_site_cursor = 0
		_activity_sites = local_sites
	_activity.visible = true
	_activity.custom_minimum_size.y=34
	_activity.disabled=first.is_empty()
	_activity.modulate.a=0.0 if first.is_empty() else 1.0
	if first.is_empty():
		_activity_bar.hide()
		return
	var place := str(app.map_catalog.provinces.get(first.province,{}).get("name",first.province))
	var status := "Waiting" if first.waiting else "%dd left"%first.eta if first.eta>0 else "Paused"
	_activity.text = "%s  ·  %s  ·  %s" % [status, first.name, place]
	if lines.size()>1: _activity.text += "  +%d"%(lines.size()-1)
	_activity.tooltip_text = "\n".join(lines)+"\n"+("Click to centre on a training site. Marching takes additional time." if _army else "Click to review the national queue.")
	_activity_bar.value = first.progress*100.
	_activity_bar.visible = not first.waiting

func _update_queue(military: Dictionary) -> void:
	var lines := PackedStringArray()
	var orders := Training.orders(military)
	show_training(orders)
	var sites := {}
	var active := 0
	for order: Dictionary in orders:
		var site := str(order.province)
		var place := str(app.map_catalog.provinces.get(site, {}).get("name", site))
		var status := "Waiting" if order.waiting else "Paused" if not order.reason.is_empty() else "%d d left" % order.eta
		if order.eta > 0: active += 1
		var line := "%s%s  ·  %s  ·  %s" % [order.name, " ×%d" % order.remaining if order.get("remaining",1)>1 else "", place, status]
		if order.has("reinforce_army"):
			line += "\n→ " + str(app._player_army(order.reinforce_army).get("name","Army")) + "  ·  Supply %.0f%%" % (100.0 * float(order.supply))
		if not order.reason.is_empty(): line += "\n" + str(order.reason)
		lines.append(line)
		if not sites.has(site): sites[site] = place
	_orders.text = "National queue  ·  %d" % orders.size()
	_summary.text = "\n".join(lines) if not lines.is_empty() else "No regiments in training."
	_orders.tooltip_text = "%d training now\n" % active + _summary.text + "\nProvince orders train in sequence. Army orders can train in parallel at free sites. Times exclude marching."
	_cancel.visible = not lines.is_empty()
	# Keep keyboard focus while the countdown changes.
	for button: Button in _sites.get_children():
		var site: String = button.get_meta("site")
		if sites.has(site):
			sites.erase(site)
		else:
			_sites.remove_child(button)
			button.queue_free()
	for site: String in sites:
		var locate := _small_button(_sites, "Show on map  ·  "+str(sites[site]), app._show_training_site.bind(site,true))
		locate.set_meta("site",site)
		locate.tooltip_text = "Centre the map and open this province's Recruitment tab."

func show_province(military: Dictionary, province: Dictionary) -> void:
	visible = not military.get("unit_roster", []).is_empty()
	if not visible: return
	# Don't relayout all rows while only unrelated armies change.
	var access := [province.get("owner", ""), province.get("controller", province.get("owner", "")), app.state.player_tag]
	_buildings = province.get("buildings", {})
	_province_id = str(app.selected_province)
	var key := [app._campaign_generation, access, _province_id, _buildings, military.unit_roster, military.recruitment_prices,
		military.recruitment_queue, military.recruitment_training, military.recruitment_queue_slots, military.recruitment_army_slots]
	if key == _last_quote: return
	_last_quote = key
	_update_queue(military)
	var reason := ""
	if access[0] != access[2]: reason = "You must own this province to recruit here."
	elif access[1] != access[2]: reason = "Recruitment requires control of this province."
	elif military.recruitment_queue_slots <= 0: reason = "National queue full. Open the queue to review orders."
	elif military.recruitment_army_slots <= 0:
		reason = "All army slots reserved. Finish or cancel orders, or expand military buildings." if not military.recruitment_queue.is_empty() else "Army at capacity. Expand military buildings."
	refresh(military, reason)

func refresh(military: Dictionary, reason: String, draft: Dictionary = {}, sending := false) -> void:
	var key := [military.unit_roster, military.recruitment_prices, _province_id, _buildings, reason, draft.duplicate(), sending]
	if key == _render_key: return
	_render_key = key
	_entries = military.unit_roster
	if is_instance_valid(_comparison): _comparison.refresh(_entries)
	_block.add_theme_color_override("font_color", GREEN if reason=="All open slots selected." else RED)
	_block.text = reason
	_block.visible = not reason.is_empty() and not reason.begins_with("National queue full") and not reason.begins_with("All army slots reserved") and not reason.begins_with("Army at capacity") and reason != "All open slots selected."
	var totals := {}
	var available := {}
	var selected := {}
	for unit: Dictionary in _entries:
		var quantity := int(draft.get(unit.id, 0))
		totals[unit.group] = totals.get(unit.group, 0) + 1
		var site := local_reason(unit, _army, _buildings, _province_id)
		var unlocked: bool = unit.available and site.is_empty()
		available[unit.group] = available.get(unit.group, 0) + int(unlocked)
		selected[unit.group] = selected.get(unit.group, 0) + quantity
		if not rows.has(unit.id): _make_row(unit)
		var r: Dictionary = rows[unit.id]
		var badge: TextureRect = r.row.get_node("Badge")
		badge.modulate = Color.WHITE if unlocked else Color(1,1,1,.52)
		var quote := quoted(unit, military)
		var lock_label := "No site" if unit.available else "Locked"
		var tip := UnitTip.new()
		var title := "%s  ·  %s" % [unit.name, unit.group.capitalize()]
		if unit.foreign: title += "  ·  Foreign tradition"
		tip.add(title, S.GOLD)
		tip.add("Fire %.2f  ·  Shock %.2f  ·  March %d days" % [unit.fire, unit.shock, unit.travel])
		tip.add("%.2f gold on completion  ·  200 manpower" % quote.gold)
		tip.add("Equipment: national weapon stocks. Firearms and artillery require Saltpeter.")
		tip.add("%d training days" % quote.days + (" before supply effects" if _army else ""))
		tip.add("Upkeep %.2f gold/month  ·  %.2f provisions/day" % [unit.upkeep, unit.daily])
		if not unit.requirement.is_empty():
			tip.add("Technology · " + str(unit.requirement) + ("  (researched)" if unit.available else ""), S.POSITIVE if unit.available else S.INK)
			if not unit.available: tip.add(unit.reason, S.NEGATIVE)
		if not unit.get("buildings", []).is_empty():
			var status := "  (built)" if not _army and site.is_empty() else ""
			tip.add("Buildings · " + " + ".join(unit.buildings) + status, S.POSITIVE if site.is_empty() else S.INK)
		if unit.has("site_requirement"):
			tip.add("Local requirement · " + str(unit.site_requirement), S.POSITIVE if site.is_empty() else S.INK)
			tip.add("Settlers arrive after %d months of local control. No research required." % unit.wait_months)
		if _army and unit.has("free_sites"):
			tip.add("Free sites · %d of %d before route checks" % [unit.free_sites, unit.sites])
			if unit.free_sites > 0 and quantity >= unit.free_sites:
				tip.add("Each free settlement can train one regiment at a time.", S.GOLD)
		elif _army and unit.has("sites"):
			tip.add("Eligible provinces · %d before queue and distance checks" % unit.sites)
		if not site.is_empty(): tip.add(site, S.NEGATIVE)
		if not reason.is_empty(): tip.add(reason, S.NEGATIVE)
		var hint := "\n".join(tip.lines)
		r.title.add_theme_color_override("font_color", GREEN if unlocked else MUTED)
		r.price.text = "%s g  ·  %dd  " % [String.num(quote.gold, 2).trim_suffix(".0"), quote.days]
		for control: Control in [r.title, r.price, r.plus]:
			control.tooltip_text = hint
			control.tip = tip
		r.plus.disabled = sending or not unlocked or not reason.is_empty()
		if _army:
			if unit.has("free_sites") and quantity >= unit.free_sites: r.plus.disabled = true
			r.lock.text = lock_label
			r.lock.visible = not unlocked and quantity == 0
			r.lock.tooltip_text = hint
			r.lock.tip = tip
			r.quantity.tip = tip
			for c: Control in [r.plus, r.quantity, r.minus]: c.visible = not r.lock.visible
			r.minus.disabled = sending or quantity == 0
			r.minus.tooltip_text = ("Remove one from your request." if quantity > 0 else "None selected.") + "\n" + hint
			r.quantity.text = str(quantity) if unit.available or quantity > 0 else "–"
			r.quantity.tooltip_text = hint
		else:
			r.plus.text = "Recruit" if unlocked else lock_label
	for group: String in GROUPS:
		_tabs[group].tooltip_text = "%d of %d types unlocked" % [available[group], totals[group]]
		_tabs[group].text = group.capitalize() + (" %d" % selected[group] if selected[group] else "")
