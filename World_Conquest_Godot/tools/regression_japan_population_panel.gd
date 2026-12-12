extends SceneTree
## Run headless. No active campaign or native library is needed.
const Inspector = preload("res://ui/province_inspector.gd")
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(condition: bool, message: String) -> void:
	if not condition:
		failures += 1
		printerr("FAIL ", message)

func _run() -> void:
	var ui := Inspector.new()
	root.add_child(ui)
	ui.size = Vector2(394, 510)
	var p := {"name": "Kyoto", "id": "JPN-000632", "owner": "JASH", "terrain": "Plains", "vegetation": "Forest",
		"urban": 1500, "rural": 8500, "habitable": true, "demographics": {"cultures": {"Japanese": 100.0}}}
	var view := {"province": p}
	ui.show_province(view)
	ui._tabs.current_tab = 2
	var panel: PanelContainer = ui._population_panel
	await process_frame
	_check(not panel.visible, "No growth invented for the opening month")
	p.jp_population = {"month": 1, "event_delta": -100}
	ui.show_province(view)
	_check(panel.visible and ui._fields.growth.text == "−100" and not ui._population_breakdown.visible, "Events before the first census")
	_check(not panel.tooltip_text.contains("per year"), "No invented rate")
	p.jp_population = {"month": 2, "natural": 7, "incoming": 54, "outgoing": 13, "urbanized": -11,
		"annual_rate": 0.5, "capacity": 11800, "pressures": "occupation, war, unrest, instability, war exhaustion, heavy taxation, poor harvest, overcrowding, trade jobs, improved roads",
		"destination": "Osaka", "event_delta": -200}
	p.jp_vacancies = {"urban": 31, "rural": 20}
	ui.show_province(view)
	await process_frame
	await process_frame
	_check(panel.is_visible_in_tree() and panel.get_parent() == ui.page_body("Society"), "Society report visible")
	_check(ui._population_month.text == "Feb 1400", "Calendar month of posting")
	_check(ui._fields.growth.text == "+48" and ui._fields.migration.text == "+41" and ui._fields.natural.text == "+7", "Only actual growth and external movement count")
	_check(ui._population_events.visible and ui._fields.event_delta.text == "−200", "Separate event impact")
	_check(ui._fields.growth.get_theme_color("font_color") != ui._fields.event_delta.get_theme_color("font_color"), "Signed colors")
	for fragment: String in ["+0.50%", "54 in, 13 out", "Osaka", "11 moved to the countryside", "11 800", "31 urban, 20 rural", "war exhaustion", "improved roads"]:
		_check(panel.tooltip_text.contains(fragment), "Hover " + fragment)
	for line: String in panel.tooltip_text.split("\n"):
		_check(line.length() <= 56, "Factors wrap at readable width")
	_check(panel.mouse_filter == Control.MOUSE_FILTER_PASS, "Scroll events reach the tab")
	for child: Node in panel.find_children("*", "Control", true, false):
		_check((child as Control).mouse_filter == Control.MOUSE_FILTER_IGNORE, "Uniform hover surface")
	print("Panel with event ", panel.size, " sidebar ", ui.size)
	_check(panel.size.y <= 100 and panel.size.x <= 394, "Panel fits a narrow sidebar")
	var count: int = ui.get_debug_stats().render_count
	ui.show_province(view)
	_check(ui.get_debug_stats().render_count == count, "Skip identical reports")
	p.jp_population = {"month": 13, "natural": -10, "incoming": 2, "outgoing": 13, "urbanized": 8, "capacity": 8000, "annual_rate": -0.5}
	p.erase("jp_vacancies")
	ui.show_province(view)
	await process_frame
	await process_frame
	_check(ui._population_month.text == "Jan 1401" and ui._fields.growth.text == "−21", "Negative change and year rollover")
	_check(not ui._population_events.visible and not panel.tooltip_text.contains("Osaka") and not panel.tooltip_text.contains("Open jobs"), "No stale context")
	_check(panel.tooltip_text.contains("8 moved to town"), "Positive urbanization")
	print("Panel without event ", panel.size)
	_check(panel.size.y <= 74, "Short, two-row summary")
	p.water = true
	ui.show_province(view)
	_check(not panel.visible, "Water hidden")
	p.water = false
	ui.show_province(view)
	_check(panel.visible, "Returning to land restores the report")
	var other := p.duplicate(true)
	other.erase("jp_population")
	other.id = "OTHER"
	ui.show_province({"province": other})
	await process_frame
	_check(not panel.visible and panel.tooltip_text.is_empty(), "Other maps have no report")
	ui.free()
	if failures == 0: print("PASS Japan population summary")
	quit(0 if failures == 0 else 1)
