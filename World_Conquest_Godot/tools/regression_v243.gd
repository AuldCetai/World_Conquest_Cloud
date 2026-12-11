extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const Inspector = preload("res://ui/province_inspector.gd")
var checks := 0
var failures: Array = []
var app: Control
func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value: failures.append(message); printerr("FAIL ", message)
func settle() -> void:
	for i in range(4): await process_frame
func capture(name: String) -> void:
	if "--capture" not in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v243_" + ("world_" if "--world" in OS.get_cmdline_user_args() else "japan_") + name + ".png")
func buttons(node: Node, text: String) -> Array:
	var found: Array = []
	if node is Button and node.text == text: found.append(node)
	for child: Node in node.get_children(): found.append_array(buttons(child, text))
	return found
func peace_panel() -> Control:
	for node: Node in app.get_children():
		if node is AcceptDialog and node.visible:
			for body: Node in node.find_children("*", "VBoxContainer", true, false):
				if body.has_meta("dialog"):
					for child: Node in body.get_children():
						if child.get_script() == load("res://ui/peace_panel.gd"): return child
	return null
func verify() -> void:
	app = load("res://ui/Main.tscn").instantiate(); root.add_child(app); await settle()
	if not app.has_method("start_campaign"): check(false, "main parses"); quit(1); return
	check(buttons(app, "Advance One Day").is_empty(), "advance button removed")
	var menu: Button = app.find_child("GameMenuButton", true, false)
	check(menu != null and menu.get_parent() != app.toolbar and menu.text == "Menu", "Menu moved into day button's stat strip")
	var world := "--world" in OS.get_cmdline_user_args()
	var scenario_id := "world_1400" if world else "japan_1400"
	var tag := "SWED" if world else "JASH"
	var enemy := "DENM" if world else "JHOS"
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == scenario_id)[0]
	check(app.start_campaign(scenario, tag), "campaign starts"); await settle()
	check(Native.invoke("ping").port_revision >= 243, "updated native library loaded")
	var overlay = app.world_map.overlay_layer
	var labels = overlay.static_labels
	check(labels.builds == 0, "Default political view skips fitting province and area names")
	app._choose_map_mode("Provinces")
	var deadline := Time.get_ticks_msec() + 15000
	while labels.build_usec == 0 and Time.get_ticks_msec() < deadline:
		await process_frame
	check(labels.builds == 1 and not labels.provinces.is_empty() and not labels.areas.is_empty(), "immutable province/area label records fitted once")
	var cached: Array = labels.provinces.duplicate(true)
	for mode: String in ["Provinces", "Areas", "Political", "Provinces"]:
		app._choose_map_mode(mode); await settle()
	check(labels.builds == 1 and cached == labels.provinces, "mapmode changes do not reload or move names")
	var visibility: Dictionary = overlay.data.visibility
	var fog: Dictionary = {}
	for id: String in overlay.data.province_ids: fog[id] = 0
	overlay.data.visibility = fog
	check(labels.visible_records(overlay, labels.provinces).is_empty(), "cached province names do not reveal TI")
	overlay.data.visibility = visibility
	var cap: String = app.state.countries[tag].capital
	app.world_map.focus_province(cap, 12); await settle(); await capture("province_names")
	app._choose_map_mode("Areas"); await settle(); await capture("area_names")
	var panel = app._province_inspector
	panel._tabs.current_tab = 2; await settle()
	for kind: String in ["cultures", "religions", "social_groups"]:
		var chart: Control = panel._charts[kind]
		check(chart.get_parent() is HBoxContainer and chart.get_parent().get_child(0) == panel._part_columns[kind], kind + " chart beside retained text column")
	var early_theme := Inspector.new()
	early_theme.set_image_theme(false); early_theme.clear_details()
	check(early_theme._image_frame.border_color == Color("#78634c"), "image border remembers theme set before initial selection")
	early_theme.free()
	check(panel._image_frame.get_border_width(SIDE_LEFT) == 2, "province image has visible theme border")
	await capture("society")
	for pair: Array in [["Hills", "Tundra"], ["Marshland", "Forest"], ["Mountains", "Grassland"], ["Highlands", "Grassland"]]:
		var path: String = Inspector._terrain_art(pair[0], pair[1])
		panel._update_preview({"terrain": pair[0], "vegetation": pair[1]})
		check(not path.is_empty() and ResourceLoader.exists(path) and load(path) is Texture2D and panel._image.texture != null, "imported texture resolves and binds including filename alias: " + str(pair))
	await capture("terrain_asset")
	panel._update_preview(panel._last_view.province)
	check(Inspector._terrain_art("../outside", "forest").is_empty(), "terrain filename traversal rejected")
	for skin: Theme in [app._classic_theme(), preload("res://ui/campaign_style.gd").make_theme(), preload("res://ui/campaign_style.gd").parchment_theme(), preload("res://ui/economy_style.gd").make_theme()]:
		for type: String in ["Button", "CheckBox", "OptionButton", "PopupMenu"]:
			check(skin.get_color("font_color", type) == Color.WHITE, "white button/menu text in each skin: " + type)
	app._change_theme(); panel.set_image_theme(false)
	check(panel._image_frame.border_color == Color("#78634c"), "image border follows silver/brown theme")
	app._change_theme()
	if world:
		print("Static label build: ", labels.build_usec/1000., " ms; ", labels.provinces.size(), " province / ", labels.areas.size(), " area records")
		print("PASS " if failures.is_empty() else "FAIL ", checks, " focused v243 World presentation checks; ", failures)
		quit(0 if failures.is_empty() else 1); return
	var options := Native.invoke("war_options", {"country": enemy})
	check(Native.invoke("declare_war", {"country": enemy, "casus_belli": "no_cb", "goal": options.options.no_cb.goals[0], "allies": []}).get("ok", false), "peace fixture declared")
	Native.invoke("developer_option", {"option": "accept_player_peace", "enabled": true})
	app._render_state(Native.invoke("snapshot"))
	while not app.state.get("events", []).is_empty(): app._render_state(Native.invoke("event", {"option": 0}))
	app._run_clock(); app._open_peace(enemy); await settle()
	var editor := peace_panel()
	check(editor != null, "new bilateral peace panel opens")
	if editor == null: quit(1); return
	check(app.timer.is_stopped(), "peace builder pauses running clock")
	check(editor.get_child(0) is HBoxContainer and editor.get_child(0).get_child_count() == 2, "demands and concessions simultaneously left/right")
	check(not editor.widgets[enemy].has("months") and buttons(editor, "Max").size() == 4, "no editable months; Max for both amounts on both sides")
	var fields: Dictionary = editor.widgets[enemy]
	var limits: Dictionary = editor.result.limits[enemy]
	fields.gold.value = fields.gold.max_value
	check(fields.gold.value == limits.max_gold and fields.reparations.max_value == 0, "gold Max uses actual balance and reserves first monthly payment")
	fields.gold.value = 0
	fields.reparations.value = fields.reparations.max_value
	check(fields.reparations.value == limits.max_reparations and fields.gold.max_value == limits.max_gold - fields.reparations.value, "monthly Max respects income and treasury caps")
	check(editor.prepare().concessions[enemy].months == (24 if fields.reparations.value > 0 else 0), "fixed duration only applies to nonzero monthly terms")
	fields.reparations.value = 0; fields.gold.value = 0
	await capture("peace")
	for payer: String in editor.widgets:
		var spin: SpinBox = editor.widgets[payer].gold
		check(spin.get_parent().get_combined_minimum_size().x <= spin.get_parent().size.x + 1, "peace amount/Max row fits column")
	var dialog: AcceptDialog = editor.get_parent().get_meta("dialog")
	buttons(editor, "Send Terms")[0].pressed.emit(); await settle()
	check(not is_instance_valid(dialog), "successful Send Terms closes peace window")
	check(not app.timer.is_stopped(), "successful send restores previously running clock")
	app._pause_clock()
	check(app.state.war_banners.is_empty(), "send applied real peace transaction")
	print("Static label build: ", labels.build_usec/1000., " ms; ", labels.provinces.size(), " province / ", labels.areas.size(), " area records")
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused v243 UI checks; ", failures)
	quit(0 if failures.is_empty() else 1)
