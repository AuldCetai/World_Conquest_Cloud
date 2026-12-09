extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const Chart = preload("res://ui/share_chart.gd")
const NationPanel = preload("res://ui/nation_management.gd")
var checks := 0
var failures: Array = []
var app: Control

func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func close_dialogs() -> void:
	for child: Node in app.get_children():
		if child is AcceptDialog:
			child.hide()
			child.queue_free()

func latest_body() -> VBoxContainer:
	var result: VBoxContainer
	for child: Node in app.get_children():
		if child is AcceptDialog and child.visible: result = child.get_meta("content")
	if result != null and result.get_child_count() > 0 and result.get_child(0) is NationPanel:
		var tabs = result.get_child(0)
		return tabs.bodies[tabs.SECTIONS[tabs.current_tab]]
	return result

func capture(name: String) -> void:
	if "--capture" not in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v237_" + name + ".png")

func verify() -> void:
	check(Native.invoke("ping").get("port_revision") >= 237, "compatible v237-or-newer DLL loaded")
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	if not app.has_method("start_campaign"):
		check(false, "main scene loads")
		quit(1)
		return
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	check(app.start_campaign(scenario, "JASH"), "campaign starts")
	check(app.find_child("GameMenuButton", true, false) != null, "game menu is accessible with the mouse")
	var original_province: String = app.selected_province
	var other_province := ""
	for id: String in app.state.territory_owner:
		if id != original_province and app.state.territory_owner[id] == "JASH":
			other_province = id
			break
	app._advancing = true
	var focus: HBoxContainer = app.find_child("DevelopmentFocus", true, false)
	focus.get_child(1).pressed.emit()
	app._select_province(other_province)
	app._advancing = false
	app.day_advanced.emit()
	await process_frame
	check(Native.invoke("inspect", {"province": original_province}).province.development_focus == "Commerce" and
		Native.invoke("inspect", {"province": other_province}).province.development_focus == "Agriculture", "queued focus order keeps its clicked province")
	app._select_province(original_province)
	await process_frame
	await process_frame
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		var boxes: Array = app.world_map.overlay_layer.army_hit_boxes
		check(not boxes.is_empty() and boxes[0].rect.size.y >= 18, "native army markers remain legible/selectable at 1x")
	var grid: GridContainer = app.find_child("BuildingIcons", true, false)
	check(grid.columns == 4 and grid.get_child_count() == 20, "4x5 building slots")
	check(grid.get_child(0).icon != null and grid.get_child(0).tooltip_text.contains("30 days"), "building icon and construction tooltip")
	var inspector = app._province_inspector
	check(inspector._environment_icons.size() == 4, "four terrain/vegetation/weather/climate assets")
	check(inspector._title_rows.Cores.get_child_count() >= 2, "province cores use retained nation flags")
	check(inspector._environment_icons.weather.tooltip_text.contains("future update"), "moddable TODO/flavor tooltips")
	check(inspector._terrain_art("Nonexistent", "Nothing") == "", "unmatched terrain art stays blank")
	var view := Native.invoke("inspect", {"province": app.selected_province})
	view.province.terrain = "Nonexistent"
	view.province.vegetation = "Nothing"
	inspector.show_province(view)
	check(inspector._preview.visible and inspector._image.texture == null, "missing art reserves the blank preview area")
	app._render_inspection(app.selected_province)
	var overlay = app.world_map.overlay_layer
	check(not overlay.goods_records.is_empty() and not overlay.market_records.is_empty(), "goods icons and market centre caches exist")
	var country_layout: Dictionary = overlay.country_centers.duplicate(true)
	app._choose_map_mode("Trade goods")
	await process_frame
	await capture("trade")
	app._choose_map_mode("Markets")
	await process_frame
	await capture("markets")
	check(overlay.country_centers == country_layout, "economic modes do not rebuild country layout")
	app._choose_map_mode("Political")
	app._open_declaration("JHOS")
	await process_frame
	await process_frame
	var body := latest_body()
	var dialog: AcceptDialog = body.get_meta("dialog")
	check(dialog.theme.has_stylebox("panel", "AcceptDialog") and dialog.theme.has_stylebox("embedded_border", "Window"), "popup body and border use new artwork")
	var declaration = body.get_child(0)
	check(declaration.latest.get("valid", false) and declaration.preview.text.contains("Stability cost"), "live native declaration preview")
	check(not declaration.confirm.disabled and declaration.goals.item_count > 0, "declaration goals and confirmation")
	await capture("declaration")
	app._change_theme()
	check(dialog.theme.get_stylebox("panel", "AcceptDialog") is StyleBoxFlat, "open popup follows light brown/silver selection")
	await capture("declaration_light")
	app._change_theme()
	close_dialogs()
	await process_frame
	app._open_society()
	await process_frame
	await process_frame
	body = latest_body()
	var society = body.get_child(0)
	check(society.get_tab_count() == 2, "culture/religion pages")
	var chart: Control = society.get_child(0).get_child(0)
	var total := 0.0
	for slice: Dictionary in chart.slices: total += slice.share
	check(is_equal_approx(total, 1.0), "culture chart proportions sum to one")
	await capture("society")
	close_dialogs()
	await process_frame
	app._open_estates()
	await process_frame
	await process_frame
	var estates = latest_body().get_child(0)
	check(estates.get_tab_count() == 2 and estates.get_tab_title(1) == "Foreign Estates", "foreign estates share one fixed-width tab")
	estates._picker("nobility", "nobility", [])
	await process_frame
	await process_frame
	check(latest_body().get_child_count() >= 4, "privilege selection includes effects and loyalty/power preview")
	await capture("privileges")
	close_dialogs()
	await process_frame
	app._diplomacy("JHOS")
	await process_frame
	check(latest_body().find_child("Flag_JHOS", true, false) != null, "diplomacy uses clickable target flag")
	close_dialogs()
	await process_frame
	var options := Native.invoke("war_options", {"country": "JHOS"})
	var goal: Array = options.options.no_cb.goals[0]
	await app._act("declare_war", {"country": "JHOS", "casus_belli": "no_cb", "goal": goal, "allies": []})
	check(app.war_banner_bar.visible and app._war_banner_buttons.size() == 1, "active war gets one retained banner")
	var id: String = app.state.war_banners[0].id
	app._open_war_summary(id)
	await process_frame
	await process_frame
	check(latest_body().get_child_count() == 1, "vertical war summary panel opens")
	await capture("war_summary")
	close_dialogs()
	await process_frame
	# Headless/test mode deliberately does not auto-open starting objective
	# notices. A pending notice correctly prevents automatic clock resumption.
	while not app.state.get("events", []).is_empty():
		app._render_state(Native.invoke("event", {"option": 0}))
	app._run_clock()
	app._open_peace("JHOS")
	await process_frame
	check(app.timer.is_stopped() and latest_body().get_meta("dialog").exclusive, "peace builder pauses simulation and blocks outside input")
	close_dialogs()
	await process_frame
	await process_frame
	check(not app.timer.is_stopped(), "closing peace builder restores the previous clock state")
	app._pause_clock()
	var sample := Chart.new()
	root.add_child(sample)
	sample.position = Vector2(30, 130)
	sample.size = Vector2(180, 180)
	sample.configure({"A": 55.0, "B": 25.0, "C": 20.0})
	check(is_equal_approx(sample.slices[0].share, 0.55), "mixed chart preserves authored proportions")
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		var pixels := root.get_texture().get_image()
		for wedge: Dictionary in [{"name": "A", "fraction": .275}, {"name": "B", "fraction": .675}, {"name": "C", "fraction": .90}]:
			var point: Vector2 = sample.position + sample.size / 2.0 + Vector2.from_angle(-PI / 2.0 + float(wedge.fraction) * TAU) * 35.0
			var actual := pixels.get_pixel(int(point.x), int(point.y))
			var expected := Chart.color_for(wedge.name)
			check(absf(actual.r - expected.r) + absf(actual.g - expected.g) + absf(actual.b - expected.b) < .06, "native mixed-chart pixel: " + str(wedge.name))
		pixels.save_png("res://reports/v237_mixed_chart.png")
	sample.configure({"Only": 100.0})
	check(sample.slices.size() == 1 and sample.slices[0].share == 1.0, "100% chart is a single filled circle")
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		var pixels := root.get_texture().get_image()
		var point := sample.position + sample.size / 2.0
		var actual := pixels.get_pixel(int(point.x), int(point.y))
		var expected := Chart.color_for("Only")
		check(absf(actual.r - expected.r) + absf(actual.g - expected.g) + absf(actual.b - expected.b) < .06, "native 100% chart is filled at its centre")
	sample.queue_free()
	print("PASS " if failures.is_empty() else "FAIL ", checks, " focused Godot v237 checks; ", failures)
	quit(0 if failures.is_empty() else 1)
