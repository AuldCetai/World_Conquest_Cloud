extends SceneTree

const Main = preload("res://ui/main.gd")
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0

func _initialize() -> void:
	call_deferred("run_checks")

func run_checks() -> void:
	verify_mock_actions()
	await verify_campaign_actions()
	print("%s %d core/claim UI checks" % ["FAIL" if failures else "PASS", checks])
	quit(1 if failures else 0)

func verify_mock_actions() -> void:
	var app = Main.new()
	var core := Button.new()
	var claim := Button.new()
	app._project_buttons = {"core": core, "claim": claim}
	app._update_project_actions()
	verify(core.disabled and claim.disabled, "no selection disables both project actions")
	app._update_project_actions({"project_actions": {
		"core": {"ok": false, "message": "Neutral land cannot be cored. Take ownership first."},
		"claim": {"ok": true, "message": "Fabricate a claim on this location."}}})
	verify(core.disabled and core.tooltip_text.contains("Neutral"), "neutral core action shows the native rejection reason")
	verify(not claim.disabled, "valid neutral-land claim stays enabled")
	app._update_project_actions({"project_actions": {
		"core": {"ok": true, "message": "Core this owned and controlled location."},
		"claim": {"ok": false, "message": "Cannot fabricate on own, subject or overlord land."}}})
	verify(not core.disabled and claim.disabled, "owned land uses authoritative core and claim permissions")
	app._update_project_actions({"ok": false, "message": "Unexplored"})
	verify(core.disabled and claim.disabled, "failed inspection clears old eligibility")
	core.free()
	claim.free()
	app.free()

func settle() -> void:
	for frame in 6:
		await process_frame

func verify_campaign_actions() -> void:
	# Japan has no habitable Neutral provinces. North America supplies genuine
	# neutral land already explored by AZTE, without altering a save or ownership.
	var entry: Dictionary = {}
	for candidate: Dictionary in Native.read_json("res://data/scenarios/index.json").get("scenarios", []):
		if candidate.get("id") == "north_america":
			entry = candidate
			break
	verify(not entry.is_empty() and entry.get("ready", false), "North America scenario is available")
	if entry.is_empty() or not entry.get("ready", false):
		return
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	var started: bool = app.start_campaign(entry, "AZTE")
	verify(started and not app.state.is_empty(), "real AZTE campaign starts")
	if not started or app.state.is_empty():
		app.queue_free()
		await settle()
		return
	if is_instance_valid(app.setup_window):
		app.setup_window.hide()
	app._pause_clock()
	await settle()
	var neutral := ""
	var provinces: Dictionary = app.map_catalog.get("provinces", {})
	var visibility: Dictionary = app.state.get("visibility", {})
	for id: String in provinces:
		var province: Dictionary = provinces[id]
		if province.get("owner") == "Neutral" and province.get("habitable", false) and int(visibility.get(id, 0)) > 0:
			neutral = id
			break
	verify(not neutral.is_empty(), "campaign contains an explored habitable Neutral province")
	if neutral.is_empty():
		app.queue_free()
		await settle()
		return
	# The same signal is emitted by a map click; do not mock the inspection data.
	app.world_map.province_selected.emit(neutral)
	await settle()
	var neutral_view := Native.invoke("inspect", {"province": neutral})
	var neutral_actions: Dictionary = neutral_view.get("project_actions", {})
	verify(neutral_view.get("ok", false) and neutral_view.get("province", {}).get("owner") == "Neutral", "selected map province is actually Neutral in the running simulation")
	verify(neutral_actions.has("core") and neutral_actions.has("claim"), "campaign inspection returns both authoritative action states")
	var core: Button = app._project_buttons.core
	var claim: Button = app._project_buttons.claim
	verify(app.selected_province == neutral and app.sidebar.visible, "map click reaches the live province inspector")
	verify(core.disabled and core.tooltip_text.contains("Neutral"), "real neutral selection disables Core with its reason")
	verify(not claim.disabled and neutral_actions.get("claim", {}).get("ok", false), "real neutral selection keeps valid Claim enabled")
	verify(core.tooltip_text == str(neutral_actions.get("core", {}).get("message", "")), "rendered neutral Core tooltip matches the native eligibility response")
	var capital: String = app.state.countries.AZTE.capital
	app.world_map.province_selected.emit(capital)
	await settle()
	var owned_view := Native.invoke("inspect", {"province": capital})
	var owned_actions: Dictionary = owned_view.get("project_actions", {})
	verify(app.selected_province == capital and owned_view.get("province", {}).get("owner") == "AZTE", "second map click selects the player's own capital")
	verify(claim.disabled and claim.tooltip_text == str(owned_actions.get("claim", {}).get("message", "")), "own-province selection disables Claim using the fresh native reason")
	verify(owned_actions.has("core") and core.disabled == (not bool(owned_actions.get("core", {}).get("ok", false))) and core.tooltip_text == str(owned_actions.get("core", {}).get("message", "")), "own-province Core state refreshes through normal inspection")
	verify(not core.tooltip_text.contains("Neutral"), "own-province selection clears the previous Neutral rejection")
	app._clear_selection()
	verify(core.disabled and claim.disabled, "clearing a real selection disables both project actions")
	app.queue_free()
	await settle()

func verify(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures += 1
		printerr("FAIL ", message)
