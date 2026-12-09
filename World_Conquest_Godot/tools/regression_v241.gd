extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const MapData = preload("res://map/map_data.gd")
const Overlay = preload("res://map/overlay_layer.gd")
var checks := 0
var failures: Array = []
var app: Control

func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func capture(name: String) -> void:
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v241_" + name + ".png")

func close_nation() -> void:
	if is_instance_valid(app._nation_dialog): app._nation_dialog.confirmed.emit()
	await process_frame

func verify() -> void:
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	if not app.has_method("start_campaign"):
		check(false, "main script loads"); quit(1); return
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	check(app.start_campaign(scenario, "JASH"), "campaign starts")
	await process_frame
	await process_frame
	var map = app.world_map
	var overlay = map.overlay_layer
	check(map.minimum_zoom == 1 and map.maximum_zoom == 16, "zoom range is 1-16x")
	map.zoom_at(map.size / 2, 100000)
	check(map.zoom == 16, "wheel upper clamp")
	map.zoom_at(map.size / 2, .000001)
	check(map.zoom == 1, "wheel lower clamp")
	var cap: String = app.state.countries.JASH.capital
	map.focus_province(cap, 50)
	check(map.zoom == 16, "focus upper clamp")
	map.fit_map()
	check(map.zoom >= 1, "fit respects lower limit")
	check(not app._campaign_tabs.tabs_visible and app._campaign_tabs.get_tab_count() == 1, "separate location button and outer recruitment/log tabs removed")
	var panel = app._province_inspector
	check(panel._tabs.get_tab_count() == 5 and panel.page_body("Recruitment").is_ancestor_of(app.army_menu), "Recruitment is a province detail tab")
	var widths := 0.0
	for index in range(5): widths += panel._tabs.get_tab_bar().get_tab_rect(index).size.x
	check(widths <= panel._tabs.get_tab_bar().size.x, "five province tabs fit")
	check(not app.toolbar.get_children().any(func(node): return node is Button and node.text in ["Society", "Finance", "Military", "Technology"]), "management buttons removed from main toolbar")
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT; click.pressed = true
	app.country_flag.gui_input.emit(click)
	await process_frame
	check(is_instance_valid(app._nation_dialog) and app._nation_dialog.visible, "flag opens Nation Management")
	check(app._nation_panel.get_tab_count() == 6, "management has six requested pages")
	app._advancing = true
	app._open_nation_management("Military")
	check(app._nation_panel.bodies.Military.get_child_count() == 0, "uncached management page waits for background day")
	app._open_nation_management("Finance")
	app._advancing = false
	app.day_advanced.emit()
	await process_frame
	check(app._nation_panel.bodies.Military.get_child_count() == 0 and app._nation_panel.bodies.Finance.get_child_count() > 0, "only the latest requested page populates after background day")
	var dialog_id: int = app._nation_dialog.get_instance_id()
	for section: String in ["Society", "Finance", "Military", "Technology", "Diplomacy", "Estates"]:
		app._open_nation_management(section)
		await process_frame
		check(app._nation_panel.bodies[section].get_child_count() > 0 and app._nation_dialog.get_instance_id() == dialog_id, section + " is populated in the same window")
	app._open_finance()
	(app._finance_menu._sliders.taxation as HSlider).value = 62
	app._finance_menu.flush_pending_budget_changes()
	check(app.state.countries.JASH.budget.taxation == 62, "embedded Finance still commits budget")
	await capture("nation_finance")
	app._diplomacy("JHOS")
	await process_frame
	check(app._nation_panel.target == "JHOS" and app._nation_panel.current_tab == 4, "diplomacy routes to target in Nation Management")
	var target_flag: Button = app._nation_panel.bodies.Diplomacy.find_child("Flag_JHOS", true, false)
	var right := InputEventMouseButton.new()
	right.button_index = MOUSE_BUTTON_RIGHT; right.pressed = true; right.shift_pressed = true
	target_flag.gui_input.emit(right)
	await process_frame
	check(app._nation_dialog.get_instance_id() == dialog_id and app._nation_panel.target == "JHOS", "menu flag Shift-right-click uses same management diplomacy")
	await capture("diplomacy")
	await close_nation()
	var enemy_province := ""
	for id: String in app.state.territory_owner:
		if app.state.territory_owner[id] == "JHOS": enemy_province = id; break
	map.focus_province(enemy_province, 4)
	await process_frame
	var own: Dictionary = app.state.armies.filter(func(army): return army.owner == "JASH")[0]
	app._select_army(str(own.id))
	var previous: Dictionary = own.duplicate(true)
	# Shift is latched at press: releasing it before the mouse must still work.
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_RIGHT; event.pressed = down
		event.shift_pressed = down
		event.position = map.world_to_screen(map.data.centers[enemy_province])
		map._gui_input(event)
	await process_frame
	check(is_instance_valid(app._nation_dialog) and app._nation_panel.target == "JHOS", "map Shift-right-click opens owner diplomacy even with army selected")
	check(app.state.armies.filter(func(army): return army.id == own.id)[0] == previous, "diplomacy gesture does not issue movement")
	await close_nation()
	app._select_province(cap)
	var menu_has_logs := false
	for index in app._game_actions.item_count:
		if app._game_actions.get_item_text(index) == "Logs": menu_has_logs = true
	check(menu_has_logs and not is_instance_valid(app.journal), "Logs are menu-only and created on demand")
	app._open_logs()
	check(app.journal.text == "\n".join(PackedStringArray(app.state.log)), "menu log contains campaign history")
	app._logs_dialog.confirmed.emit()
	await process_frame
	app._render_state(Native.invoke("snapshot"))
	check(not is_instance_valid(app.journal), "closed log does not leave an invalid refresh target")
	# Social charts share the same unlabeled bordered control as nation pies.
	app._select_province(cap)
	var view := Native.invoke("inspect", {"province": cap})
	panel.show_province(view)
	check(panel._charts.size() == 3, "province has culture, religion and social charts")
	for kind: String in ["cultures", "religions", "social_groups"]:
		var chart = panel._charts[kind]
		var sum := 0.0
		for slice: Dictionary in chart.slices: sum += slice.share
		check(is_equal_approx(sum, 1.0) and chart.get_child_count() == 0, kind + " chart is normalized and has no labels")
		var redraws: int = chart.redraws
		chart.configure(view.province.demographics[kind])
		check(chart.redraws == redraws, kind + " unchanged chart does not redraw")
	check(view.province.demographics.social_counts.Elite > 0, "province displays actual elite population")
	panel._tabs.current_tab = 2
	await process_frame
	await capture("province_society")
	panel._page_scrolls.Society.scroll_vertical = 10000
	await process_frame
	await capture("province_social_status")
	panel._page_scrolls.Society.scroll_vertical = 0
	app._open_estates()
	await process_frame
	check(app._nation_panel.current_tab == 5 and app._nation_panel.bodies.Estates.get_child(0).get_tab_count() == 2, "Estates opens directly in Nation Management with foreign estates separated")
	await capture("nation_estates")
	app._open_society()
	await process_frame
	check(not app._nation_panel.bodies.Society.get_children().any(func(child): return child is Button), "Society no longer contains Estates navigation")
	await capture("nation_society")
	for skin: Theme in [app._classic_theme(), preload("res://ui/campaign_style.gd").make_theme(), preload("res://ui/campaign_style.gd").parchment_theme(), preload("res://ui/economy_style.gd").make_theme()]:
		check(skin.get_color("font_color", "TooltipLabel") == Color.WHITE, "tooltip text is white in each theme")
	await close_nation()
	check(not overlay.has_method("build_static_labels"), "obsolete province/Area label construction removed")
	var obsolete_mode := false
	for index in app.mapmode_menu.item_count:
		if app.mapmode_menu.get_item_text(index) == "Provinces": obsolete_mode = true
	for index in app._map_actions.item_count:
		if app._map_actions.get_item_text(index) == "Province Names": obsolete_mode = true
	check(not obsolete_mode, "obsolete province-name mode/menu removed; Area colouring retained")
	var jobs: int = overlay.country_layout_jobs
	var records: Dictionary = overlay.country_centers.duplicate(true)
	map.offset += Vector2(30, 20); map._apply_camera()
	app._choose_map_mode("Areas")
	check(overlay.country_layout_jobs == jobs and records == overlay.country_centers, "camera/mode changes retain country label layouts")
	app._choose_map_mode("Political")
	var Layout = preload("res://map/country_label_layout.gd")
	var layout = Layout.new(); layout.font = overlay.font
	layout.geometry = {"L": [PackedVector2Array([Vector2(0,0), Vector2(100,0), Vector2(100,20), Vector2(20,20), Vector2(20,80), Vector2(0,80)])]}
	layout.bounds = {"L": Rect2(0,0,100,80)}
	check(not layout.covered(PackedVector2Array([Vector2(10,10), Vector2(90,10), Vector2(90,70), Vector2(10,70)]), ["L"]), "true glyph coverage rejects a concave cutout")
	layout.geometry = {"A": [PackedVector2Array([Vector2(0,0), Vector2(50,0), Vector2(50,40), Vector2(0,40)])], "B": [PackedVector2Array([Vector2(50,0), Vector2(100,0), Vector2(100,40), Vector2(50,40)])]}
	layout.bounds = {"A": Rect2(0,0,50,40), "B": Rect2(50,0,50,40)}
	check(layout.covered(PackedVector2Array([Vector2(30,10), Vector2(70,10), Vector2(70,30), Vector2(30,30)]), ["A","B"]), "glyph can span adjacent provinces of the same owner")
	var fitted: Dictionary = layout.layout("Austria", ["A","B"])
	check(not fitted.is_empty(), "principal-axis chord search fits country text")
	var inside := true
	for glyph: Dictionary in fitted.get("glyphs", []): inside = inside and layout.covered(glyph.quad, ["A","B"])
	check(inside, "every padded country glyph is inside actual owned polygons")
	var current_records := 0
	for group: Array in overlay.country_centers.values(): current_records += group.size()
	check(current_records > 0, "actual campaign has fitted country labels")
	var supported := true
	for group: Array in overlay.country_centers.values():
		for record: Dictionary in group:
			for glyph: Dictionary in record.glyphs: supported = supported and not glyph.support.is_empty()
	check(supported, "glyph fog support is cached without per-frame polygon queries")
	var country_before: Dictionary = overlay.country_centers.duplicate(true)
	var unchanged := ""
	for tag: String in country_before:
		if tag not in ["JASH", "JUES"]: unchanged = tag; break
	map.apply_state({"territory_owner": {cap: "JUES"}})
	check(not unchanged.is_empty() and overlay.country_centers.get(unchanged) == country_before[unchanged], "unaffected owner retains identical label placement after transfer")
	app._render_state(Native.invoke("snapshot"))
	print("Country layout timing: ", map.get_debug_stats())
	map.focus_province(cap, 4)
	await process_frame
	await capture("country_labels")
	if "--capture" in OS.get_cmdline_user_args():
		var Chart = preload("res://ui/share_chart.gd")
		var sample = Chart.new(); root.add_child(sample); sample.position = Vector2(30,130); sample.z_index = 100; sample.size = Vector2(180,180)
		sample.configure({"A":55.0, "B":25.0, "C":20.0})
		await process_frame; await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		var center: Vector2 = sample.position + sample.size / 2
		var angle := -PI/2
		for wedge: Dictionary in sample.slices:
			var spot: Vector2 = center + Vector2.from_angle(angle + wedge.share*TAU/2)*50
			check(colour_near(image.get_pixelv(Vector2i(spot)), Chart.color_for(wedge.name)), "rendered wedge colour matches share")
			angle += wedge.share*TAU
		image.save_png("res://reports/v241_mixed_chart.png")
		var rim: Color = image.get_pixelv(Vector2i(center + Vector2(-83, 0)))
		check(rim.get_luminance() < .3, "native pie has dark outer border")
		sample.configure({"Only":100.0}); await process_frame; await RenderingServer.frame_post_draw
		image = root.get_texture().get_image()
		check(colour_near(image.get_pixelv(Vector2i(center)), Chart.color_for("Only")), "100 percent pie remains filled without radial seam")
		image.save_png("res://reports/v241_single_chart.png")
		sample.queue_free()
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused v241 UI/label/chart checks; ", failures)
	quit(0 if failures.is_empty() else 1)

func colour_near(a: Color, b: Color) -> bool:
	return absf(a.r-b.r)+absf(a.g-b.g)+absf(a.b-b.b) < .06
