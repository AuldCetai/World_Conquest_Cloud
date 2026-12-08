extends Control

signal day_advanced

const Native = preload("res://ui/native_campaign.gd")
const WorldMap = preload("res://map/WorldMap.tscn")
const EconomyWindow = preload("res://ui/economy_window.gd")
const FinanceMenu = preload("res://ui/finance_menu.gd")
const TradeRoutesMenu = preload("res://ui/trade_routes_menu.gd")
const SpeedControl = preload("res://ui/speed_control.gd")
const CampaignStyle = preload("res://ui/campaign_style.gd")
const ProvinceInspector = preload("res://ui/province_inspector.gd")
const ECONOMY_BACKDROP = preload("res://ui/economy_backdrop.gdshader")
const PALETTE := {"bg": "#ded6c9", "panel": "#cec5b6", "field": "#f3eee6", "text": "#302d29", "muted": "#625c53", "accent": "#78634c", "button": "#c0b9ad", "hover": "#ece6db", "selected": "#a89d8b"}
const MONTHS := ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const DAY_INTERVALS := [6.0, 3.0, 1.0, 0.12]
const NATIVE_MAP_MODES := ["Local Culture", "Primary Culture", "Religion", "Development", "Infrastructure",
	"Claims", "Unrest", "Relations", "Army strength", "Economy"]

var scenarios: Array = []
var current_scenario: Dictionary = {}
var map_catalog: Dictionary = {}
var state: Dictionary = {}
var rule_data: Dictionary = {}
var selected_province := ""
var selected_army := ""
var dark_theme := true
var world_map
var timer: Timer
var campaign_interface: VBoxContainer
var toolbar: HBoxContainer
var _game_actions: PopupMenu
var _map_actions: PopupMenu
var _campaign_tabs: TabContainer
var _hud_frames: Dictionary = {}
var country_flag: TextureRect
var date_label: Label
var treasury_label: Label
var manpower_label: Label
var stability_label: Label
var speed: SpeedControl
var notice: Label
var _notice_icon: Label
var _province_inspector: ProvinceInspector
var building_menu: OptionButton
var recruitment_text: Label
var army_menu: OptionButton
var journal: RichTextLabel
var setup_window: AcceptDialog
var scenario_menu: OptionButton
var country_menu: OptionButton
var setup_flag: TextureRect
var target_dialog: AcceptDialog
var target_country := ""
var event_dialog: AcceptDialog
var editor_view: Control
var _clock_level := 1
var _resume_after_event := false
var current_map_mode := "Political"
var _advancing := false
var _campaign_generation := 0
var _economy_window: EconomyWindow
var _economy_shade: ColorRect
var _finance_menu: FinanceMenu
var _trade_routes_menu: TradeRoutesMenu
var _selected_market := ""


func _ready() -> void:
	set_process(false)
	_build_interface()
	resized.connect(_resize_economy_window)
	rule_data = Native.rules()
	scenarios = Native.read_json("res://data/scenarios/index.json").get("scenarios", [])
	if not Native.invoke("ping").get("ok", false):
		_message("The C++ library could not be loaded. Rebuild it with tools/build_native.cmd.")
		return
	if "--smoke" not in OS.get_cmdline_user_args():
		_show_setup()


func _style(color: String, border: String, padding: int = 5) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(color)
	style.border_color = Color(border)
	style.set_border_width_all(1)
	style.content_margin_left = padding
	style.content_margin_right = padding
	style.content_margin_top = padding
	style.content_margin_bottom = padding
	return style


func _apply_theme() -> void:
	theme = CampaignStyle.make_theme() if dark_theme else _classic_theme()
	$Backdrop.color = CampaignStyle.NAVY if dark_theme else Color(PALETTE.bg)
	if is_instance_valid(_campaign_tabs):
		_campaign_tabs.theme = CampaignStyle.parchment_theme() if dark_theme else null
	for popup: PopupMenu in [_game_actions, _map_actions]:
		if is_instance_valid(popup):
			popup.theme = theme
	for frame: PanelContainer in _hud_frames:
		var original: StyleBox = _hud_frames[frame]
		var box := original
		if not dark_theme:
			box = _style(PALETTE.panel, PALETTE.accent)
			for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
				box.set_content_margin(side, original.get_content_margin(side))
		frame.add_theme_stylebox_override("panel", box)


func _classic_theme() -> Theme:
	var colors := PALETTE
	var t := Theme.new()
	var system_font := SystemFont.new()
	system_font.font_names = PackedStringArray(["Segoe UI", "Arial"])
	t.default_font = system_font
	t.default_font_size = 14
	for type in ["Label", "CheckButton", "CheckBox", "Button", "MenuButton", "OptionButton", "PopupMenu", "SpinBox", "RichTextLabel", "TabContainer", "LineEdit"]:
		for color_type in ["font_color", "font_focus_color", "font_hover_color", "font_pressed_color", "font_selected_color", "font_unselected_color", "default_color"]:
			t.set_color(color_type, type, Color(colors.text))
	for type in ["Button", "MenuButton", "OptionButton"]:
		t.set_stylebox("normal", type, _style(colors.button, colors.accent, 6))
		t.set_stylebox("hover", type, _style(colors.hover, colors.accent, 6))
		t.set_stylebox("pressed", type, _style(colors.selected, colors.accent, 6))
	t.set_stylebox("panel", "PanelContainer", _style(colors.panel, colors.accent))
	t.set_stylebox("panel", "PopupMenu", _style(colors.field, colors.accent))
	t.set_stylebox("panel", "TabContainer", _style(colors.field, colors.accent, 8))
	t.set_stylebox("tab_selected", "TabContainer", _style(colors.field, colors.accent, 7))
	t.set_stylebox("tab_unselected", "TabContainer", _style(colors.panel, colors.accent, 7))
	return t


func _button(parent: Node, title: String, action: Callable, wait_for_day: bool = true) -> Button:
	var button := Button.new()
	button.text = title
	if wait_for_day:
		button.pressed.connect(func(): _after_day(button, action))
	else:
		button.pressed.connect(action)
	parent.add_child(button)
	return button


func _after_day(source: Object, action: Callable) -> void:
	while _advancing:
		await day_advanced
	if is_instance_valid(source) and not source.is_queued_for_deletion() and action.is_valid():
		action.call()


func _label(parent: Node, title: String = "") -> Label:
	var label := Label.new()
	label.text = title
	parent.add_child(label)
	return label


func _action_menu(names: Array, actions: Array) -> PopupMenu:
	var popup := PopupMenu.new()
	popup.theme = theme
	for i in range(names.size()):
		popup.add_item(names[i], i)
	popup.id_pressed.connect(func(id: int) -> void: _after_day(popup, actions[id]))
	add_child(popup)
	return popup


func _open_action_menu(popup: PopupMenu) -> void:
	var origin := Vector2i(toolbar.global_position + Vector2(0, toolbar.size.y + 3.0))
	if not get_viewport().gui_embed_subwindows:
		origin += get_window().position
	popup.popup(Rect2i(origin, Vector2i.ZERO))


func _hud_frame(kind: String) -> PanelContainer:
	var panel := CampaignStyle.frame(kind)
	_hud_frames[panel] = panel.get_theme_stylebox("panel")
	panel.theme = null
	return panel


func _hud_stat(parent: HBoxContainer, text: String, symbol: String) -> Label:
	var group := HBoxContainer.new()
	group.add_theme_constant_override("separation", 8)
	group.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	group.add_child(CampaignStyle.icon(symbol, 25))
	parent.add_child(group)
	var label := _label(group, text)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return label


func _hud_divider(parent: HBoxContainer) -> void:
	var divider := VSeparator.new()
	divider.custom_minimum_size = Vector2(1, 25)
	divider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var rule := StyleBoxLine.new()
	rule.vertical = true
	rule.color = Color("#927746")
	divider.add_theme_stylebox_override("separator", rule)
	parent.add_child(divider)


func _build_interface() -> void:
	var backdrop := ColorRect.new()
	backdrop.name = "Backdrop"
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(backdrop)
	_apply_theme()
	var root := VBoxContainer.new()
	campaign_interface = root
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 7)
	add_child(root)
	toolbar = HBoxContainer.new()
	toolbar.name = "CampaignToolbar"
	toolbar.add_theme_constant_override("separation", 7)
	root.add_child(toolbar)
	_game_actions = _action_menu(["New Campaign", "Save Campaign", "Load Campaign", "Map Editor", "Advance One Day", "Interface Theme", "Exit"],
		[_show_setup, func(): _file_dialog(true), func(): _file_dialog(false), _open_editor, func(): advance(1), _change_theme, func(): get_tree().quit()])
	var mode_names := ["Political", "Ownership (polygons)", "Terrain", "Terrain type", "Trade goods", "Areas", "Regions",
		"Markets", "Local Culture", "Primary Culture", "Religion", "Development", "Infrastructure", "Claims", "Unrest",
		"Relations", "Army strength", "Economy"]
	var mode_actions: Array = []
	for mode in mode_names:
		mode_actions.append(func(): _choose_map_mode(mode))
	mode_names.append_array(["Reset View", "Province Names", "Country Names"])
	mode_actions.append_array([world_fit, func(): _toggle_labels("province_names"), func(): _toggle_labels("country_names")])
	_map_actions = _action_menu(mode_names, mode_actions)
	_button(toolbar, "Society", _open_society).custom_minimum_size = Vector2(123, 40)
	_button(toolbar, "Finance", _open_finance).custom_minimum_size = Vector2(123, 40)
	_button(toolbar, "Technology", _open_technology).custom_minimum_size = Vector2(135, 40)
	var filler := Control.new()
	filler.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	toolbar.add_child(filler)
	date_label = _label(toolbar, "1 Jan 1400")
	date_label.add_theme_font_size_override("font_size", 19)
	date_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	var panel := _hud_frame("strip")
	root.add_child(panel)
	var strip := HBoxContainer.new()
	strip.add_theme_constant_override("separation", 14)
	panel.add_child(strip)
	country_flag = TextureRect.new()
	country_flag.custom_minimum_size = Vector2(52, 33)
	country_flag.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	country_flag.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	strip.add_child(country_flag)
	treasury_label = _hud_stat(strip, "Gold —", "income")
	_hud_divider(strip)
	manpower_label = _hud_stat(strip, "Manpower —", "manpower")
	_hud_divider(strip)
	stability_label = _hud_stat(strip, "Stability —", "scale")
	var gap := Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	strip.add_child(gap)
	_button(strip, "+", func(): world_map.zoom_in(), false).custom_minimum_size = Vector2(37, 39)
	_button(strip, "−", func(): world_map.zoom_out(), false).custom_minimum_size = Vector2(37, 39)
	_button(strip, "Advance One Day", func(): advance(1), false).custom_minimum_size = Vector2(156, 39)
	speed = SpeedControl.new()
	speed.name = "CampaignSpeed"
	speed.speed_requested.connect(_set_clock_level)
	speed.pause_requested.connect(_toggle_clock)
	strip.add_child(speed)
	var columns := HSplitContainer.new()
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root.add_child(columns)
	var map_frame := _hud_frame("map")
	map_frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	columns.add_child(map_frame)
	world_map = WorldMap.instantiate()
	world_map.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	map_frame.add_child(world_map)
	world_map.province_selected.connect(_select_province)
	world_map.army_selected.connect(_select_army)
	world_map.province_context_requested.connect(_map_context)
	world_map.load_failed.connect(_message)
	var sidebar := VBoxContainer.new()
	sidebar.custom_minimum_size.x = 426
	columns.add_child(sidebar)
	var tabs := TabContainer.new()
	_campaign_tabs = tabs
	tabs.name = "CampaignInspectorTabs"
	tabs.theme = CampaignStyle.parchment_theme()
	tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sidebar.add_child(tabs)
	var location := VBoxContainer.new()
	location.name = "Location Details"
	tabs.add_child(location)
	_province_inspector = ProvinceInspector.new()
	_province_inspector.name = "ProvinceInspector"
	_province_inspector.size_flags_vertical = Control.SIZE_EXPAND_FILL
	location.add_child(_province_inspector)
	var focus := HBoxContainer.new()
	location.add_child(focus)
	for kind in ["Agriculture", "Commerce", "Infrastructure"]:
		_button(focus, kind, func(): _act("focus", {"province": selected_province, "focus": kind})).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var build_bar := HBoxContainer.new()
	location.add_child(build_bar)
	building_menu = OptionButton.new()
	building_menu.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	build_bar.add_child(building_menu)
	for kind in Native.read_json("res://data/content/trade_type_1.json").get("buildings", {}).keys():
		building_menu.add_item(kind)
	_button(build_bar, "Build", func(): _build_selected(false))
	_button(build_bar, "Remove", func(): _build_selected(true))
	var province_actions := HBoxContainer.new()
	location.add_child(province_actions)
	_button(province_actions, "Fabricate Claim", func(): _act("project", {"province": selected_province, "kind": "claim"}))
	_button(province_actions, "Core Province", func(): _act("project", {"province": selected_province, "kind": "core"}))
	var military := VBoxContainer.new()
	military.name = "Recruitment"
	tabs.add_child(military)
	recruitment_text = _label(military)
	recruitment_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for kind in ["Infantry", "Cavalry", "Artillery"]:
		_button(military, "Recruit " + kind, func(): _act("recruit", {"unit": kind, "province": selected_province}))
	_button(military, "Cancel Recruitment", func(): _act("cancel_recruit"))
	military.add_child(HSeparator.new())
	army_menu = OptionButton.new()
	army_menu.item_selected.connect(func(i: int): _select_army(str(army_menu.get_item_metadata(i))))
	military.add_child(army_menu)
	_button(military, "Replenish", func(): _act("replenish", {"army": selected_army}))
	_button(military, "Retreat", func(): _act("retreat", {"army": selected_army}))
	_button(military, "Stop Movement", func(): _act("stop_move", {"army": selected_army})).tooltip_text = "Shift+S"
	_button(military, "Generals", _open_generals)
	_button(military, "Army Commands", _open_army_commands)
	var logs := VBoxContainer.new()
	logs.name = "Logs"
	tabs.add_child(logs)
	journal = RichTextLabel.new()
	journal.scroll_following = true
	journal.size_flags_vertical = Control.SIZE_EXPAND_FILL
	logs.add_child(journal)
	var status_bar := _hud_frame("status")
	root.add_child(status_bar)
	var status_row := HBoxContainer.new()
	status_row.custom_minimum_size.y = 24
	status_bar.add_child(status_row)
	_notice_icon = _label(status_row, "ⓘ")
	_notice_icon.add_theme_color_override("font_color", CampaignStyle.GOLD)
	_notice_icon.hide()
	notice = _label(status_row)
	notice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	notice.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	notice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	timer = Timer.new()
	timer.timeout.connect(func():
		if not _advancing and state.get("events", []).is_empty():
			advance(1))
	add_child(timer)
	_refresh_clock_indicator()


func _texture(path: String) -> Texture2D:
	if path.is_empty() or not FileAccess.file_exists(path):
		return null
	if FileAccess.file_exists(path + ".import") and ResourceLoader.exists(path):
		var texture = load(path)
		if texture is Texture2D:
			return texture
	var image := Image.load_from_file(ProjectSettings.globalize_path(path))
	return ImageTexture.create_from_image(image) if image != null and not image.is_empty() else null


func _change_theme() -> void:
	dark_theme = not dark_theme
	_apply_theme()


func _toggle_labels(key: String) -> void:
	key = "show_" + key
	var value := not bool(world_map.get_meta(key, false))
	world_map.set_meta(key, value)
	world_map.set_display_options({key: value})


func _choose_map_mode(mode: String) -> void:
	current_map_mode = mode
	var values: Dictionary = {}
	if not state.is_empty() and mode in NATIVE_MAP_MODES:
		values = Native.invoke("map_layer", {"mode": mode}).get("colors", {})
	world_map.set_map_mode(mode, values)


func world_fit() -> void:
	world_map.fit_map()


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo or event.keycode != KEY_SPACE:
		return
	if event.shift_pressed or event.ctrl_pressed or event.alt_pressed or event.meta_pressed:
		return
	if state.is_empty() or is_instance_valid(editor_view):
		return
	var focused := get_viewport().gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit:
		return
	for popup: Window in get_viewport().get_embedded_subwindows():
		if popup.visible and (popup.exclusive or popup.has_focus()):
			return
	get_viewport().set_input_as_handled()
	_toggle_clock()


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and not is_instance_valid(editor_view):
		match event.keycode:
			KEY_F1:
				_open_action_menu(_game_actions)
				get_viewport().set_input_as_handled()
			KEY_F2:
				_open_action_menu(_map_actions)
				get_viewport().set_input_as_handled()
			KEY_R: world_fit()
			KEY_S:
				if event.shift_pressed and not selected_army.is_empty():
					_act("stop_move", {"army": selected_army})
					get_viewport().set_input_as_handled()
			KEY_ESCAPE:
				selected_army = ""
				selected_province = ""
				world_map.set_selected_province("")
				_province_inspector.clear_details()
				_update_army_selection()


func _show_setup(preferred_map: String = "") -> void:
	_pause_clock()
	if is_instance_valid(setup_window):
		setup_window.hide()
		setup_window.queue_free()
	setup_window = AcceptDialog.new()
	setup_window.title = "World Conquest Setup"
	setup_window.ok_button_text = "Start Game"
	var body := VBoxContainer.new()
	body.custom_minimum_size = Vector2(620, 135)
	setup_window.add_child(body)
	_label(body, "Campaign map")
	scenario_menu = OptionButton.new()
	body.add_child(scenario_menu)
	var first_ready := -1
	for entry in scenarios:
		var i := scenario_menu.item_count
		scenario_menu.add_item(entry.name if entry.ready else entry.name + " (geometry unavailable)")
		scenario_menu.set_item_metadata(i, entry)
		scenario_menu.set_item_disabled(i, not entry.ready)
		if entry.ready and (first_ready < 0 or entry.map == preferred_map):
			first_ready = i
	_label(body, "Country")
	var country_row := HBoxContainer.new()
	body.add_child(country_row)
	country_menu = OptionButton.new()
	country_menu.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	country_row.add_child(country_menu)
	setup_flag = TextureRect.new()
	setup_flag.custom_minimum_size = Vector2(48, 34)
	setup_flag.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	setup_flag.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	country_row.add_child(setup_flag)
	add_child(setup_window)
	scenario_menu.item_selected.connect(_setup_map_selected)
	country_menu.item_selected.connect(_setup_country_selected)
	setup_window.confirmed.connect(func():
		if scenario_menu.selected >= 0 and country_menu.selected >= 0:
			var chosen: Dictionary = country_menu.get_item_metadata(country_menu.selected)
			start_campaign(scenario_menu.get_item_metadata(scenario_menu.selected), str(chosen.tag)))
	if first_ready >= 0:
		scenario_menu.select(first_ready)
		_setup_map_selected(first_ready)
	setup_window.popup_centered()


func _setup_map_selected(index: int) -> void:
	country_menu.clear()
	var entry: Dictionary = scenario_menu.get_item_metadata(index)
	var map := Native.read_json(entry.map)
	var first := 0
	for tag in map.get("countries", {}):
		if tag == "Neutral" or not map.countries[tag].get("playable", true):
			continue
		var country: Dictionary = map.countries[tag]
		var i := country_menu.item_count
		country_menu.add_item("%s — %s" % [tag, country.name])
		country_menu.set_item_metadata(i, country)
		if tag == "JASH" or tag == "SWED":
			first = i
	if country_menu.item_count > 0:
		country_menu.select(first)
		_setup_country_selected(first)


func _setup_country_selected(index: int) -> void:
	var country: Dictionary = country_menu.get_item_metadata(index)
	setup_flag.texture = _texture(country.get("flag_texture", ""))
	# Retain the complete country record so the flag and current tag stay in sync.


func start_campaign(entry: Dictionary, country: String) -> bool:
	if not entry.get("ready", false):
		_message("This scenario requires its original province geometry.")
		return false
	var catalog := Native.read_json(entry.map)
	var payload := rule_data.duplicate()
	payload.map_json = FileAccess.get_file_as_string(entry.map)
	payload.map_path = ProjectSettings.localize_path(str(entry.map))
	payload.country = country
	payload.seed = 235 if "--smoke" in OS.get_cmdline_user_args() else int(randi())
	var response := Native.invoke("start", payload)
	if not response.ok:
		_message(response.get("message", "Could not start campaign."))
		return false
	return _open_map(entry, catalog, response)


func _open_map(entry: Dictionary, catalog: Dictionary, response: Dictionary) -> bool:
	if not world_map.load_scenario(entry.map, entry.polygons):
		return false
	_resume_after_event = false
	_pause_clock()
	_campaign_generation += 1
	_close_economy_window()
	_selected_market = ""
	current_scenario = entry
	map_catalog = catalog
	selected_province = ""
	selected_army = ""
	_province_inspector.clear_details()
	_render_state(response)
	var country: Dictionary = state.countries[state.player_tag]
	country_flag.texture = _texture(country.get("flag_texture", ""))
	var capital: String = country.get("capital", "")
	if not capital.is_empty():
		world_map.focus_province(capital, 1.7)
		_select_province(capital)
	return true


func _message(message: String) -> void:
	notice.text = message
	_notice_icon.visible = not message.is_empty()


func _act(command: String, payload: Dictionary = {}) -> void:
	while _advancing:
		await day_advanced
	if state.is_empty():
		return
	var response := Native.invoke(command, payload)
	_message(response.get("message", response.get("reason", "")))
	if response.get("ok", false):
		_render_state(Native.invoke("snapshot"))


func advance(days: int) -> void:
	while _advancing:
		await day_advanced
	if state.is_empty():
		return
	var mode := current_map_mode if current_map_mode in NATIVE_MAP_MODES else ""
	var response := Native.invoke("advance_background", {"days": days, "map_overlay": mode, "compact_snapshot": true})
	if not response.get("ok", false):
		_finish_advance(response)
		return
	_advancing = true
	set_process(true)
	await day_advanced


func _process(_delta: float) -> void:
	var response := Native.invoke("poll_advance")
	if response.get("pending", false):
		return
	set_process(false)
	_advancing = false
	_finish_advance(response)
	day_advanced.emit()


func _finish_advance(response: Dictionary) -> void:
	if not response.get("ok", false):
		_pause_clock()
		_message(response.get("message", "Could not advance."))
		return
	_render_state(response)


func _set_clock_level(level: int) -> void:
	if level < 1 or level > DAY_INTERVALS.size() or level == _clock_level:
		return
	_clock_level = level
	if timer.is_stopped():
		_refresh_clock_indicator()
	else:
		_run_clock()


func _toggle_clock() -> void:
	if state.is_empty() or state.get("game_over", false):
		return
	if not timer.is_stopped():
		_pause_clock()
	elif state.get("events", []).is_empty():
		_run_clock()
	else:
		_defer_next_event()


func _run_clock() -> void:
	timer.start(DAY_INTERVALS[_clock_level - 1])
	_refresh_clock_indicator()


func _pause_clock() -> void:
	timer.stop()
	_refresh_clock_indicator()


func _refresh_clock_indicator() -> void:
	speed.set_clock(_clock_level, timer.is_stopped())


func _render_state(next: Dictionary) -> void:
	if not next.get("ok", false):
		return
	state = next
	var date: Dictionary = state.date
	date_label.text = "%d %s %d" % [date.day, MONTHS[int(date.month) - 1], date.year]
	var country: Dictionary = state.countries[state.player_tag]
	treasury_label.text = "Gold %.2f" % country.get("treasury", 0.0)
	stability_label.text = "Stability %d" % country.get("stability", 0)
	manpower_label.text = "Manpower %d / %d" % [state.military.manpower, state.military.manpower_capacity]
	var queue: Array = state.military.recruitment_queue
	recruitment_text.text = "Soldiers %d / %d\nQueue: %d order(s)" % [state.military.men, state.military.army_capacity, queue.size()]
	army_menu.clear()
	for item in state.armies:
		item.selected = str(item.id) == selected_army
		if item.owner == state.player_tag:
			army_menu.add_item("%s · %d men" % [item.get("name", str(item.id)), item.get("men", 0)])
			army_menu.set_item_metadata(army_menu.item_count - 1, str(item.id))
			if item.selected:
				army_menu.select(army_menu.item_count - 1)
	world_map.apply_state(state)
	if current_map_mode in NATIVE_MAP_MODES:
		var layer: Dictionary = state.get("map_overlay", {})
		if layer.get("mode") == current_map_mode:
			world_map.set_map_mode(current_map_mode, layer.colors)
		else:
			_choose_map_mode(current_map_mode)
	journal.text = "\n".join(PackedStringArray(state.log))
	if not selected_province.is_empty():
		_render_inspection(selected_province)
	if next.get("game_over", false):
		_resume_after_event = false
		_pause_clock()
		_message("The historical campaign concludes.")
	if "--smoke" not in OS.get_cmdline_user_args():
		_defer_next_event()


func _defer_next_event() -> void:
	call_deferred("_show_next_event")


func _show_next_event() -> void:
	if not is_inside_tree() or is_instance_valid(event_dialog) or state.get("events", []).is_empty():
		return
	if is_instance_valid(editor_view):
		if not editor_view.tree_exited.is_connected(_defer_next_event):
			editor_view.tree_exited.connect(_defer_next_event, CONNECT_ONE_SHOT)
		return
	for window: Window in find_children("*", "Window", true, false):
		if window.visible and window.exclusive:
			if not window.visibility_changed.is_connected(_defer_next_event):
				window.visibility_changed.connect(_defer_next_event, CONNECT_ONE_SHOT)
			if not window.tree_exited.is_connected(_defer_next_event):
				window.tree_exited.connect(_defer_next_event, CONNECT_ONE_SHOT)
			return
	var item: Dictionary = state.events[0]
	if not timer.is_stopped():
		_resume_after_event = true
		_pause_clock()
	event_dialog = AcceptDialog.new()
	event_dialog.title = item.get("heading", "Campaign Event")
	var body := VBoxContainer.new()
	body.custom_minimum_size.x = 560
	event_dialog.add_child(body)
	var images := Native.read_json("res://data/events/wc_image_map.json")
	var image_path = images.get("images", {}).get(item.get("image", "img_event_001"), "")
	if image_path is String and not image_path.is_empty():
		var texture := _texture("res://assets/event_images/" + image_path.get_file())
		if texture != null:
			var art := TextureRect.new()
			art.texture = texture
			art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			art.custom_minimum_size.y = 220
			body.add_child(art)
	var title := _label(body, item.get("title", "Event"))
	title.add_theme_font_size_override("font_size", 20)
	_label(body, item.get("description", "")).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var options: Array = item.get("options", [])
	if item.get("type", "") == "choice":
		var i := 0
		for option in options:
			var index := i
			var choice := _button(body, option.get("label", "Choose"), func(): _event_answer(index))
			choice.tooltip_text = option.get("outcome", "")
			i += 1
		event_dialog.get_ok_button().hide()
	else:
		event_dialog.confirmed.connect(func(): _event_answer(-1))
	event_dialog.canceled.connect(func(): _event_answer(0 if item.get("type", "") == "choice" else -1))
	add_child(event_dialog)
	event_dialog.popup_centered()


func _event_answer(option: int) -> void:
	if not is_instance_valid(event_dialog) or state.get("events", []).is_empty():
		return
	var current: Dictionary = state.events[0]
	var closed := event_dialog
	event_dialog = null
	closed.hide()
	closed.queue_free()
	var result := Native.invoke("event", {"option": option})
	if result.get("ok", false):
		_render_state(result)
		if current.get("type", "") == "peace":
			call_deferred("_open_peace", current.get("target", ""))
		if result.get("events", []).is_empty() and _resume_after_event:
			_resume_after_event = false
			_run_clock()
	else:
		_message(result.get("message", "Could not answer the campaign event."))
		_defer_next_event()


func _select_province(province: String) -> void:
	selected_province = province
	world_map.set_selected_province(province)
	_render_inspection(province)


func _render_inspection(province: String) -> void:
	if province.is_empty():
		_province_inspector.clear_details()
		return
	if _advancing:
		return
	var view := Native.invoke("inspect", {"province": province})
	if not view.get("ok", false):
		_province_inspector.clear_details(view.get("message", "This location is unavailable."))
		return
	_province_inspector.show_province(view)


func _build_selected(remove: bool) -> void:
	if selected_province.is_empty() or building_menu.selected < 0:
		return
	_act("remove_building" if remove else "build", {"province": selected_province,
		"building": building_menu.get_item_text(building_menu.selected)})


func _select_army(id: String) -> void:
	for army in state.get("armies", []):
		if str(army.id) == id and army.owner == state.player_tag:
			selected_army = id
			_select_province(army.province)
			_update_army_selection()
			break


func _update_army_selection() -> void:
	if state.is_empty():
		return
	for army: Dictionary in state.armies:
		army.selected = str(army.id) == selected_army
	for i in range(army_menu.item_count):
		if army_menu.get_item_metadata(i) == selected_army:
			army_menu.select(i)
			break
	world_map.set_armies(state.armies)


func _map_context(id: String) -> void:
	if state.is_empty():
		return
	if not selected_army.is_empty() and not Input.is_key_pressed(KEY_SHIFT):
		if _player_army(selected_army).get("province") == id:
			_after_day(self, _stop_army_at.bind(selected_army, id))
		else:
			_act("move", {"army": selected_army, "province": id})
		return
	var tag: String = state.territory_owner.get(id, "Neutral")
	if tag != "Neutral" and tag != state.player_tag:
		_after_day(self, _diplomacy.bind(tag))


func _player_army(id: String) -> Dictionary:
	for army: Dictionary in state.get("armies", []):
		if army.get("id") == id and army.get("owner") == state.get("player_tag"):
			return army
	return {}


func _stop_army_at(army_id: String, province_id: String) -> void:
	var army := _player_army(army_id)
	if army.get("province") == province_id and army.get("status") == "moving":
		_act("stop_move", {"army": army_id})


func _dialog(title: String) -> VBoxContainer:
	var dialog := AcceptDialog.new()
	dialog.title = title
	dialog.exclusive = false
	dialog.ok_button_text = "Close"
	var body := VBoxContainer.new()
	body.custom_minimum_size = Vector2(560, 100)
	dialog.add_child(body)
	add_child(dialog)
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	return body


func _diplomacy(tag: String) -> void:
	var body := _dialog("Diplomacy — " + state.countries.get(tag, {}).get("name", tag))
	var at_war := false
	for war in state.military.wars:
		if war.get("a") == tag or war.get("b") == tag:
			at_war = true
			_label(body, "War score  %.1f" % war.get("score_for_country", 0))
	if at_war:
		_button(body, "Negotiate Peace", func(): _open_peace(tag))
		_button(body, "Offer White Peace", func(): _act("white_peace", {"country": tag}))
	else:
		for treaty in [["Improve Relations", "improve_relations"], ["Offer Alliance", "alliance"],
			["Dissolve Alliance", "end_alliance"], ["Non-Aggression Pact", "non_aggression"], ["Military Access", "access"]]:
			_button(body, treaty[0], func(): _act("treaty", {"country": tag, "action": treaty[1]}))
		_button(body, "Offer Vassalage", func(): _act("subject", {"country": tag, "kind": "vassal"}))
		_button(body, "Offer Tributary Status", func(): _act("subject", {"country": tag, "kind": "tributary"}))
		var choices: Dictionary = Native.invoke("war_options", {"country": tag}).get("options", {})
		var reasons := OptionButton.new()
		var goals := OptionButton.new()
		body.add_child(reasons)
		body.add_child(goals)
		for key in choices:
			reasons.add_item(choices[key].get("name", str(key).capitalize()))
			reasons.set_item_metadata(reasons.item_count - 1, key)
		var set_goals := func(index: int):
			goals.clear()
			for goal in choices[reasons.get_item_metadata(index)].get("goals", []):
				var label: String = str(goal[0]).capitalize()
				if goal.size() > 1 and goal[1] != null:
					label += " — " + map_catalog.provinces.get(goal[1], {}).get("name", str(goal[1]))
				goals.add_item(label)
				goals.set_item_metadata(goals.item_count - 1, goal)
		reasons.item_selected.connect(set_goals)
		if reasons.item_count > 0:
			set_goals.call(0)
		var declare := _button(body, "Declare War", func():
			if reasons.selected >= 0 and goals.selected >= 0:
				_act("declare_war", {"country": tag, "casus_belli": reasons.get_item_metadata(reasons.selected),
					"goal": goals.get_item_metadata(goals.selected)}))
		declare.disabled = reasons.item_count == 0
	body.get_parent().popup_centered()


func _open_peace(target: String) -> void:
	var result := Native.invoke("peace_offer", {"country": target})
	if not result.get("ok", false) or target.is_empty():
		return
	var body := _dialog("Peace Terms — " + state.countries.get(target, {}).get("name", target))
	if result.get("unconditional", false):
		_label(body, "Unconditional surrender")
	var tabs := TabContainer.new()
	tabs.custom_minimum_size = Vector2(560, 350)
	body.add_child(tabs)
	var widgets := {}
	for payer in [target, state.player_tag]:
		var tab := ScrollContainer.new()
		tab.name = "Demands" if payer == target else "Concessions"
		tabs.add_child(tab)
		var list := VBoxContainer.new()
		list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tab.add_child(list)
		var row_data := {"provinces": {}, "return_cores": {}, "liberate": []}
		widgets[payer] = row_data
		for field in [["gold", "Gold", 100000], ["reparations", "Monthly Reparations", 100000], ["months", "Months", 60]]:
			var row := HBoxContainer.new()
			list.add_child(row)
			var label := _label(row, field[1])
			label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			var spin := SpinBox.new()
			spin.max_value = field[2]
			row_data[field[0]] = spin
			row.add_child(spin)
		_label(list, "Provinces")
		var receiver: String = state.player_tag if payer == target else target
		for id in state.territory_owner:
			if state.territory_owner[id] != payer or map_catalog.provinces[id].water:
				continue
			if state.territory_controller[id] != receiver and not (payer == target and result.get("unconditional", false)):
				continue
			var check := CheckBox.new()
			check.text = map_catalog.provinces[id].name
			row_data.provinces[id] = check
			list.add_child(check)
		var cores: Dictionary = result.get("opponent_cores" if payer == target else "player_cores", {})
		for tag in cores.get("returns", {}):
			var check := CheckBox.new()
			check.text = "Return cores to " + state.countries.get(tag, {}).get("name", tag)
			row_data.return_cores[tag] = check
			list.add_child(check)
		if not cores.get("dormant", {}).is_empty():
			var check := CheckBox.new()
			check.text = "Release eligible nations"
			row_data.release_all = check
			row_data.liberate = cores.dormant.keys()
			list.add_child(check)
	var message := _label(body, "730-day truce")
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var prepare := func() -> Dictionary:
		var offer: Dictionary = result.offer.duplicate(true)
		offer.truce_days = 730
		for payer in widgets:
			var terms: Dictionary = offer.concessions[payer]
			var fields: Dictionary = widgets[payer]
			for key in ["gold", "reparations", "months"]:
				terms[key] = int(fields[key].value)
			for key in ["provinces", "return_cores"]:
				for selected in fields[key]:
					if fields[key][selected].button_pressed:
						terms[key].append(selected)
			if fields.has("release_all") and fields.release_all.button_pressed:
				terms.liberate = fields.liberate
		return offer
	var actions := HBoxContainer.new()
	body.add_child(actions)
	_button(actions, "Preview Terms", func():
		var preview := Native.invoke("peace_preview", {"offer": prepare.call()})
		message.text = preview.get("explanation", preview.get("message", "")))
	_button(actions, "Send Terms", func():
		var commit := Native.invoke("peace_commit", {"offer": prepare.call()})
		message.text = commit.get("message", commit.get("explanation", ""))
		if commit.get("ok", false):
			_render_state(Native.invoke("snapshot")))
	body.get_parent().popup_centered()


func _open_society() -> void:
	if state.is_empty():
		return
	var result := Native.invoke("society")
	var body := _dialog("Society")
	var culture_choice := OptionButton.new()
	for culture in result.get("cultures", {}):
		culture_choice.add_item(culture)
	var culture_row := HBoxContainer.new()
	body.add_child(culture_row)
	culture_row.add_child(culture_choice)
	_button(culture_row, "Raise Acceptance", func(): _change_culture(culture_choice, 1))
	_button(culture_row, "Lower Acceptance", func(): _change_culture(culture_choice, -1))
	var religion := OptionButton.new()
	for creed in result.get("religions", {}):
		religion.add_item(creed)
	var religion_row := HBoxContainer.new()
	body.add_child(religion_row)
	religion_row.add_child(religion)
	_button(religion_row, "Set State Religion", func():
		if religion.selected >= 0: _act("state_religion", {"religion": religion.get_item_text(religion.selected)}))
	for group in ["cultures", "religions"]:
		_label(body, group.capitalize())
		var lines := PackedStringArray()
		for key in result.get(group, {}):
			lines.append("%s: %.2f%%" % [key, result[group][key]])
		var text := _label(body, "  ·  ".join(lines))
		text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var nation: Dictionary = result.get("nation", {})
	_button(body, "Estates and Privileges", func(): _open_estates(nation, culture_choice))
	body.get_parent().popup_centered()


func _change_culture(choice: OptionButton, direction: int) -> void:
	if choice.selected >= 0:
		_act("culture_status", {"culture": choice.get_item_text(choice.selected), "direction": direction})


func _open_generals() -> void:
	if state.is_empty():
		return
	var body := _dialog("Generals")
	_button(body, "Hire General (50 gold)", func(): _act("hire_general"))
	var summary: Dictionary = Native.invoke("society").get("nation", {})
	for key in summary.get("leaders", {}):
		var leader: Dictionary = summary.leaders[key]
		_button(body, "Assign " + leader.get("name", str(key)), func():
			_act("assign_general", {"leader": key, "army": selected_army}))
	body.get_parent().popup_centered()


func _open_estates(nation: Dictionary, culture_choice: OptionButton) -> void:
	var body := _dialog("Estates")
	var rules := Native.read_json("res://data/content/nation_systems.json")
	var list := ScrollContainer.new()
	list.custom_minimum_size.y = 380
	body.add_child(list)
	var entries := VBoxContainer.new()
	entries.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_child(entries)
	var estates: Dictionary = nation.get("estates", {}).duplicate()
	estates.merge(nation.get("foreign_estates", {}), true)
	for name in estates:
		var estate: Dictionary = estates[name]
		if not estate.get("active", true):
			continue
		var kind: String = estate.get("type", name)
		_label(entries, "%s  ·  power %.1f  ·  loyalty %.1f" % [str(name).capitalize(), estate.get("power", 0), estate.get("loyalty", 0)])
		for privilege in rules.get("estate_privileges", {}).get(kind, {}):
			var box := CheckButton.new()
			box.text = str(privilege).capitalize()
			box.button_pressed = privilege in estate.get("privileges", [])
			box.toggled.connect(func(_value: bool): _act("privilege", {"estate": name, "privilege": privilege}))
			entries.add_child(box)
		if not estate.has("culture") and kind != "crown" and kind != "clansmen" and culture_choice.selected >= 0:
			var culture: String = culture_choice.get_item_text(culture_choice.selected)
			_button(entries, "Accept %s %s Estate" % [culture, kind.capitalize()],
				func(): _act("foreign_estate", {"culture": culture, "kind": kind}))
	body.get_parent().popup_centered()


func _open_army_commands() -> void:
	if state.is_empty() or selected_army.is_empty():
		_message("Select a friendly army first.")
		return
	var selected: Dictionary = {}
	for army in state.armies:
		if str(army.id) == selected_army:
			selected = army
	if selected.is_empty():
		return
	var body := _dialog("Army Commands")
	_label(body, selected.get("name", selected_army))
	for formation in ["line", "column", "wedge", "skirmish"]:
		_button(body, formation.capitalize(), func(): _act("formation", {"army": selected_army, "formation": formation}))
	var nearby: Array = []
	for army in state.armies:
		if army.owner == state.player_tag and army.province == selected.province:
			nearby.append(army.id)
	if nearby.size() > 1:
		_button(body, "Merge armies at this location", func(): _act("merge_armies", {"armies": nearby}))
	var composition := {}
	for regiment in selected.get("regiments", []):
		composition[regiment.unit] = composition.get(regiment.unit, 0) + 1
	if selected.get("regiments", []).size() > 1:
		for unit in composition:
			_button(body, "Split off one " + str(unit), func(): _act("split_army", {"army": selected_army, "composition": {unit: 1}}))
	body.get_parent().popup_centered()


func _open_editor() -> void:
	if is_instance_valid(editor_view):
		return
	var scene = load("res://editor/MapEditor.tscn")
	if scene == null:
		return
	var available := current_scenario
	if available.is_empty():
		for entry in scenarios:
			if entry.ready:
				available = entry
				break
	if available.is_empty():
		return
	_pause_clock()
	editor_view = scene.instantiate()
	editor_view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(editor_view)
	campaign_interface.hide()
	editor_view.back_requested.connect(_close_editor)
	editor_view.launch_configuration_requested.connect(_launch_configuration)
	editor_view.open_scenario(available.map, available.polygons)


func _close_editor() -> void:
	if is_instance_valid(editor_view):
		editor_view.queue_free()
		editor_view = null
		campaign_interface.show()


func _launch_configuration(map_path: String, polygon_path: String) -> void:
	map_path = ProjectSettings.localize_path(map_path)
	var catalog := Native.read_json(map_path)
	if catalog.is_empty():
		_message("Could not load configuration.")
		return
	_close_editor()
	var entry := {"id": catalog.id, "name": catalog.name, "map": map_path, "polygons": polygon_path, "ready": true}
	scenarios.append(entry)
	_show_setup(map_path)


func _open_finance() -> void:
	if state.is_empty():
		return
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false):
		_message(result.get("message", "Could not open Finance."))
		return
	var market: Dictionary = result.market
	var routes: Array[Dictionary] = []
	var forecast: Dictionary = market.get("forecast", {}).get("routes", {})
	for id: String in forecast:
		var row: Dictionary = forecast[id]
		routes.append({"id": id, "name": "%s → %s" % [
			_market_name(market, row.source), _market_name(market, row.target)],
			"source": row.source, "target": row.target,
			"export": row.get("accepted", 0.0), "profit": row.get("profit", 0.0)})
	var markets: Array[Dictionary] = []
	for hub: String in market.get("policies", {}):
		markets.append({"id": hub, "name": _market_name(market, hub)})
	markets.sort_custom(func(a: Dictionary, b: Dictionary): return a.name.naturalnocasecmp_to(b.name) < 0)
	if not market.get("policies", {}).has(_selected_market):
		var capital: String = state.countries[state.player_tag].get("capital", "")
		for hub: Dictionary in markets:
			if market.centres.get(hub.id) == capital:
				_selected_market = hub.id
				break
	_finance_menu = FinanceMenu.new()
	_trade_routes_menu = null
	_show_economy_page(_finance_menu, "Finance", 854)
	_finance_menu.setup(result.finance, state.countries[state.player_tag].budget, routes, markets, _selected_market)
	_finance_menu.budget_requested.connect(_set_finance_budget)
	_finance_menu.routes_requested.connect(func(hub: String, destination: String):
		_after_day(_finance_menu, _open_trade_routes.bind(hub, destination)))


func _market_name(market: Dictionary, id: String) -> String:
	return str(market.get("names", {}).get(id, id.capitalize()))


func _trade_destinations(market: Dictionary, hub: String) -> Array[Dictionary]:
	var destinations: Array[Dictionary] = []
	var shares: Dictionary = market.get("policies", {}).get(hub, {}).get("shares", {})
	var forecast: Dictionary = market.get("forecast", {}).get("routes", {})
	for target: String in market.get("centres", {}):
		if target == hub:
			continue
		var row: Dictionary = forecast.get("%s>%s" % [hub, target], {})
		destinations.append({"id": target, "name": _market_name(market, target),
			"share": shares.get(target, 0.0), "profit": row.get("profit", 0.0)})
	return destinations


func _open_trade_routes(hub: String, destination: String = "") -> void:
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false) or not result.market.get("policies", {}).has(hub):
		_message(result.get("message", "Only the market centre owner controls its routes."))
		return
	var market: Dictionary = result.market
	_selected_market = hub
	var market_name := _market_name(market, hub)
	_trade_routes_menu = TradeRoutesMenu.new()
	_finance_menu = null
	_show_economy_page(_trade_routes_menu, "Trade Routes — " + market_name, 824)
	_trade_routes_menu.setup(market_name, _trade_destinations(market, hub), market.policies[hub].manual)
	_trade_routes_menu.focus_destination(destination)
	_trade_routes_menu.manual_requested.connect(func(shares: Dictionary):
		_after_day(_trade_routes_menu, _set_trade_routes.bind(hub, true, shares)))
	_trade_routes_menu.automatic_requested.connect(func():
		_after_day(_trade_routes_menu, _set_trade_routes.bind(hub, false, {})))


func _set_finance_budget(kind: String, value: int) -> void:
	var generation := _campaign_generation
	while _advancing:
		await day_advanced
	if generation != _campaign_generation:
		return
	_act("budget", {"kind": kind, "value": value})
	if is_instance_valid(_finance_menu):
		var result := Native.invoke("finance", {"compact": true})
		if result.get("ok", false):
			_finance_menu.update_totals(result.finance)


func _set_trade_routes(hub: String, manual: bool, shares: Dictionary) -> void:
	var response := Native.invoke("trade_policy", {"market": hub, "manual": manual, "shares": shares})
	var message: String = response.get("message", "Could not update trade routes.")
	var success: bool = response.get("ok", false)
	_message(message)
	if success:
		_render_state(Native.invoke("snapshot"))
		var result := Native.invoke("finance", {"compact": true})
		if result.get("ok", false) and result.market.get("policies", {}).has(hub):
			_trade_routes_menu.refresh_market(_trade_destinations(result.market, hub), result.market.policies[hub].manual)
	_trade_routes_menu.show_result(message, success)


func _show_economy_page(page: Control, heading: String, preferred_height: int) -> void:
	if not is_instance_valid(_economy_window):
		_economy_shade = ColorRect.new()
		_economy_shade.name = "EconomyShade"
		_economy_shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var backdrop := ShaderMaterial.new()
		backdrop.shader = ECONOMY_BACKDROP
		_economy_shade.material = backdrop
		add_child(_economy_shade)
		_economy_shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

		_economy_window = EconomyWindow.new()
		_economy_window.name = "EconomyWindow"
		add_child(_economy_window)
		_economy_window.close_requested.connect(_dismiss_economy_page)
	_economy_window.display_page(page, heading, preferred_height)


func _dismiss_economy_page() -> void:
	if is_instance_valid(_trade_routes_menu):
		_after_day(_trade_routes_menu, _open_finance)
		return
	if is_instance_valid(_finance_menu):
		_finance_menu.flush_pending_budget_changes()
	_close_economy_window()


func _close_economy_window() -> void:
	if is_instance_valid(_economy_window):
		_economy_window.hide()
		_economy_window.queue_free()
		_economy_window = null
	if is_instance_valid(_economy_shade):
		_economy_shade.hide()
		_economy_shade.queue_free()
		_economy_shade = null
	_finance_menu = null
	_trade_routes_menu = null


func _resize_economy_window() -> void:
	if is_instance_valid(_economy_window):
		_economy_window.fit_to_parent()


func _open_technology() -> void:
	if state.is_empty():
		return
	var body := _dialog("Technology & Government")
	var tree := TabContainer.new()
	tree.custom_minimum_size.y = 340
	body.add_child(tree)
	for pair in [["technologies", "Technology"], ["governments", "Government"]]:
		var scroll := ScrollContainer.new()
		scroll.name = pair[1]
		tree.add_child(scroll)
		var list := VBoxContainer.new()
		list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(list)
		for item in rule_data.content_rules.get(pair[0], []):
			var title: String = item.name
			if item.has("cost"):
				title += " — %d gold" % item.cost
			var button := _button(list, title, func():
				if pair[0] == "technologies":
					_act("research", {"technology": item.id})
				else:
					_act("government", {"government": item.id}))
			button.tooltip_text = item.get("description", "")
	body.get_parent().popup_centered()


func _file_dialog(write: bool) -> void:
	if write and state.is_empty():
		return
	_pause_clock()
	var dialog := FileDialog.new()
	dialog.title = "Save Campaign" if write else "Load Campaign"
	dialog.file_mode = FileDialog.FILE_MODE_SAVE_FILE if write else FileDialog.FILE_MODE_OPEN_FILE
	dialog.access = FileDialog.ACCESS_FILESYSTEM
	dialog.filters = PackedStringArray(["*.wcport ; World Conquest Godot campaigns"])
	add_child(dialog)
	dialog.file_selected.connect(func(path: String):
		if write:
			var raw := Native.invoke_raw("save")
			if JSON.parse_string(raw).get("ok", false):
				var file := FileAccess.open(path, FileAccess.WRITE)
				if file != null:
					file.store_string(raw)
					_message("Campaign saved.")
				else:
					_message("Could not write campaign.")
		else:
			_load_saved(path)
		dialog.queue_free())
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered(Vector2i(850, 500))


func _load_saved(path: String) -> void:
	var save := Native.read_json(path)
	var map_id: String = save.get("state", {}).get("id", "")
	var configured_path: String = save.get("state", {}).get("map_path", "")
	for entry in scenarios:
		if entry.id != map_id or not entry.ready:
			continue
		if not configured_path.is_empty() and not configured_path.contains("..") and configured_path != entry.map:
			var config := Native.read_json(configured_path)
			var configuration: Dictionary = config.get("configuration", {})
			if config.get("id", "") != map_id or configuration.get("schema", 0) != 1 or \
					ProjectSettings.localize_path(str(configuration.get("polygons_path", ""))) != ProjectSettings.localize_path(str(entry.polygons)):
				_message("Saved map configuration is missing or differs from the original geometry.")
				return
			entry = entry.duplicate()
			entry.map = configured_path
		var catalog := Native.read_json(entry.map)
		var payload := rule_data.duplicate()
		payload.map_json = FileAccess.get_file_as_string(entry.map)
		payload.save_json = FileAccess.get_file_as_string(path)
		var result := Native.invoke("load", payload)
		if result.get("ok", false):
			_open_map(entry, catalog, result)
		else:
			_message(result.get("message", "Campaign file could not be loaded."))
		return
	_message("Campaign map is unavailable.")
