extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var target := ""
var reasons: OptionButton
var goals: OptionButton
var preview: Label
var calls: VBoxContainer
var confirm: Button
var selected_allies: Array = []
var choices: Dictionary = {}
var latest: Dictionary = {}

func configure(controller: Control, tag: String) -> void:
	app = controller
	target = tag
	choices = Native.invoke("war_options", {"country": tag}).get("options", {})
	app._label(self, "Casus belli")
	reasons = OptionButton.new()
	add_child(reasons)
	for key: String in choices:
		reasons.add_item(choices[key].get("name", key))
		reasons.set_item_metadata(reasons.item_count - 1, key)
	app._label(self, "War goal")
	goals = OptionButton.new()
	add_child(goals)
	preview = app._label(self)
	preview.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	calls = VBoxContainer.new()
	add_child(calls)
	confirm = app._button(self, "Declare War", _declare)
	confirm.name = "ConfirmDeclaration"
	reasons.item_selected.connect(func(_index: int): app._after_day(self, _set_goals))
	goals.item_selected.connect(func(_index: int): app._after_day(self, _refresh))
	_set_goals()

func _set_goals() -> void:
	goals.clear()
	if reasons.selected >= 0:
		for goal: Array in choices[reasons.get_item_metadata(reasons.selected)].get("goals", []):
			var label := str(goal[0]).capitalize()
			if goal.size() > 1 and goal[1] != null:
				label += " - " + str(app.map_catalog.provinces.get(goal[1], {}).get("name", goal[1]))
			goals.add_item(label)
			goals.set_item_metadata(goals.item_count - 1, goal)
	_refresh()

func _payload() -> Dictionary:
	return {"country": target, "casus_belli": reasons.get_item_metadata(reasons.selected),
		"goal": goals.get_item_metadata(goals.selected), "allies": selected_allies.duplicate()}

func _refresh() -> void:
	for child: Node in calls.get_children():
		calls.remove_child(child)
		child.queue_free()
	confirm.disabled = reasons.selected < 0 or goals.selected < 0
	if confirm.disabled:
		preview.text = "No valid war goal is available."
		return
	latest = Native.invoke("war_preview", _payload())
	confirm.disabled = not latest.get("valid", false)
	preview.text = "Stability cost: %d\nExpected strength: %d versus %d\n%s" % [latest.get("cost", 0),
		latest.get("attack_strength", 0), latest.get("defense_strength", 0), latest.get("reason", "")]
	if latest.get("breaking_alliance", false): preview.text += "\nThis declaration breaks your alliance."
	for side: String in ["attackers", "defenders"]:
		app._label(calls, side.capitalize() + " (subjects included)")
		var flags := HFlowContainer.new()
		calls.add_child(flags)
		for tag: String in latest.get(side, []): app._nation_flag(flags, tag)
	app._label(calls, "Call allies")
	for tag: String in latest.get("calls", {}):
		var toggle := CheckButton.new()
		toggle.text = str(app.state.countries.get(tag, {}).get("name", tag))
		toggle.button_pressed = tag in selected_allies
		toggle.disabled = not str(latest.calls[tag]).is_empty() and tag not in selected_allies
		toggle.tooltip_text = "Will accept" if not toggle.disabled else str(latest.calls[tag])
		calls.add_child(toggle)
		toggle.toggled.connect(func(enabled: bool):
			if enabled and tag not in selected_allies: selected_allies.append(tag)
			elif not enabled: selected_allies.erase(tag)
			app._after_day(self, _refresh))
	for tag: String in latest.get("defensive_calls", {}):
		app._label(calls, "Defensive call: %s - %s" % [tag, "will join" if str(latest.defensive_calls[tag]).is_empty() else str(latest.defensive_calls[tag])])

func _declare() -> void:
	_refresh()
	if confirm.disabled: return
	await app._act("declare_war", _payload())
	if app.state.get("id","") == "japan_1400" and app._at_war_with(target) and get_window() is AcceptDialog:
		get_window().hide()
		get_window().queue_free()
