extends VBoxContainer
## A single bilateral editor. Monthly amounts use a fixed treaty duration.
const Native = preload("res://ui/native_campaign.gd")
var widgets: Dictionary = {}
var result: Dictionary
var host: Control
var target: String
var message: Label
var _syncing := false

func configure(app: Control, opponent: String, data: Dictionary, dialog: AcceptDialog) -> void:
	host = app; target = opponent; result = data
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 20)
	add_child(columns)
	for payer: String in [target, str(host.state.player_tag)]:
		var side := VBoxContainer.new()
		side.custom_minimum_size = Vector2(350, 0)
		side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		columns.add_child(side)
		host._label(side, "Demands" if payer == target else "Concessions")
		host._label(side, str(host.state.countries.get(payer, {}).get("name", payer)))
		var scroll := ScrollContainer.new()
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		scroll.custom_minimum_size = Vector2(350, 280)
		scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
		side.add_child(scroll)
		var list := VBoxContainer.new()
		list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(list)
		var fields := {"provinces": {}, "return_cores": {}, "liberate": []}
		widgets[payer] = fields
		for field: String in ["gold", "reparations"]:
			var row := HBoxContainer.new()
			list.add_child(row)
			var label: Label = host._label(row, "Gold" if field == "gold" else "Gold / month")
			label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			var spin := SpinBox.new()
			spin.name = field.capitalize().replace(" ", "")
			spin.step = 1
			spin.tooltip_text = "Available treasury, reserving the first monthly payment" if field == "gold" else "Available monthly net income after outgoing payments, tribute and leader upkeep; also limited by treasury"
			row.add_child(spin); fields[field] = spin
			host._button(row, "Max", func(): spin.value = spin.max_value)
			spin.value_changed.connect(func(_value): _sync_limits(payer))
		host._label(list, "Monthly payments: %d months" % int(result.limits[payer].payment_months))
		var receiver: String = host.state.player_tag if payer == target else target
		host._label(list, "Provinces")
		for id: String in host.state.territory_owner:
			if host.state.territory_owner[id] != payer or host.map_catalog.provinces[id].water: continue
			if host.state.territory_controller[id] != receiver and not (payer == target and result.get("unconditional", false)): continue
			var check := CheckBox.new()
			check.text = host.map_catalog.provinces[id].name
			check.clip_text = true
			check.tooltip_text = check.text
			fields.provinces[id] = check; list.add_child(check)
		var cores: Dictionary = result.get("opponent_cores" if payer == target else "player_cores", {})
		for tag: String in cores.get("returns", {}):
			var check := CheckBox.new()
			check.text = "Return cores to " + str(host.state.countries.get(tag, {}).get("name", tag))
			check.clip_text = true; check.tooltip_text = check.text
			fields.return_cores[tag] = check; list.add_child(check)
		if not cores.get("dormant", {}).is_empty():
			var check := CheckBox.new()
			check.text = "Release eligible nations"
			fields.release_all = check; fields.liberate = cores.dormant.keys(); list.add_child(check)
		_sync_limits(payer)
	message = host._label(self, "730-day truce")
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var actions := HBoxContainer.new()
	add_child(actions)
	host._button(actions, "Preview Terms", func():
		var preview := Native.invoke("peace_preview", {"offer": prepare()})
		message.text = str(preview.get("explanation", preview.get("message", ""))))
	host._button(actions, "Send Terms", func():
		var commit := Native.invoke("peace_commit", {"offer": prepare()})
		message.text = str(commit.get("message", commit.get("explanation", "")))
		if commit.get("ok", false):
			host._render_state(Native.invoke("snapshot"))
			host._peace_completed(target)
			dialog.queue_free())

func _sync_limits(payer: String) -> void:
	if _syncing: return
	_syncing = true
	var fields: Dictionary = widgets[payer]
	var limits: Dictionary = result.limits[payer]
	fields.gold.max_value = maxf(0, float(limits.max_gold) - fields.reparations.value)
	fields.reparations.max_value = maxf(0, minf(float(limits.max_reparations), float(limits.max_gold) - fields.gold.value))
	_syncing = false

func prepare() -> Dictionary:
	var offer: Dictionary = result.offer.duplicate(true)
	offer.truce_days = 730
	for payer: String in widgets:
		var terms: Dictionary = offer.concessions[payer]
		var fields: Dictionary = widgets[payer]
		terms.gold = int(fields.gold.value)
		terms.reparations = int(fields.reparations.value)
		terms.months = int(result.limits[payer].payment_months) if terms.reparations > 0 else 0
		for key: String in ["provinces", "return_cores"]:
			for selected: String in fields[key]:
				if fields[key][selected].button_pressed: terms[key].append(selected)
		if fields.has("release_all") and fields.release_all.button_pressed: terms.liberate = fields.liberate
	return offer
