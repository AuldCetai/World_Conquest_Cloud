extends RefCounted
const Native = preload("res://ui/native_campaign.gd")
const Style = preload("res://ui/economy_style.gd")
const Names = preload("res://ui/estate_names.gd")

static func estate_name(q: Dictionary) -> String:
	var kind := str(q.get("estate_kind", "estate"))
	var culture := str(q.get("estate_culture", ""))
	var title := Names.caption(culture, kind, kind.capitalize())
	return (culture + " " if str(q.get("estate", "")).begins_with("foreign_estates:") else "") + title

static func reward_text(q: Dictionary) -> String:
	var parts: Array[String] = ["Estate loyalty +%.0f" % q.get("loyalty_reward", 15)]
	for kind: String in q.get("reward", {}): parts.append("%s +%.2f" % [kind.capitalize(), q.reward[kind]])
	return "; ".join(parts)

static func _text(parent: Control, text: String) -> Label:
	var label := Style.label(text, 16)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(label)
	return label

static func _card(parent: Control, title: String) -> VBoxContainer:
	var frame := Style.panel("card")
	frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(frame)
	var body := VBoxContainer.new()
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	frame.add_child(body)
	_text(body, title).add_theme_color_override("font_color", Style.GOLD)
	return body

static func populate(app: Control, body: VBoxContainer, result: Dictionary, open_picker: Callable) -> void:
	var secret: Dictionary = result.get("secret_objective", {})
	var secret_card := _card(body, "Secret Objective")
	secret_card.name = "SecretObjective"
	if secret.is_empty(): _text(secret_card, "No secret objective assigned.")
	else:
		_text(secret_card, str(secret.get("title", "Secret Objective")) + (" - Completed" if secret.get("completed", false) else " - Active"))
		_text(secret_card, str(secret.get("description", "")))
		var rewards: Array[String] = []
		for key: String in secret.get("reward", {}):
			if secret.reward[key] is Dictionary:
				for resource: String in secret.reward[key]: rewards.append("%s: %s" % [resource.capitalize(), str(secret.reward[key][resource])])
			else: rewards.append("%s: %s" % [key.capitalize(), str(secret.reward[key])])
		_text(secret_card, "Rewards: " + "; ".join(rewards))
	var current: Dictionary = result.get("active", {})
	var quest_card := _card(body, "Estate Objective")
	quest_card.name = "CurrentEstateQuest"
	if current.is_empty():
		_text(quest_card, "No active Estate objective.")
		_text(quest_card, "Call Diet from Estates to review one request from each estate.")
	else:
		_text(quest_card, estate_name(current) + ": " + str(current.title))
		var progress := ProgressBar.new()
		progress.name = "QuestProgress"
		progress.value = float(current.get("progress", 0)) * 100.0
		quest_card.add_child(progress)
		_text(quest_card, "Deadline: %s. Started %s." % [preload("res://ui/campaign_date.gd").expires(int(current.deadline_day),app.state), preload("res://ui/campaign_date.gd").at_day(int(current.started_day),app.state)])
		_text(quest_card, "Success: " + reward_text(current))
		_text(quest_card, "Failure: Estate loyalty -%.0f; ruler legitimacy -%.0f." % [current.get("failure_loyalty", 15), current.get("failure_legitimacy", 10)])
	var history: Array = result.get("history", [])
	if not history.is_empty():
		var past := _card(body, "Past Estate objectives")
		for i in range(history.size() - 1, -1, -1):
			var q: Dictionary = history[i]
			_text(past, "%s - %s: %s (%s)" % [str(q.status).capitalize(), estate_name(q), q.title, preload("res://ui/campaign_date.gd").at_day(int(q.resolved_day),app.state)])

static func open_diet(app: Control, refresh: Callable) -> void:
	var previous := app.get_node_or_null("EstateDiet")
	if is_instance_valid(previous): previous.grab_focus(); return
	var result := Native.invoke("estate_quests")
	var body: VBoxContainer = app._dialog("Call Diet")
	var window: Window = body.get_meta("dialog")
	window.name = "EstateDiet"
	window.theme = Style.make_theme()
	body.custom_minimum_size.x = minf(640, app.get_window().get_visible_rect().size.x - 100)
	_text(body, "Accept one request. Cost: %.2f gold and %.2f prestige. One active objective; 365-day Diet cooldown. No charge until you accept." % [result.get("gold_cost", 25), result.get("prestige_cost", 5)])
	if not str(result.get("reason", "")).is_empty(): _text(body, str(result.reason))
	for q: Dictionary in result.get("offers", []):
		var frame := Style.panel("card"); body.add_child(frame)
		var row := HBoxContainer.new(); frame.add_child(row)
		var label := _text(row, estate_name(q) + " - " + str(q.title))
		label.add_theme_font_size_override("font_size", 14)
		var choose: Button = app._button(row, "Select", func():
			await app._act("estate_action", {"action":"diet", "quest":q.id})
			window.hide(); window.queue_free()
			if refresh.is_valid(): refresh.call())
		choose.name = "AcceptQuest"
		var requirement := str(q.title)
		if q.type == "development": requirement += " (total development %.2f -> %.2f)" % [q.baseline, q.goal]
		if q.type == "conversion": requirement += " (faith share %.2f%% -> %.2f%%)" % [q.baseline, q.goal]
		if q.type == "conquest": requirement += " (legal ownership required, occupation is insufficient)"
		choose.tooltip_text = "%s\nDeadline: %d days.\nSuccess: %s\nFailure: loyalty -%.0f; ruler legitimacy -%.0f.\nThe Diet cost is charged only on selection." % [requirement, q.duration_days, reward_text(q), q.failure_loyalty, q.failure_legitimacy]
		label.tooltip_text = choose.tooltip_text; label.mouse_filter = Control.MOUSE_FILTER_STOP

	app.PopupLayout.show_body(body)
