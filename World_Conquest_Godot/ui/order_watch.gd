extends VBoxContainer
## Read only the player's published snapshot. No inspection or simulation requests
## while an advance is pending. Recycle the same controls as the dates change.
const Art = preload("res://ui/campaign_style.gd")
const Plates = preload("res://ui/imperial_controls.gd")
const Training = preload("res://ui/japan_training.gd")
const Keys = preload("res://ui/keybindings.gd")
const TABS := ["All", "Build", "Recruit", "March", "Rebellions"]
const SYMBOLS := ["culture", "development", "manpower", "army", "army"]
const PAGE := ["", "Buildings", "Recruitment", "", "Details"]
const COLORS := ["", "#dfb765", "#8cccaf", "#82bfdb", "#e99478"]
var app: Control
var handle := Button.new()
var body := Art.frame("strip")
var filters := HBoxContainer.new()
var scroll := ScrollContainer.new()
var list := VBoxContainer.new()
var watch := CheckButton.new()
var empty := Label.new()
var summary := Label.new()
var _selected := 0
var _orders: Array[Dictionary] = []
var _by_key := {}
var _rows: Array[Button] = []
var _generation := -1
var _day := -1

func setup(host: Control) -> void:
	app = host
	name = "OrderWatch"
	position = Vector2(13, 13)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	theme = Art.make_theme()
	add_theme_constant_override("separation", 3)
	handle.name = "Orders"
	handle.focus_mode = Control.FOCUS_NONE
	handle.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	handle.add_theme_font_size_override("font_size", 15)
	handle.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	handle.pressed.connect(toggle)
	add_child(handle)
	add_child(body)
	body.hide()
	body.custom_minimum_size.x = 342
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 5)
	body.add_child(column)
	column.add_child(filters)
	filters.add_theme_constant_override("separation", 3)
	for i in TABS.size():
		var tab := Button.new()
		tab.toggle_mode = true
		tab.focus_mode = Control.FOCUS_NONE
		tab.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tab.add_theme_font_size_override("font_size", 14)
		tab.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		tab.pressed.connect(_filter.bind(i))
		filters.add_child(tab)
	column.add_child(summary)
	summary.add_theme_font_size_override("font_size", 14)
	summary.add_theme_color_override("font_color", Art.GOLD)
	summary.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	column.add_child(scroll)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	scroll.add_child(list)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 3)
	list.add_child(empty)
	empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	empty.add_theme_font_size_override("font_size", 15)
	column.add_child(watch)
	watch.name = "PauseOnChange"
	watch.text = "Pause at next order change"
	watch.tooltip_text = "Once, for all categories. Stop when a listed order finishes, vanishes or becomes blocked. A new order or normal progress will not pause time."
	watch.add_theme_font_size_override("font_size", 14)
	watch.focus_mode = Control.FOCUS_NONE
	watch.toggled.connect(func(_value: bool): _caption())
	host.map_stage.resized.connect(_resize)
	hide()

func _resize() -> void:
	if not body.visible: return
	var height := clampf(app.map_stage.size.y - 235.0, 76, 362)
	scroll.custom_minimum_size.y = minf(height, maxf(52, list.get_combined_minimum_size().y + 3))
	reset_size()

func toggle() -> void:
	if not visible: return
	body.visible = not body.visible
	if body.visible: _render()
	else: reset_size()
	_caption()

func _filter(index: int) -> void:
	_selected = index
	scroll.scroll_vertical = 0
	_render()

func _location(id: String) -> String:
	return str(app.map_catalog.get("provinces", {}).get(id, {}).get("name", id))

func _caption() -> void:
	var issues := 0
	var next := -1
	for item: Dictionary in _orders:
		if item.blocked: issues += 1
		elif item.eta >= 0 and (next < 0 or next > int(item.eta)): next = item.eta
	var title := "Orders  %d" % _orders.size()
	if issues: title += "   ·   %d held" % issues
	elif next >= 0: title += "   ·   %dd" % next
	if watch.button_pressed: title += "   ·   II"
	title += "   ▴" if body.visible else "   ▾"
	handle.text = title
	handle.add_theme_color_override("font_color", Color("#ffb496") if issues else Art.INK)
	handle.tooltip_text = "Orders  ·  %s\nConstruction, training, marches and rebellions. Days to the next expected result.\nSelect a row to go to its location." % Keys.caption("orders")

func _add(key: String, kind: int, title: String, province: String, days: int, progress: float, reason := "", waiting := false, army := "", quantity := 1) -> void:
	var blocked := not waiting and not reason.is_empty()
	var entry := {"id":key, "kind":kind, "title":title, "province":province,
		"eta":days, "progress":clampf(progress,0,1), "reason":reason, "blocked":blocked,
		"waiting":waiting, "army":army, "quantity":quantity}
	_orders.append(entry)
	_by_key[key] = entry

func _read(view: Dictionary) -> void:
	_orders.clear()
	_by_key = {}
	var jobs: Dictionary = view.get("building_projects", {})
	for site: String in jobs:
		for building: String in jobs[site]:
			var job: Dictionary = jobs[site][building]
			var days := maxi(1, int(job.days))
			var paused := bool(job.get("paused",false))
			_add("b/%s/%s" % [site,building], 1, building, site,
				-1 if paused else maxi(0,days-int(job.progress)), float(job.progress)/days,
				"Construction paused until control is restored." if paused else "")
	for job: Dictionary in Training.orders(view.get("military", {})):
		var key := "r/%s/%s/%s/%s" % [job.province,job.unit,job.get("queued_day",0),job.get("reinforce_army","")]
		var suffix := 1
		while _by_key.has(key + "/" + str(suffix)): suffix += 1
		var amount := int(job.get("remaining",1))
		_add(key + "/" + str(suffix), 2, str(job.name) + (" ×%d" % amount if amount > 1 else ""), str(job.province),
			-1 if job.waiting or not job.reason.is_empty() else int(job.eta), float(job.progress),
			str(job.reason),bool(job.waiting),"",amount)
	for unit: Dictionary in view.get("armies", []):
		if unit.get("owner") != view.player_tag: continue
		var route: Dictionary = unit.get("travel", {})
		if route.is_empty(): continue
		var fight: bool = route.get("battle_forecast","") == "expected"
		var target := str(route.get("expected_battle_target","") if fight else route.destination)
		var days: Variant = route.get("expected_battle_days_remaining" if fight else "days_remaining")
		var title := str(unit.get("name",unit.id))
		if fight: title = "Battle likely · " + title
		elif route.get("returning",false): title = "Returning · " + title
		_add("m/" + str(unit.id), 3, title, target, -1 if days == null else int(days),
			float(route.get("progress",0)), "March interrupted." if route.get("paused",false) else "",false,str(unit.id))

	for row: Dictionary in view.get("rebellion_watch",[]):
		var remaining:=int(row.get("enforce_days",-1))
		var fraction:=clampf(1.0-float(remaining)/360.0,0,1) if row.active and remaining>=0 else (0.0 if row.active else float(row.progress)/100.)
		_add("v/"+str(row.province),4,preload("res://ui/revolts_panel.gd").title(app,row),str(row.province),remaining,fraction)
		_orders[-1]["revolt_progress"]=float(row.progress);_orders[-1]["active_revolt"]=bool(row.active)
		_orders[-1]["revolt_demand"]=str(row.get("demand","Above 55 unrest, rebellion progress grows daily. At 100%, rebels rise."))
		if row.active and remaining>=0:_orders[-1]["revolt_demand"]+="\nEnforcement in %d days of continued occupation."%remaining

func refresh(view: Dictionary, generation: int) -> void:
	if view.get("id","") != "japan_1400":
		hide()
		return
	visible = not app.world_map.borders_only
	if generation != _generation:
		_generation = generation
		body.hide()
		_day = -1
		_selected = 0
		scroll.scroll_vertical = 0
		watch.set_pressed_no_signal(false)
		reset_size()
	var previous := _by_key
	_read(view)
	if watch.button_pressed and _day >= 0 and _day < int(view.day):
		for key: String in previous:
			var old: Dictionary = previous[key]
			if int(old.kind)==4:continue
			var current: Dictionary = _by_key.get(key,{})
			if current.is_empty() or current.quantity < old.quantity or (current.blocked and not old.blocked):
				watch.set_pressed_no_signal(false)
				app._pause_clock()
				app._resume_after_event = false
				app._message("Order update · %s · %s" % [old.title,_location(old.province)])
				break
	_day = int(view.day)
	watch.disabled = _orders.is_empty()
	if watch.disabled: watch.set_pressed_no_signal(false)
	_caption()
	if body.visible: _render()

func _row(index: int) -> Button:
	if index < _rows.size(): return _rows[index]
	var button := Button.new()
	button.focus_mode = Control.FOCUS_NONE
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	button.custom_minimum_size.y = 56
	button.add_theme_stylebox_override("normal",Plates.plate("#122730","#385059",1))
	button.add_theme_stylebox_override("hover",Plates.plate("#263f47","#e1bd79",1))
	var line := HBoxContainer.new()
	line.name = "Line"
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	button.add_child(line)
	line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT,Control.PRESET_MODE_MINSIZE,7)
	var marks := HBoxContainer.new()
	marks.name = "Marks"
	marks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.add_child(marks)
	for kind in range(1,5): marks.add_child(Art.icon(SYMBOLS[kind],21))
	var info := VBoxContainer.new()
	info.name = "Info"
	info.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info.add_theme_constant_override("separation", 0)
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.add_child(info)
	for field: String in ["Title","Place","Time"]:
		var label := Label.new()
		label.name = field
		label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		label.add_theme_font_size_override("font_size", 14 if field == "Place" else 16)
		label.add_theme_color_override("font_color",Color("#b3c9c7") if field == "Place" else Art.INK)
		if field == "Time":
			label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			label.custom_minimum_size.x = 56
			line.add_child(label)
		else: info.add_child(label)
	var bar := ColorRect.new()
	bar.name = "Progress"
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	button.add_child(bar)
	bar.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	bar.offset_top = -4
	bar.offset_bottom = -2
	button.pressed.connect(_activate.bind(button))
	list.add_child(button)
	_rows.append(button)
	return button

func _render() -> void:
	var counts := [_orders.size(),0,0,0,0]
	var shown: Array[Dictionary] = []
	var issues := 0
	for entry: Dictionary in _orders:
		counts[entry.kind] += 1
		if _selected == 0 or entry.kind == _selected:
			shown.append(entry)
			if entry.blocked: issues += 1
	for i in filters.get_child_count():
		var tab: Button = filters.get_child(i)
		tab.set_pressed_no_signal(_selected == i)
		tab.text = TABS[i]
		tab.tooltip_text = "%s · %d orders" % [TABS[i],counts[i]]
	empty.visible = shown.is_empty()
	empty.text = ["No active orders. Use Build, Recruit or send a field army to another province.",
		"No construction in progress. Select a province and open Buildings.",
		"No units in training. Choose Recruitment in a province you control.",
		"No armies on the move. Select an army and right-click its destination.",
		"No active revolts or provinces with high unrest."][_selected]
	summary.text = "%d listed   ·   %d held   ·   Select to locate" % [shown.size(),issues]
	shown.sort_custom(func(a: Dictionary,b: Dictionary) -> bool:
		if a.blocked != b.blocked: return a.blocked
		if (a.eta<0) != (b.eta<0): return b.eta<0
		if a.eta != b.eta: return a.eta<b.eta
		return a.id<b.id)
	for index in shown.size():
		var entry: Dictionary = shown[index]
		var button := _row(index)
		button.show()
		button.set_meta("order_id",entry.id)
		var place := _location(entry.province)
		var status := (("%dd"%entry.eta if entry.eta>=0 else "Active") if entry.get("active_revolt",false) else "%.1f%%"%float(entry.get("revolt_progress",0))) if entry.kind==4 else ("%dd" % entry.eta if entry.eta>=0 else ("Queue" if entry.waiting else "Held"))
		var color := Color("#ed9479") if entry.blocked else Color(COLORS[entry.kind])
		var line := button.get_node("Line")
		for emblem in line.get_node("Marks").get_children(): emblem.visible = emblem.get_index()+1 == entry.kind
		line.get_node("Info/Title").text = entry.title
		line.get_node("Info/Place").text = place
		line.get_node("Time").text = status
		line.get_node("Time").add_theme_color_override("font_color", color)
		var bar: ColorRect = button.get_node("Progress")
		bar.anchor_right = entry.progress
		bar.color = color
		var hint := ["", "Days until construction finishes.", "Days until the next regiment, at current supply.", "Estimated days to destination or contact. Bar shows the current leg.",str(entry.get("revolt_demand",""))][entry.kind] as String
		if entry.blocked: hint = entry.reason
		if entry.waiting: hint = "Waiting for a free training slot."
		button.tooltip_text = "%s · %s · %s\n%s" % [entry.title,place,status,hint]
		button.accessibility_name = button.tooltip_text
	for i in range(shown.size(),_rows.size()): _rows[i].hide()
	_resize.call_deferred()

func _activate(button: Button) -> void:
	app._after_day(self,_locate.bind(str(button.get_meta("order_id")),_generation))

func _locate(key: String, generation: int) -> void:
	if generation!=_generation or not _by_key.has(key) or not app.state.get("events",[]).is_empty(): return
	var entry: Dictionary = _by_key[key]
	if entry.kind == 3:
		var army: Dictionary = app._player_army(entry.army)
		if army.is_empty(): return
		app._select_army(entry.army,false)
		app.world_map.focus_province(army.province)
	elif app.state.territory_owner.get(entry.province) == app.state.player_tag:
		app._select_province(entry.province)
		app._quick_bar._province_page(PAGE[entry.kind])
		app.world_map.focus_province(entry.province)

