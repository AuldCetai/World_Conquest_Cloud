extends SceneTree
## Audit-only probes; production scripts and DLL are not modified.
const Native = preload("res://ui/native_campaign.gd")

func _initialize() -> void:
	call_deferred("_audit")

func _audit() -> void:
	var result := {}
	var rules := Native.rules()
	var events := {"secret_objectives": [{"id": "expired_audit", "title": "Audit", "description": "Audit only",
		"requirements": {"past_date": "1399-12-31"}, "reward": {"treasury": 1}}], "global_events": [], "player_events": []}
	rules.event_rules_json = JSON.stringify(events)
	rules.map_json = FileAccess.get_file_as_string("res://data/scenarios/japan_1400/map.json")
	rules.country = "JASH"
	rules.seed = 235
	var started := Native.invoke("start", rules)
	if not started.get("ok", false):
		printerr(started)
		quit(1)
		return
	var saved := Native.invoke("save")
	result["expired_past_date_objective_completed"] = saved.state.events.objectives.JASH.completed
	result["campaign_date"] = started.date
	var before := int(started.military.manpower_daily)
	var changed := Native.invoke("government", {"government": "military_dictatorship"})
	var after := Native.invoke("snapshot")
	# Current snapshot is read-only. Pending notices also keep the defensive
	# advance fallback from changing the date if an older DLL lacks snapshot.
	if not after.get("ok", false):
		after = Native.invoke("advance", {"days": 1})
	result["government_change_ok"] = changed.get("ok", false)
	result["government_declared_manpower_bonus"] = after.countries.JASH.government.get("manpower_bonus", -1)
	result["manpower_daily_before"] = before
	result["manpower_daily_after"] = int(after.military.manpower_daily)
	result["expected_government_daily_bonus"] = 15
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(e): return e.id == "japan_1400")[0]
	if not app.start_campaign(scenario, "JASH"):
		printerr("Could not start selection probe")
		quit(1)
		return
	var own: Array = app.state.armies.filter(func(a): return a.owner == "JASH")
	if not own.is_empty():
		app._select_army(str(own[0].id))
		var province_ids: Array = app.map_catalog.provinces.keys()
		var other: String = str(province_ids.filter(func(p): return p != own[0].province)[0])
		app._select_province(other)
		result["province_selection_keeps_army_selected"] = not app.selected_army.is_empty()
	var file := FileAccess.open("res://reports/parity_probe.json", FileAccess.WRITE)
	file.store_string(JSON.stringify(result, "\t"))
	file.close()
	print("AUDIT OBSERVATIONS ", JSON.stringify(result))
	quit()
