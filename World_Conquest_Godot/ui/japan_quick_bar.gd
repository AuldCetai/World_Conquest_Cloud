extends HBoxContainer
## Japan-only actions use the existing selection, inspector and nation menus.
const Keys = preload("res://ui/keybindings.gd")
const Style = preload("res://ui/campaign_style.gd")
const ITEMS := {
	"capital": ["Capital", "market", "Centre on your capital and show its details."],
	"army": ["Army", "army", "Cycle through your armies and centre the map on each one."],
	"build": ["Build", "development", "Show buildings in your selected province, or in your capital."],
	"recruit": ["Recruit", "manpower", "Show available units in your selected province, or in your capital."],
	"finance": ["Finance", "income", "Open the budget and trade routes."],
	"tech": ["Tech", "culture", "Open technology and choose research."],
	"clan": ["Clan", "stability", "Manage succession, family education, marriages and legacy."],
	"diplomacy": ["Diplomacy", "diplomacy", "Open clan diplomacy, then click provinces on the map to switch clans."],
}
var app: Control

func setup(host: Control) -> void:
	app = host
	name = "JapanQuickBar"
	hide()
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	alignment = BoxContainer.ALIGNMENT_END
	add_theme_constant_override("separation", 3)
	for action: String in ITEMS:
		var button := Button.new()
		button.name = action
		button.toggle_mode = action == "diplomacy"
		button.focus_mode = Control.FOCUS_NONE
		button.accessibility_name = Keys.TITLES[action]
		button.pressed.connect(_request.bind(action))
		add_child(button)
		var row := HBoxContainer.new()
		row.name = "Caption"
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_theme_constant_override("separation", 4)
		row.alignment = BoxContainer.ALIGNMENT_CENTER
		button.add_child(row)
		row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		row.add_child(Style.icon(ITEMS[action][1], 19))
		for key: String in ["Title","Key"]:
			var label := Label.new()
			label.name = key
			label.mouse_filter = Control.MOUSE_FILTER_IGNORE
			label.add_theme_font_size_override("font_size", 14 if key == "Title" else 12)
			label.add_theme_color_override("font_color", Color("#fff1d2") if key == "Title" else Color("#edbf70"))
			row.add_child(label)
		row.get_node("Title").text = ITEMS[action][0]
	app.resized.connect(refresh_hints)
	visibility_changed.connect(refresh_hints)

func refresh_hints() -> void:
	if not visible: return
	for action: String in ITEMS:
		var button := get_node(action) as Button
		var row := button.get_node("Caption") as HBoxContainer
		var key := row.get_node("Key") as Label
		var dark_ink := not bool(app.dark_theme) or button.button_pressed
		row.get_node("Title").add_theme_color_override("font_color",Color("#271f17") if dark_ink else Color("#fff1d2"))
		key.add_theme_color_override("font_color",Color("#583716") if dark_ink else Color("#edbf70"))
		var hint := Keys.caption(action)
		key.text = hint
		key.visible = app.size.x >= 1400 and hint.length() <= 3
		row.get_node("Title").visible = app.size.x >= 1210 or action == "diplomacy"
		button.custom_minimum_size = Vector2(row.get_combined_minimum_size().x + 14, 34)
		button.tooltip_text = "%s  ·  %s\n%s" % [Keys.TITLES[action], hint, ITEMS[action][2]]

func _available() -> bool:
	if not is_visible_in_tree() or app.state.is_empty() or app._quitting or is_instance_valid(app.editor_view):
		return false
	if not app.state.get("events", []).is_empty(): return false
	for popup: Window in get_viewport().get_embedded_subwindows():
		if popup.visible and (popup.exclusive or popup.has_focus()): return false
	return true

func handle_key(event: InputEventKey) -> bool:
	if not visible or event.echo or not event.pressed: return false
	var focused := get_viewport().gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit: return false
	var code := Keys.code_for(event)
	if code == 0: return false
	for action: String in ITEMS:
		if code == Keys.code(action) and _available():
			_request(action)
			return true
	return false

func _request(action: String) -> void:
	if action == "diplomacy":
		# Reflect the open panel, even if a pending event blocks this request.
		get_node("diplomacy").set_pressed_no_signal(is_instance_valid(app._diplomacy_dock))
	app._after_day(self, _execute.bind(action, app._campaign_generation))

func _execute(action: String, generation: int) -> void:
	if generation != app._campaign_generation or not _available(): return
	match action:
		"diplomacy": app._toggle_map_diplomacy()
		"finance", "tech": app._open_nation_management(Keys.TITLES[action])
		"clan":
			app._open_nation_management("Country")
			var panel = app._nation_panel.bodies.Country.get_child(0)
			panel.current_tab = 0
			panel.current_tab = panel.get_node("Dynasties").get_index()
			app.PopupLayout.fit(app._nation_dialog)
		"army": _next_army()
		_: _province_page("Details" if action == "capital" else Keys.TITLES[action])

func _next_army() -> void:
	var armies: Array[Dictionary] = []
	for army: Dictionary in app.state.get("armies", []):
		if army.owner == app.state.player_tag and int(army.get("men", 1)) > 0:
			armies.append(army)
	if armies.is_empty():
		app._message("No field armies. Recruit a unit in one of your provinces.")
		_province_page("Recruitment")
		return
	var index := 0
	for i in armies.size():
		if str(armies[i].id) == app.selected_army:
			index = (i + 1) % armies.size()
			break
	app._select_army(str(armies[index].id), false)
	app.world_map.focus_province(armies[index].province)

func _province_page(section: String) -> void:
	app._close_diplomacy_dock()
	var player: String = app.state.player_tag
	var province: String = app.selected_province
	var capital: String = app.state.countries.get(player, {}).get("capital", "")
	var centre: bool = section == "Details" or app.state.territory_owner.get(province) != player
	if centre: province = capital
	if province.is_empty() or app.state.territory_owner.get(province) != player:
		app._message("Select one of your provinces first.")
		return
	if province != app.selected_province or not app.sidebar.visible:
		app._select_province(province)
	var inspector := app._province_inspector as Control
	var page := inspector.page_body(section).get_parent() as ScrollContainer
	inspector._tabs.current_tab = page.get_index()
	app.sidebar.scroll_vertical = 0
	page.scroll_vertical = 0
	if centre: app.world_map.focus_province(province)
