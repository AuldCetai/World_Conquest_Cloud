extends SceneTree
## Headless contract checks; the graphical hover audit additionally verifies the
## engine's actual tooltip popup over both the icon and text of all six stats.

const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0


func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures += 1
		printerr("FAIL ", message)


func _initialize() -> void:
	run.call_deferred()


func run() -> void:
	root.size = Vector2i(1280, 760)
	var app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var japan: Dictionary = app.scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	if not app.start_campaign(japan, "JASH"):
		printerr("FAIL real Japan campaign did not start")
		app.free()
		quit(1)
		return
	var labels: Array[Label] = [app.treasury_label, app.manpower_label, app.stability_label, app.prestige_label, app.infamy_label, app.corruption_label]
	var sign := RegEx.new()
	sign.compile("[+−-]\\d")
	for label: Label in labels:
		var group: Control = label.get_parent()
		var icon: Control = group.get_child(0)
		check(group.mouse_filter == Control.MOUSE_FILTER_PASS and icon.mouse_filter == Control.MOUSE_FILTER_IGNORE and label.mouse_filter == Control.MOUSE_FILTER_IGNORE,
			label.name + " icon and text share one hover hitbox")
		check(group.tooltip_text == label.text + "\n" + label.tooltip_text and group.tooltip_text.contains("This month so far") and group.tooltip_text.contains("Last completed month: not observed yet.") and sign.search(group.tooltip_text) != null,
			label.name + " first-month signed net is explicitly MTD, not a monthly rate")
	check(app.treasury_label.tooltip_text.contains("Last Finance settlement net:"), "Gold preserves available Finance settlement net")
	check(app.corruption_label.tooltip_text.contains("Projected monthly corruption:") and app.corruption_label.tooltip_text.contains("Administrative capacity:"), "Corruption preserves its separate projection and capacity detail")
	for attempt: int in range(100):
		if int(app.state.day) >= 32:
			break
		var response: Dictionary
		if not app.state.get("events", []).is_empty():
			response = Native.invoke("event", {"option": 0})
		else:
			response = Native.invoke("advance", {"days": 32 - int(app.state.day), "compact_snapshot": true})
		if not response.get("ok", false):
			printerr("FAIL advance: ", response)
			failures += 1
			break
		app._render_state(response)
	check(int(app.state.day) == 32, "normal calendar reaches February 1")
	for label: Label in labels:
		check(label.get_parent().tooltip_text.contains("Last completed month (Jan 1400):") and label.get_parent().tooltip_text.contains("This month so far (1 Feb – 1 Feb 1400):"),
			label.name + " separates completed month from current MTD after daily refresh")
	var military: Dictionary = app.state.military.duplicate(true)
	military.manpower_capacity = 100
	military.manpower = 93
	# The current campaign stores fractional recovery and its carry on the
	# country. Use a disposable country copy to check both sides of the cap.
	var original: Dictionary = app.state.countries[app.state.player_tag]
	var country: Dictionary = original.duplicate()
	country.manpower_daily_rate = 10.25
	country.manpower_recovery_credit = .75
	app.state.countries[app.state.player_tag] = country
	military.manpower_spent_today = 15
	military.manpower_queued = 25
	app._refresh_manpower(military)
	var tooltip: String = app.manpower_label.get_parent().tooltip_text
	check(tooltip.contains("Daily recovery  +10.25") and tooltip.contains("Next day  +7 people") and tooltip.contains("Spent today  −15") and tooltip.contains("Queued recruitment  −25 on completion") and tooltip.contains("Army size / limit"), "all existing manpower detail survives monthly enhancement")
	check(tooltip.contains("30-day recovery estimate  +7 (current cap; no spending/cap changes)"), "recovery estimate respects remaining reserve capacity")
	military.manpower = 100
	app._refresh_manpower(military)
	check(app.manpower_label.tooltip_text.contains("30-day recovery estimate  +0"), "full reserves never promise uncapped daily regen times 30")
	military.manpower = 80
	app._refresh_manpower(military)
	check(app.manpower_label.tooltip_text.contains("Next day  +11 people"), "fractional carry contributes once to daily recovery")
	app.state.countries[app.state.player_tag] = original
	var observer: String = app.state.hud_monthly_change.country
	app.state.hud_monthly_change.country = "OTHER"
	check(app._hud_monthly_lines("treasury") == PackedStringArray(["Monthly change: not observed yet."]), "stale observer delta is suppressed")
	app.state.hud_monthly_change.country = observer
	# Native legacy-save migration is covered by regression_hud_monthly.cpp.
	# Format its exact public contract here without round-tripping full integer
	# save fields through Godot's floating-point JSON parser.
	var legacy: Dictionary = app.state.duplicate(true)
	legacy.hud_monthly_change.last_closed = null
	legacy.hud_monthly_change.current.origin = "load"
	legacy.hud_monthly_change.current.from_day = legacy.day
	legacy.hud_monthly_change.current.from_date = legacy.date.duplicate()
	for field: String in legacy.hud_monthly_change.current.change:
		legacy.hud_monthly_change.current.change[field] = 0.0
	app._render_state(legacy)
	check(app.treasury_label.tooltip_text.contains("Since load (1 Feb – 1 Feb 1400): +0.00 gold") and app.treasury_label.tooltip_text.contains("Last completed month: not observed yet."), "legacy load contract labels zero as an observed since-load change")
	app.free()
	if failures == 0:
		print("PASS ", checks, " monthly HUD tooltip contract checks")
	quit(0 if failures == 0 else 1)
