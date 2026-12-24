extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0
func check(ok: bool, label: String) -> void:
	checks += 1
	print("PASS " if ok else "FAIL ", label)
	if not ok: failures += 1
func _initialize() -> void:
	create_timer(240).timeout.connect(func(): printerr("FAIL GUI validation timed out"); quit(1))
	run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows = true
	root.size = Vector2i(1600, 900)
	root.content_scale_size = root.size
	check(Native.invoke("ping").get("port_revision") == 279, "Production native revision")
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	for i in 20: await process_frame
	var entry: Dictionary = {}
	for e: Dictionary in app.scenarios:
		if e.id == "japan_1400": entry = e
	check(app.start_campaign(entry, "JASH"), "Court member starts")
	if failures: quit(1); return
	if is_instance_valid(app.setup_window): app.setup_window.hide()
	app._pause_clock()
	app._resume_after_event = false
	for i in 35:
		await process_frame
		if app.state.get("events", []).is_empty(): break
		if is_instance_valid(app.event_dialog):
			var kind: String = app.state.events[0].get("type", "")
			app._event_answer(0 if kind in ["choice", "jp_choice", "ai_diplomacy"] else -1)
	app._pause_clock()
	check(Native.invoke("developer_option", {"option":"reveal_map", "enabled":true}).get("ok", false), "Disposable reveal option")
	app._render_state(Native.invoke("snapshot"))
	for i in 20: await process_frame
	var map = app.world_map
	var overlay = map.overlay_layer
	overlay.show_country_names = true
	overlay.show_capitals = true
	await overlay.rebuild_country_centers()
	overlay.rebuild_markers()
	check(overlay.capital_emblems.name == "CapitalMarkers", "Separate retained capital layer")
	for tag: String in ["JASH", "JJOS", "JMNG", "XNYU"]:
		check(str(map.data.countries[tag].get("capital", "")) in overlay.capital_emblems.seats, "Capital registered: " + tag)
	var cap: String = str(map.data.countries.JJOS.capital)
	var original_control: String = str(map.data.provinces[cap].get("controller", "JJOS"))
	map.data.provinces[cap].controller = "XNYU"
	overlay.capital_emblems.rebuild()
	check(cap in overlay.capital_emblems.seats, "Occupation does not remove legal capital")
	map.data.provinces[cap].controller = original_control
	map.data.provinces[cap].owner = "Neutral"
	overlay.capital_emblems.rebuild()
	check(cap not in overlay.capital_emblems.seats, "Lost ownership removes stale capital")
	map.data.provinces[cap].owner = "JJOS"
	overlay.capital_emblems.rebuild()
	map.focus_province(cap, 1.0)
	await RenderingServer.frame_post_draw
	check(cap in overlay.capital_emblems.drawn_capitals, "Joseon capital visibly drawn")
	var previous: int = int(map.data.visibility.get(cap, 0))
	map.data.visibility[cap] = 1
	overlay.capital_emblems.queue_redraw()
	await RenderingServer.frame_post_draw
	check(cap not in overlay.capital_emblems.drawn_capitals, "FOW hides capital emblem")
	map.data.visibility[cap] = previous
	overlay.capital_emblems.queue_redraw()
	var metrics := {}
	for tag: String in ["JJOS", "XNYU"]:
		var records: Array = overlay.country_centers.get(tag, [])
		var pixels := 0.0
		for record: Dictionary in records: pixels = maxf(pixels, float(record.font_scale) * 48)
		metrics[tag] = pixels
		check(pixels > 8, "Territorial label exceeds old small-label ceiling: " + tag)
	var jobs: int = overlay.country_layout_jobs
	map.offset += Vector2(10, 0)
	map._apply_camera()
	for i in 3: await process_frame
	check(jobs == overlay.country_layout_jobs, "Panning does not rebuild country labels")
	var names = preload("res://ui/estate_names.gd")
	check(names.caption("Japanese", "nobility", "Nobility") == "Buke", "Japanese estate localization")
	check(names.caption("Korean", "nobility", "Nobility") == "Yangban", "Korean estate localization")
	check(names.caption("Mongol", "nobility", "Nobility") == "Noyans", "Mongol estate localization")
	check(names.caption("Northern Han", "nobility", "Nobility") == "Scholar-gentry", "Han culture family localization")
	check(names.caption("Ainu", "clergy", "Clergy") == "Clergy", "Unsupported estate uses default")
	var art = preload("res://ui/army_art.gd")
	var catalog := Native.read_json("res://data/content/army_art.json")
	var covered := 0
	for region: String in catalog.regions:
		for year: int in [1400, 1500, 1600]:
			if art.painting(year, region) != null: covered += 1
	check(covered == catalog.regions.size() * 3, "All regional army eras have paintings")
	check(art.painting(1400, "Not a region") == null, "Missing regional army remains explicit")
	var combinations := {}
	for p: Dictionary in map.data.provinces.values():
		combinations[str(p.get("terrain", "")) + ":" + str(p.get("vegetation", ""))] = p
	var missing := []
	for key: String in combinations:
		var p: Dictionary = combinations[key]
		if app._province_inspector._terrain_art(str(p.get("terrain", "")), str(p.get("vegetation", ""))).is_empty(): missing.append(key)
	check(missing.is_empty(), "All current terrain-vegetation combinations have files: " + str(missing))
	app._select_province(cap)
	for i in 3: await process_frame
	check(not app._province_inspector._image_path.begins_with("frontier-"), "Province preview uses terrain-vegetation filename")
	map.focus_province(cap, 1.0)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v279_map_after.png")
	if FileAccess.file_exists("res://.godot/v279_comparison/overlay_layer.gd"):
		var before = load("res://.godot/v279_comparison/overlay_layer.gd").new()
		map.add_child(before)
		before.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		await before.configure(map, map.data)
		before.show_country_names = true
		before.show_capitals = true
		before.set_label_mode("Political")
		before.update_camera()
		overlay.hide()
		before.queue_redraw()
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v279_map_before.png")
		before.queue_free()
		overlay.show()
	for army: Dictionary in app.state.armies:
		if army.get("owner") != app.state.player_tag: continue
		app._select_army(str(army.id), false)
		for i in 3: await process_frame
		check(app._army_inspector.image.texture != null, "Selected army displays regional painting")
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v279_army_gui.png")
		break
	app._open_nation_management("Estates")
	for i in 8: await process_frame
	var labels := []
	for label: Node in app._nation_dialog.find_children("*", "Label", true, false): labels.append(label.text)
	check("Buke" in labels and "Ichimon" in labels, "Live Estates page uses player's primary culture")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v279_estates_gui.png")
	var f := FileAccess.open("res://reports/v279_visual_metrics.json", FileAccess.WRITE)
	f.store_string(JSON.stringify({"checks":checks, "failures":failures, "country_font_world_units":metrics, "country_layout_ms":float(overlay.country_label_layout_us) / 1000, "army_region_era_coverage":covered, "province_combinations":combinations.size()}, "  ") + "\n")
	print("v279 actual GUI: ", checks, " checks, ", failures, " failures")
	quit(0 if failures == 0 else 1)
