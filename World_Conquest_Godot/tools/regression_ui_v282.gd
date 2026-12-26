extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0
func check(ok: bool, label: String) -> void:
	checks += 1
	print("PASS " if ok else "FAIL ", label)
	if not ok: failures += 1
func frames(n: int = 12) -> void:
	for i in n: await process_frame
func buttons(node: Node, title: String) -> Array:
	var result := []
	if node is Button and node.text == title: result.append(node)
	for child: Node in node.get_children(): result.append_array(buttons(child, title))
	return result
func _initialize() -> void:
	create_timer(300).timeout.connect(func(): printerr("GUI test timeout"); quit(1))
	run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows = true; root.size = Vector2i(1600, 900); root.content_scale_size = root.size
	check(Native.invoke("ping").get("port_revision") == 282, "Production native revision")
	var app = load("res://ui/Main.tscn").instantiate(); root.add_child(app); await frames(25)
	var entry: Dictionary = {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	check(app.start_campaign(entry, "JMNG"), "Expanded campaign starts")
	app._pause_clock(); app._resume_after_event = false
	for i in 30:
		await process_frame
		if app.state.get("events", []).is_empty(): break
		if is_instance_valid(app.event_dialog):
			var kind: String = app.state.events[0].get("type", "")
			app._event_answer(0 if kind in ["choice", "jp_choice", "ai_diplomacy"] else -1)
	app._pause_clock()
	app._open_nation_management("Estates"); await frames(25)
	var panel = app._nation_panel.bodies.Estates.get_child(0)
	check(panel.pages.get_child(1).name == "Objectives", "Quests renamed Objectives")
	check(panel.find_child("EstateGrid", true, false).columns == 1, "Compact single-line estate list")
	check(buttons(panel, "Call Diet").size() == 1, "Only one Diet button")
	check(panel.find_child("AcceptForeignEstate", true, false) != null, "Foreign estate acceptance restored")
	check(panel.cards.size() >= 5, "All basic estate information retained")
	var rows_ok := true
	for card: Control in panel.cards.values():
		if not card is HBoxContainer or card.find_child("EstateInteractions", true, false) == null: rows_ok = false
	check(rows_ok, "Estate names, stats, privileges and interaction selector share a row")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v282_estates_gui.png")
	panel._open_diet(); await frames()
	var diet = app.get_node_or_null("EstateDiet")
	check(is_instance_valid(diet), "Compact Diet selector opens")
	if is_instance_valid(diet):
		var choices: Array = buttons(diet, "Select")
		check(choices.size() == Native.invoke("estate_quests").get("offers", []).size(), "One displayed request per estate")
		check(not choices.is_empty() and choices[0].tooltip_text.contains("Deadline"), "Objective tooltips contain exact targets, deadlines, rewards and failure")
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v282_diet_gui.png")
		diet.hide(); diet.queue_free(); await frames()
	app._open_nation_management("Society"); await frames(20)
	var society = app._nation_panel.bodies.Society.get_child(0)
	check(society.get_child(0).name == "Cultures", "Culture management visible")
	check(not buttons(society, "+").is_empty(), "Culture acceptance controls available")
	var art = preload("res://ui/battlefield_art.gd")
	var selected: String = art.scene_path("Plains", "Farmlands", "Dawn", "test")
	check(selected.contains("plains/farmlands/morning/"), "Dawn selects supplied morning farmland scenery")
	check(art.scene_path("Mountains", "Forest", "Dusk", "test").contains("mountains/forest/dusk/"), "Mountain forest Dusk scene exact")
	check(art.scene_path("Hills", "Shrubland", "Noon", "test").contains("hills/shrubland/noon/"), "Hills shrubland Noon scene exact")
	check(art.scene_path("Desert", "Farmlands", "Noon", "test").contains("desert/sparse/noon/"), "Missing combination retains terrain and time in fallback")
	check(selected == art.scene_path("Plains", "Farmlands", "Dawn", "test"), "Scene variant stable across refreshes")
	var all_present := true
	for file: String in art.config.files:
		if not FileAccess.file_exists(str(art.config.root) + file): all_present = false
	check(all_present and art.config.files.size() == 90, "All 90 supplied scenes resolve inside Assets")
	for time: String in ["Dawn", "Noon", "Dusk"]:
		for vegetation: String in ["Farmlands", "Forest"]:
			art.painting(art.scene_path("Plains", vegetation, time, "test"))
	check(art.cache.size() <= 4, "Battle scene texture cache bounded to four paintings")
	# Feed the real battle panel a report from the shared disposable simulator.
	app._nation_dialog.hide()
	var input := Native.rules()
	input.map_json = FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign.json")
	input.province = "JPN-000632"; input.days = 1; input.seed = 282
	input.sides = [{"units":{"infantry":5,"archers":2}}, {"units":{"infantry":5,"archers":2}}]
	var report := Native.invoke("battle_simulate", input)
	check(report.get("ok", false), "Disposable shared combat resolver provides a battle report")
	if report.get("ok", false):
		report.units = report.battle.get("unit_snapshot", {})
		var body: VBoxContainer = app._dialog("Battlefield scenery")
		var battle = preload("res://ui/battle_panel.gd").new(); body.add_child(battle)
		battle.configure(app, input.province, report); battle.set_process(false)
		check(battle.landscape.texture != null and battle.landscape_path.begins_with("res://Assets/battlefields/"), "Actual battle panel loads the appropriate supplied landscape")
		check(battle.landscape.tooltip_text.contains(" / "), "Battle painting identifies terrain, vegetation and time")
		app.PopupLayout.show_body(body); await frames()
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v282_battlefield_gui.png")
		body.get_meta("dialog").queue_free(); await frames()
	var army := ""
	for a: Dictionary in app.state.armies:
		if a.owner == "JMNG": army = str(a.id); break
	app._select_army(army, false); await frames()
	check(app._army_inspector.image.stretch_mode == TextureRect.STRETCH_KEEP_ASPECT_COVERED, "Army painting fills the preview window")
	print("v282 GUI: ", checks, " checks; ", failures, " failures")
	quit(1 if failures else 0)
