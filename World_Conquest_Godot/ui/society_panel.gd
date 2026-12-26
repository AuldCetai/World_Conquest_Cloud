extends TabContainer
const Chart = preload("res://ui/share_chart.gd")
const Native = preload("res://ui/native_campaign.gd")

func configure(app: Control, result: Dictionary) -> void:
	custom_minimum_size = Vector2(580, 280)
	for group: String in ["cultures", "religions"]:
		var page := VBoxContainer.new()
		page.name = group.capitalize()
		add_child(page)
		if group == "religions":
			var nation: Dictionary = result.get("nation", {})
			var identity: Label = app._label(page, "National religion: %s\nReligious unity %.1f%% | Authority %.1f\nHeretic tolerance %+.1f | Heathen tolerance %+.1f" % [nation.get("primary_religion", "Unknown"), nation.get("religious_unity", 100), nation.get("authority", 100), nation.get("heretic_tolerance", -5), nation.get("heathen_tolerance", -5)])
			identity.name = "ReligiousUnity"
			identity.tooltip_text = "Unity is population-weighted. At least 50% national faith removes local religious penalties; below that, unrest, production, tax and Authority penalties scale with the shortfall. Each tolerance point removes 10% of baseline religious unrest: -5 gives full effect, +5 removes it."
			identity.mouse_filter = Control.MOUSE_FILTER_STOP

		var chart := Chart.new()
		chart.configure(result.get(group, {}))
		page.add_child(chart)
		var grid := GridContainer.new()
		grid.columns = 5 if group == "cultures" else 3
		grid.add_theme_constant_override("h_separation", 14)
		grid.add_theme_constant_override("v_separation", 7)
		page.add_child(grid)
		for heading: String in (["Culture", "Status", "Population", "Share", "Acceptance"] if group == "cultures" else ["Religion", "Share", "Policy"]): app._label(grid, heading)
		var nation: Dictionary = result.get("nation", {})
		for name: String in result.get(group, {}):
			var caption := name
			var label: Label = app._label(grid, caption)
			label.add_theme_color_override("font_color", Chart.color_for(name))
			if group == "cultures":
				var status := "Primary" if name == nation.get("primary_culture") else str(nation.get("culture_acceptance", {}).get(name, "Neutral"))
				var state_row := HBoxContainer.new(); grid.add_child(state_row)
				var icon := TextureRect.new(); icon.texture = app._texture("res://Assets/ui/culture_status/" + status.to_lower() + ".png")
				icon.custom_minimum_size = Vector2(22,22); icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
				icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED; icon.tooltip_text = status
				state_row.add_child(icon); app._label(state_row,status)
			if group == "cultures": app._label(grid, str(roundi(float(nation.get("cultures", {}).get(name, {}).get("population", 0)))))
			app._label(grid, "%.2f%%" % result[group][name])
			var actions := HBoxContainer.new()
			grid.add_child(actions)
			if group == "cultures":
				for delta: int in [-1, 1]:
					var button: Button = app._button(actions, "-" if delta < 0 else "+", func(): _change(app, name, delta))
					var status := str(nation.get("culture_acceptance", {}).get(name, "Neutral"))
					button.disabled = name == nation.get("primary_culture") or (delta > 0 and status == "Integrated" and float(result[group][name]) <= 50.0)
					button.tooltip_text = "Six acceptance levels; only more than 50% of national population can become Primary. Existing cooldown applies."
			else:
				var button: Button = app._button(actions, "National religion", func():
					await app._act("state_religion", {"religion": name})
					_rebuild(app, 1))
				button.disabled = float(result[group][name]) <= 50.0 or name == nation.get("primary_religion")
				button.tooltip_text = "Requires more than 50% of national population. Provinces with at least 50% national faith have no religious penalties."

func _change(app: Control, name: String, delta: int) -> void:
	await app._act("culture_status", {"culture": name, "direction": delta})
	var current := current_tab
	for page: Node in get_children():
		remove_child(page)
		page.queue_free()
	configure(app, Native.invoke("society"))
	current_tab = current

func _rebuild(app: Control, selected: int) -> void:
	for page: Node in get_children():
		remove_child(page); page.queue_free()
	configure(app, Native.invoke("society"))
	current_tab = selected
