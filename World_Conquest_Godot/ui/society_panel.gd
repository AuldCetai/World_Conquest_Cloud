extends TabContainer
const Chart = preload("res://ui/share_chart.gd")
const Native = preload("res://ui/native_campaign.gd")

func configure(app: Control, result: Dictionary) -> void:
	custom_minimum_size = Vector2(580, 280)
	for group: String in ["cultures", "religions"]:
		var page := VBoxContainer.new()
		page.name = group.capitalize()
		add_child(page)
		var chart := Chart.new()
		chart.configure(result.get(group, {}))
		page.add_child(chart)
		var grid := GridContainer.new()
		grid.columns = 4 if group == "cultures" else 3
		grid.add_theme_constant_override("h_separation", 14)
		grid.add_theme_constant_override("v_separation", 7)
		page.add_child(grid)
		for heading: String in (["Culture / status", "Development", "Share", "Acceptance"] if group == "cultures" else ["Religion", "Share", "Policy"]): app._label(grid, heading)
		var nation: Dictionary = result.get("nation", {})
		for name: String in result.get(group, {}):
			var caption := name
			if group == "cultures": caption += " / " + ("Primary" if name == nation.get("primary_culture") else str(nation.get("culture_acceptance", {}).get(name, "Neutral")))
			var label: Label = app._label(grid, caption)
			label.add_theme_color_override("font_color", Chart.color_for(name))
			if group == "cultures": app._label(grid, "%.2f" % nation.get("cultures", {}).get(name, {}).get("development", 0))
			app._label(grid, "%.2f%%" % result[group][name])
			var actions := HBoxContainer.new()
			grid.add_child(actions)
			if group == "cultures":
				for delta: int in [-1, 1]: app._button(actions, "−" if delta < 0 else "+", func(): _change(app, name, delta))
			else: app._button(actions, "State religion", func(): app._act("state_religion", {"religion": name}))

func _change(app: Control, name: String, delta: int) -> void:
	await app._act("culture_status", {"culture": name, "direction": delta})
	var current := current_tab
	for page: Node in get_children():
		remove_child(page)
		page.queue_free()
	configure(app, Native.invoke("society"))
	current_tab = current
