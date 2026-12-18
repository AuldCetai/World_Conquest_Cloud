extends SceneTree
## --script res://tools/regression_painted_court.gd -- --smoke [--qa-output=ABSOLUTE_DIRECTORY]
## Runs a disposable Japan campaign. No saves or preferences are written.
const Native = preload("res://ui/native_campaign.gd")
const SIZES := [Vector2i(1400, 900), Vector2i(1600, 900), Vector2i(1024, 700), Vector2i(900, 600)]
var app: Control
var dialog: AcceptDialog
var panel: Control
var checks := 0
var failures := 0
var output := ""

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if "--smoke" not in args:
		printerr("Run this probe with -- --smoke")
		quit(2)
		return
	for arg in args:
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if not output.is_empty() and DirAccess.make_dir_recursive_absolute(output) != OK:
		printerr("Cannot create ", output)
		quit(2)
		return
	create_timer(160).timeout.connect(func(): printerr("Imperial Court timeout"); quit(1))
	run.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok

func settle() -> void:
	for frame in 10: await process_frame

func inspect_layout(size: Vector2i) -> void:
	var label := "%dx%d" % [size.x, size.y]
	var bounds := Rect2i(dialog.position, dialog.size)
	print("Court ", label, " bounds ", bounds)
	check(root.size == size and root.content_scale_size == size, label + " viewport")
	check(dialog.visible and bounds.has_area() and Rect2i(Vector2i.ZERO, size).encloses(bounds), label + " dialog fits")
	var content := Rect2(Vector2.ZERO, Vector2(dialog.size))
	for key in ["CourtStandings", "Audience", "Petition"]:
		var control := panel.find_child(key, true, false) as Control
		if not check(control != null and control.is_visible_in_tree(), label + " visible " + key): continue
		var rect := control.get_global_rect()
		check(rect.has_area() and content.encloses(rect), label + " inside dialog " + key)
		if key == "CourtStandings":
			check(rect.get_center().x < content.get_center().x, label + " standings on the left")
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	var path := output.path_join("painted-court-" + label + ".png")
	check(image != null and image.get_size() == size and image.save_png(path) == OK, "Save " + path)

func test_scroll() -> void:
	var standings := panel.find_child("CourtStandings", true, false) as ScrollContainer
	if not check(standings != null, "Standings use a ScrollContainer"): return
	var bar := standings.get_v_scroll_bar()
	if not check(bar.max_value > bar.page, "Standings overflow vertically"): return
	var point := standings.get_global_rect().get_center() + Vector2(dialog.position)
	await hover(point)
	for direction in [MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_UP]:
		var before := standings.scroll_vertical
		await press_at(point, direction)
		var change := standings.scroll_vertical - before
		check(change > 0 if direction == MOUSE_BUTTON_WHEEL_DOWN else change < 0, "Mouse wheel scrolls the minister's roll")
	await settle()
	var offset := standings.scroll_vertical
	check(offset > 0, "Standings scroll down")
	panel.refresh()
	await settle()
	standings = panel.find_child("CourtStandings", true, false) as ScrollContainer
	check(standings != null and standings.scroll_vertical == offset, "Standings keep scroll position after refresh")

func hover(point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	motion.relative = Vector2.ONE
	root.push_input(motion, true)
	await process_frame

func click(target: Button) -> void:
	var point := target.get_global_rect().get_center() + Vector2(dialog.position)
	await hover(point)
	check(dialog.gui_get_hovered_control() == target, "Pointer reaches %s through the artwork" % target.name)
	await press_at(point, MOUSE_BUTTON_LEFT)

func press_at(point: Vector2, key: MouseButton) -> void:
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = key
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down and key == MOUSE_BUTTON_LEFT else 0
		event.position = point
		event.global_position = point
		event.pressed = down
		root.push_input(event, true)
		await process_frame

func test_orders() -> void:
	var before := Native.invoke("imperial_court")
	if not check(before.get("ok", false) and before.get("holder") == "JASH", "Ashikaga holds the shogunate"): return
	var petition := panel.find_child("Petition", true, false) as Button
	var reason := str(before.get("petition_reason", ""))
	check(petition != null and petition.disabled and not reason.is_empty() and reason in petition.tooltip_text, "Disabled Petition explains incumbent status")
	var audience := panel.find_child("Audience", true, false) as Button
	if not check(audience != null, "Sponsor an audience button exists"): return
	var blocked := str(before.get("influence_reason", ""))
	if not blocked.is_empty():
		check(audience.disabled and blocked in audience.tooltip_text, "Audience explains native restriction")
		print("Audience unavailable at campaign start: ", blocked)
		return
	if not check(not audience.disabled, "Eligible player can sponsor an audience"): return
	await click(audience)
	await settle()
	var after := Native.invoke("imperial_court")
	var cooldown := str(after.get("influence_reason", ""))
	check(after.get("ok", false) and float(after.get("support", 0)) > float(before.support), "Audience raises native support")
	check("three months" in cooldown, "Native audience cooldown starts")
	audience = panel.find_child("Audience", true, false) as Button
	check(audience != null and audience.disabled and cooldown in audience.tooltip_text, "Audience refreshes with cooldown")
	print("Court support ", before.support, " -> ", after.get("support"), "  ", cooldown)

func test_navigation() -> void:
	var emperor := panel.find_child("Emperor", true, false) as Button
	await click(emperor)
	await settle()
	var card := app.get_node_or_null("CharacterCard") as AcceptDialog
	if check(is_instance_valid(card) and card.visible, "Emperor opens his character card"):
		check(card.get_meta("person_id") == Native.invoke("imperial_court").emperor, "Character belongs to current emperor")
		card.hide()
		card.queue_free()
		await settle()
	await click(panel.find_child("CloseCourt", true, false))
	await settle()
	check(not dialog.visible, "Close returns to map")
	app._imperial_button.pressed.emit()
	await settle()
	check(app._imperial_dialog == dialog and dialog.visible, "Reopen uses the same window")
	var escape := InputEventKey.new()
	escape.keycode = KEY_ESCAPE
	escape.pressed = true
	root.push_input(escape, true)
	await settle()
	check(not dialog.visible, "Escape closes court")

func run() -> void:
	root.gui_embed_subwindows = true
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en", "dark_theme":true, "muted":true}, false)
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = SIZES[0]
	root.size = SIZES[0]
	await settle()
	var entry: Dictionary = {}
	for item: Dictionary in app.scenarios:
		if item.id == "japan_1400": entry = item
	if not check(not entry.is_empty() and app.start_campaign(entry, "JASH"), "Start registered Japan campaign"):
		quit(1)
		return
	app._pause_clock()
	await settle()
	var day := int(app.state.day)
	check(app._imperial_button.is_visible_in_tree() and app._imperial_button.get_parent().name == "BottomBar", "Court on bottom bar")
	app._imperial_button.pressed.emit()
	await settle()
	dialog = app._imperial_dialog
	if not check(is_instance_valid(dialog) and dialog.visible, "Bottom button opens Imperial Court"):
		quit(1)
		return
	panel = dialog.find_child("ImperialCourt", true, false) as Control
	if not check(panel != null, "Imperial Court panel present"):
		quit(1)
		return
	app._open_imperial_court()
	await settle()
	check(app._imperial_dialog == dialog and app.find_children("ImperialCourt", "Control", true, false).size() == 1, "Repeated open reuses one court")
	check(dialog.get_theme_color("font_color", "TooltipLabel") == Color.WHITE, "White dark-theme tooltips")
	for size: Vector2i in SIZES:
		root.content_scale_size = size
		root.size = size
		await settle()
		await inspect_layout(size)
	# Resizing can put the real system pointer outside the test window.
	if DisplayServer.get_name() == "headless" or not root.get_visible_rect().has_point(root.get_mouse_position()):
		root.notify_mouse_entered()
	await test_scroll()
	await test_orders()
	await test_navigation()
	check(not app._clock_running() and int(app.state.day) == day, "Campaign stayed paused")
	app._preferences.apply(app, {"dark_theme":false}, false)
	await settle()
	check(dialog.get_theme_color("font_color", "TooltipLabel") == Color.WHITE, "White classic-theme tooltips")
	app._show_title()
	await settle()
	check(not is_instance_valid(dialog) and not is_instance_valid(app._imperial_dialog) and not app._imperial_button.visible, "Title clears court and hides action")
	app.queue_free()
	await settle()
	print("Painted Imperial Court ", checks, " checks, ", failures, " failures")
	quit(1 if failures else 0)
