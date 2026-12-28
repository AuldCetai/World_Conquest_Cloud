extends TabContainer
const Chart = preload("res://ui/share_chart.gd")
const Native = preload("res://ui/native_campaign.gd")
const Art = preload("res://ui/economy_style.gd")
const Ink = preload("res://ui/title_style.gd")
const LEVELS := ["Hostile", "Discriminated", "Neutral", "Accepted", "Integrated", "Primary"]
const FAITH_TIP := "Unity is weighted by population. Provinces with at least 50% national faith avoid religious penalties. Below 50%, the shortfall affects unrest, production, tax and authority."
const TOLERANCE_TIP := "Each point of tolerance removes 10% of baseline religious unrest. At -5 the full penalty applies. At +5 it disappears."

func configure(app: Control, result: Dictionary) -> void:
	custom_minimum_size = Vector2(580, 280)
	var nation: Dictionary = result.get("nation", {})
	var people := 0.0
	for entry: Dictionary in nation.get("cultures", {}).values():
		people += float(entry.get("population", 0))
	for group: String in ["cultures", "religions"]:
		var cultures := group == "cultures"
		var page := VBoxContainer.new()
		page.name = group.capitalize()
		page.add_theme_constant_override("separation", 4)
		add_child(page)
		var shares: Dictionary = result.get(group, {})
		var names := shares.keys()
		names.sort_custom(func(a: String, b: String) -> bool:
			return a < b if shares[a] == shares[b] else shares[a] > shares[b])
		var ordered := {}
		for key: String in names:
			if float(shares[key]) > 0: ordered[key] = shares[key]
		var chart := Chart.new()
		chart.configure_national(ordered, roundi(people))
		page.add_child(chart)
		_summary(chart, nation, ordered, cultures)
		var header := _row(page, -1)
		_cell(header, "Culture" if cultures else "Religion", 0, true)
		if cultures:
			_cell(header, "Status", 148, true)
			_cell(header, "Population", 112, true, HORIZONTAL_ALIGNMENT_RIGHT)
		_cell(header, "Share", 110, true, HORIZONTAL_ALIGNMENT_RIGHT)
		_cell(header, "Acceptance" if cultures else "Policy", 120 if cultures else 180, true, HORIZONTAL_ALIGNMENT_CENTER)
		for index in chart.slices.size():
			var slice: Dictionary = chart.slices[index]
			var key: String = slice.name
			var share := float(ordered[key])
			var row := _row(page, index)
			var identity := _box(row, 0)
			var chip := ColorRect.new()
			chip.color = slice.color
			chip.custom_minimum_size = Vector2(6, 24)
			chip.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			identity.add_child(chip)
			var caption := _cell(identity, key, 0)
			caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			_tip(caption, "%s   %.2f%%" % [key, share])
			if cultures:
				var status := _status(nation, key)
				var state_row := _box(row, 148)
				var icon := TextureRect.new()
				icon.texture = app._texture("res://Assets/ui/culture_status/" + status.to_lower() + ".png")
				icon.custom_minimum_size = Vector2(23, 23)
				icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
				icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
				icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
				state_row.add_child(icon)
				_cell(state_row, status, 0)
				_tip(state_row, "%s   ·   %s\n%s" % [key, status, "  ›  ".join(LEVELS)])
				var amount := roundi(float(nation.get("cultures", {}).get(key, {}).get("population", 0)))
				_cell(row, Chart.count_text(amount), 112, false, HORIZONTAL_ALIGNMENT_RIGHT)
			var ratio := _cell(row, "%.2f%%" % share, 110, false, HORIZONTAL_ALIGNMENT_RIGHT)
			ratio.add_theme_color_override("font_color", Ink.GOLD)
			_tip(ratio, "Share of the national population that belongs to this group.")
			if cultures:
				var actions := _box(row, 120)
				for delta: int in [-1, 1]:
					_acceptance_button(app, actions, key, _status(nation, key), share, delta)
			else:
				var policy := _box(row, 180)
				var current: bool = key == nation.get("primary_religion")
				var button: Button = app._button(policy, "National religion" if current else "Adopt faith", func():
					await app._act("state_religion", {"religion": key})
					_rebuild(app, 1))
				button.add_theme_font_size_override("font_size", 16)
				button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
				button.disabled = current or share <= 50.0
				button.tooltip_text = "Already the national religion." if current else ("Requires more than 50% of the population." if button.disabled else "Adopt %s as the national religion." % key)
				button.accessibility_name = key + "  " + button.tooltip_text
		if ordered.is_empty():
			_cell(_row(page, 0), "No population recorded", 0)

func _status(nation: Dictionary, key: String) -> String:
	return "Primary" if key == nation.get("primary_culture") else str(nation.get("culture_acceptance", {}).get(key, "Neutral"))

func _summary(chart: Control, nation: Dictionary, shares: Dictionary, cultures: bool) -> void:
	if cultures:
		var primary := str(nation.get("primary_culture", "Unknown"))
		var included := 0.0
		for key: String in shares:
			if _status(nation, key) in ["Primary", "Integrated", "Accepted"]: included += float(shares[key])
		_stat(chart, false, "Primary culture", primary, "%.2f%% of the population" % shares.get(primary, 0.0),
			"An Integrated culture can become Primary with more than 50% of the national population.")
		_stat(chart, true, "Accepted population", "%.2f%%" % included, "%d cultures" % shares.size() if shares.size() != 1 else "1 culture",
			"Includes Primary, Integrated and Accepted cultures. The count covers every culture in your country.")
	else:
		var state_faith := str(nation.get("primary_religion", "Unknown"))
		var unity := _stat(chart, false, "National religion", state_faith, "Religious unity  %.1f%%" % nation.get("religious_unity", 100), FAITH_TIP)
		unity.name = "ReligiousUnity"
		_stat(chart, true, "Authority", "%.1f" % nation.get("authority", 100),
			"Heretic tolerance  %+.1f\nHeathen tolerance  %+.1f" % [nation.get("heretic_tolerance", -5), nation.get("heathen_tolerance", -5)], TOLERANCE_TIP)

func _stat(chart: Control, right: bool, heading: String, value: String, detail: String, hint: String) -> Label:
	var center := CenterContainer.new()
	chart.add_child(center)
	center.anchor_left = 0.68 if right else 0.01
	center.anchor_right = 0.99 if right else 0.32
	center.anchor_bottom = 1.0
	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation", 7)
	center.add_child(stack)
	var label := Art.label(heading, 17, Ink.GOLD)
	stack.add_child(label)
	var number := Art.label(value, 21, Ink.IVORY, true)
	number.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	stack.add_child(number)
	var copy := Art.label(detail, 16, Color("#cbd4ca"))
	stack.add_child(copy)
	for item: Label in [label, number, copy]:
		item.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	# Keep space for long multi-word faith names as the dialog resizes.
	var fit := func(): stack.custom_minimum_size.x = maxf(160.0, center.size.x - 6.0)
	center.resized.connect(fit)
	fit.call()
	_tip(center, hint)
	return copy

func _tip(control: Control, text: String) -> void:
	control.mouse_filter = Control.MOUSE_FILTER_PASS
	control.tooltip_text = text

func _row(page: Control, index: int) -> HBoxContainer:
	var bg := PanelContainer.new()
	var fill := "#26353c" if index == -1 else ("#13232a" if index % 2 == 0 else "#1c2b31")
	var style := Ink.plate(fill, "#977541" if index == -1 else "#354044", 1, 4)
	style.content_margin_left = 12
	style.content_margin_right = 12
	bg.add_theme_stylebox_override("panel", style)
	page.add_child(bg)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	row.custom_minimum_size.y = 28 if index < 0 else 40
	bg.add_child(row)
	return row

func _box(row: Control, width: int) -> HBoxContainer:
	var box := HBoxContainer.new()
	box.custom_minimum_size.x = width
	box.add_theme_constant_override("separation", 8)
	if width == 0: box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	else: box.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_child(box)
	return box

func _cell(row: Control, title: String, width: int, heading: bool = false, alignment: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var label := Art.label(title, 16 if heading else 17, Ink.GOLD if heading else Art.INK, heading)
	label.custom_minimum_size.x = width
	label.horizontal_alignment = alignment
	if width == 0: label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(label)
	return label

func _acceptance_button(app: Control, actions: Control, key: String, status: String, share: float, delta: int) -> void:
	var button: Button = app._button(actions, "−" if delta < 0 else "+", _change.bind(app, key, delta))
	button.custom_minimum_size = Vector2(44, 36)
	var next := LEVELS.find(status) + delta
	var reason := ""
	if status == "Primary": reason = "To replace your Primary culture, promote another Integrated culture."
	elif next < 0: reason = "Hostile is the lowest acceptance level."
	elif next == 5 and share <= 50.0: reason = "Promotion to Primary requires more than 50% of the population."
	button.disabled = not reason.is_empty()
	button.tooltip_text = reason if button.disabled else "%s   ·   %s → %s\nThe national cooldown applies after a change." % [key, status, LEVELS[next]]
	button.accessibility_name = ("Lower " if delta < 0 else "Raise ") + key + " acceptance. " + button.tooltip_text

func _change(app: Control, key: String, delta: int) -> void:
	await app._act("culture_status", {"culture": key, "direction": delta})
	_rebuild(app, 0)

func _rebuild(app: Control, selected: int) -> void:
	if not is_inside_tree() or is_queued_for_deletion(): return
	for page: Node in get_children():
		remove_child(page)
		page.queue_free()
	configure(app, Native.invoke("society"))
	current_tab = selected
