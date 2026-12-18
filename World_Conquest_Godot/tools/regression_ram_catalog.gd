extends SceneTree
## Godot --headless --path . --script res://tools/regression_ram_catalog.gd -- --smoke
## Test actual setup and map snapshots without touching save files.
const KYOTO := "JPN-000632"
var failures := 0
var checks := 0

func _initialize() -> void:
	if "--smoke" not in OS.get_cmdline_user_args():
		quit(2)
		return
	create_timer(90).timeout.connect(func(): printerr("Catalog test timeout"); quit(1))
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)

func run() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	app._show_setup()
	app._choose_setup_tag("JJOS")
	var source: Dictionary = app._setup_catalog
	await app._start_from_setup()
	if app.state.get("player_tag") != "JJOS":
		printerr("Joseon launch failed")
		quit(1)
		return
	app._pause_clock()
	await process_frame
	var view = app.world_map
	var data = view.data
	check(data.province_ids.size() == 6062 and data.modules.size() == 3, "All four regions loaded")
	check(app._setup_catalog.is_empty() and app._setup_map_text.is_empty() and app.recommended_flags.get_child_count() == 0, "Setup references released")
	check(not source.render_edges.is_empty() and not data.border_rows.is_empty(), "Packed borders and untouched caller")
	check(data.edges.is_empty() and not data.scenario.has("render_edges"), "No redundant border list")
	var shared := 0
	for id: String in data.province_ids:
		if is_same(data.provinces[id], source.provinces[id]): shared += 1
	check(shared > 5800, "Most province records still shared after initial snapshot")
	var sight: Dictionary = data.visibility.duplicate()
	var original: Dictionary = source.provinces[KYOTO]
	check(is_same(data.provinces[KYOTO], original), "Kyoto starts shared")
	view.apply_state({"territory_controller": {KYOTO: "JJOS"}})
	var changed: Dictionary = data.provinces[KYOTO]
	check(not is_same(changed, original) and changed.controller == "JJOS" and original.controller == "JASH", "Controller detaches once")
	check(is_same(changed.neighbors, original.neighbors), "Nested metadata remains shared")
	view.apply_state({"provinces": {KYOTO: {"owner": "JJOS"}}, "countries": {"JASH": {"short_name": "Test", "capital": ""}}})
	check(is_same(changed, data.provinces[KYOTO]) and changed.owner == "JJOS" and original.owner == "JASH", "Province delta reuses private row")
	check(data.countries.JASH.short_name == "Test" and source.countries.JASH.short_name != "Test" and source.countries.JASH.capital == KYOTO, "Realm changes stay local")
	check(data.visibility == sight, "Sight unaffected by metadata changes")
	source = {}
	app._show_setup()
	check(app._setup_catalog.provinces[KYOTO].owner == "JASH", "Reopened setup reads initial ownership")
	app.setup_window.hide()
	app.setup_window.canceled.emit()
	check(app._setup_catalog.is_empty() and app._setup_map_text.is_empty(), "Cancellation releases raw and parsed catalog")
	print("RAM catalog checks=", checks, " failures=", failures, " shared_rows=", shared)
	app.queue_free()
	await process_frame
	quit(1 if failures else 0)
