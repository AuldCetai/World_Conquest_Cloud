extends RefCounted
## Shared presentation only. All profits, road bonuses and capacity come from Native.
const Style = preload("res://ui/economy_style.gd")

static func merchant_text(summary: Dictionary) -> String:
	return "Merchants: %d / %d used · %d free" % [int(summary.get("routes", 0)) + int(summary.get("tasks", 0)), int(summary.get("max", 0)), int(summary.get("available", 0))]


static func signed_money(value: float) -> String:
	if value == 0.0: return "0.00"
	if absf(value) < 0.005: return "−<0.01" if value < 0.0 else "+<0.01"
	return "%+.2f" % value


static func exact(record: Dictionary, key: String) -> float:
	return float(record.get(key + "_exact", record.get(key, 0.0)))


static func profit_color(value: float) -> Color:
	return Style.POSITIVE if value > 0.0 else Style.NEGATIVE if value < 0.0 else Style.INK


static func potential_control(record: Dictionary) -> Control:
	var panel := Style.panel("section")
	panel.theme = Style.make_theme()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var lines := VBoxContainer.new()
	lines.mouse_filter = Control.MOUSE_FILTER_IGNORE
	lines.add_theme_constant_override("separation", 3)
	panel.add_child(lines)
	for text: String in potential_tooltip(record).split("\n"):
		var color := Style.INK
		if text.begins_with("Your expected share:"): color = profit_color(exact(record, "forecast_player_profit"))
		elif text.begins_with("Your paved-road extra:"): color = profit_color(exact(record, "forecast_player_road_bonus_income"))
		elif text.begins_with("BLOCKED:") or text.begins_with("No free merchant."): color = Style.NEGATIVE
		var label := Style.label(text, 17, color)
		label.custom_minimum_size.x = 630
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		lines.add_child(label)
	return panel


static func merchant_tooltip(summary: Dictionary) -> String:
	return "Shared merchant pool: %d active route(s), %d task(s), %d free of %d.\nOne active route reserves one merchant. Switching a route releases its previous assignment.\nCapacity comes from the base Agent Corps and explicit bonuses. Population grants no extra merchants." % [int(summary.get("routes",0)),int(summary.get("tasks",0)),int(summary.get("available",0)),int(summary.get("max",0))]


static func road_text(record: Dictionary) -> String:
	if not record.get("road_available", false):
		return "No land road"
	return "+%.1f%% · %.0f%% paved" % [float(record.get("road_bonus_percent", 0.0)), float(record.get("road_paved_fraction", 0.0)) * 100.0]


static func _historic(lines: PackedStringArray, record: Dictionary) -> void:
	if not record.has("historic_name"): return
	lines.append("%s · %s" % [record.historic_name, record.get("historic_status","")])
	if record.has("historic_ports"): lines.append("Ports  %s" % str(record.historic_ports))
	if record.has("historic_freight_pct"):
		lines.append("Freight −%.0f%% · Risk −%.1f%% (included)" % [record.historic_freight_pct, record.historic_risk_pct])

static func potential_tooltip(record: Dictionary) -> String:
	if not record.get("candidate_available", false):
		return "Live destination forecast is unavailable. Refresh to request it."
	var lines := PackedStringArray(["IF SELECTED: 100% of this source's exports go to this destination;", "other sources stay unchanged."])
	_historic(lines, record)
	if record.get("blocked", false): lines.append("BLOCKED: war, occupation or a route blockade prevents traffic. This route cannot be activated now.")
	if record.has("forecast_player_profit"):
		lines.append("Your expected share: %s gold/month." % signed_money(exact(record, "forecast_player_profit")))
		lines.append("Your paved-road extra: %s gold/month (included above)." % signed_money(exact(record, "forecast_player_road_bonus_income")))
	else:
		lines.append("Your expected share is not available in this snapshot.")
	lines.append("Source node profit: %s (income %.2f − cost %.2f) gold/month." % [signed_money(float(record.get("forecast_profit", 0.0))), float(record.get("forecast_income", 0.0)), float(record.get("forecast_cost", 0.0))])
	lines.append("Your share is your ownership fraction of the source region's positive")
	lines.append("net production value, before country tax, budget and estate modifiers.")
	if record.get("road_available", false):
		lines.append("Paved-road bonus: +%.2f%% · %.2f / %.2f road units paved (%.1f%%)." % [float(record.get("road_bonus_percent", 0.0)), float(record.get("road_paved_length", 0.0)), float(record.get("road_total_length", 0.0)), 100.0 * float(record.get("road_paved_fraction", 0.0))])
		if record.has("road_upgrade_bonus_percent"):
			lines.append("Natural paving and surface bonus +%.2f%% · Post Roads and Imperial Highways +%.2f%%. Only the land distance counts." % [record.get("road_paving_bonus_percent",0.),record.road_upgrade_bonus_percent])
	else:
		lines.append("No connected land road: paved-road bonus +0%.")
	if record.get("forecast_requires_merchant", false):
		lines.append("Reserves one merchant." if record.get("merchant_available", false) else "No free merchant. Switch an existing route or free a merchant task first.")
	return "\n".join(lines)


static func actual_tooltip(record: Dictionary) -> String:
	var lines := PackedStringArray(["CURRENT ROUTE · %s" % ("Paused: merchant capacity limit" if record.get("merchant_limited", false) else "Active" if record.get("active", false) else "Inactive")])
	_historic(lines, record)
	lines.append("Your current share: %s gold/month; paved-road extra %s (included)." % [signed_money(exact(record, "player_profit")), signed_money(exact(record, "player_road_bonus_income"))])
	lines.append("Source node profit: %s gold/month. %s." % [signed_money(float(record.get("profit", 0.0))), road_text(record)])
	lines.append("Before country tax, budget and estate modifiers. The source market centre's legal owner controls the route.")
	return "\n".join(lines)
