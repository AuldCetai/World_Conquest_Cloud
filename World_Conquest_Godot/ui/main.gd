extends Control

signal day_advanced

const SetupOptions = preload("res://ui/campaign_options.gd")
const Native = preload("res://ui/native_campaign.gd")
const WorldMap = preload("res://map/WorldMap.tscn")
const WorldMapPreload = preload("res://map/world_map_preload.gd")
const EconomyWindow = preload("res://ui/economy_window.gd")
const FinanceMenu = preload("res://ui/finance_menu.gd")
const TradeRoutesMenu = preload("res://ui/trade_routes_menu.gd")
const TradeRouteView = preload("res://ui/trade_route_view.gd")
const SpeedControl = preload("res://ui/speed_control.gd")
const CampaignStyle = preload("res://ui/campaign_style.gd")
const ProvinceInspector = preload("res://ui/province_inspector.gd")
const BuildingButton = preload("res://ui/building_button.gd")
const PopupLayout = preload("res://ui/popup_layout.gd")
const JapanUnitRoster = preload("res://ui/japan_unit_roster.gd")
const WarDeclaration = preload("res://ui/war_declaration.gd")
const WarSummary = preload("res://ui/war_summary.gd")
const Keybindings = preload("res://ui/keybindings.gd")
const NationManagement = preload("res://ui/nation_management.gd")
const ClanDiplomacy = preload("res://ui/japan_diplomacy.gd")
const ECONOMY_BACKDROP = preload("res://ui/economy_backdrop.gdshader")
const PALETTE := {"bg": "#ded6c9", "panel": "#cec5b6", "field": "#f3eee6", "text": "#302d29", "muted": "#625c53", "accent": "#78634c", "button": "#c0b9ad", "hover": "#ece6db", "selected": "#a89d8b"}
const MONTHS := ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const DAY_INTERVALS := [4.0, 2.0, 2.0 / 3.0, 0.08]
const MAX_SPEED_BATCH_MS := 250.0
const MAX_SPEED_BATCH_DAYS := 8
const MapModes = preload("res://map/map_modes.gd")
const NATIVE_MAP_MODES := MapModes.NATIVE

var campaign_options: Dictionary = {"world_events":"random","formables":"plausible"}
var scenarios: Array = []
var current_scenario: Dictionary = {}
var map_catalog: Dictionary = {}
var state: Dictionary = {}
var rule_data: Dictionary = {}
var selected_province := ""
var _project_buttons: Dictionary = {}
var selected_army := ""
var selected_armies: Array[String] = []
var dark_theme := true
var world_map
var timer: Timer
var campaign_interface: VBoxContainer
var toolbar: HBoxContainer
var _game_actions: PopupMenu
var _map_actions: PopupMenu
var mapmode_menu: OptionButton
var _borders_only_button: Button
var _imperial_button: Button
var _imperial_dialog: AcceptDialog
var _fog_button: Button
var _weather_button: Button
var _frontier_panel := preload("res://ui/frontier_panel.gd").new()
var war_banner_bar: HFlowContainer
var _war_banner_buttons: Dictionary = {}
var _campaign_tabs: TabContainer
var _hud_frames: Dictionary = {}
var realm_name: Label
var _realm_text: Node
var _setup_identity: Label
var country_flag: TextureRect
var date_label: Label
var treasury_label: Label
var manpower_label: Label
var prestige_label: Label
var corruption_label: Label
var infamy_label: Label
var stability_label: Label
var speed: SpeedControl
var notice: Label
var _notice_icon: Label
var _province_inspector: ProvinceInspector
var _irrigation := preload("res://ui/japan_irrigation.gd").new()
var _mine_sites := preload("res://ui/japan_mine_sites.gd").new()
var recruitment_text: Label
var _recruit_buttons := {}
var _province_roster: JapanUnitRoster
var _order_watch := preload("res://ui/order_watch.gd").new()
var _quick_bar := preload("res://ui/japan_quick_bar.gd").new()
var _cancel_recruit: Button
var agent_buttons: Dictionary = {}
var _army_order_buttons: Array[Button] = []
const ChronicleLog = preload("res://ui/chronicle_log.gd")
var journal: ChronicleLog
var setup_window: AcceptDialog
var scenario_menu: OptionButton
var country_menu: OptionButton
var _nation_picker_dialog: AcceptDialog
var _setup_catalog: Dictionary = {}
var _setup_all_countries: Dictionary = {}
var _governing_stamp := ""
var recommended_continents: TabBar
var recommended_empty: Label
var recommended_flags: HFlowContainer
var setup_flag: TextureRect
var target_dialog: AcceptDialog
var target_country := ""
const JP_EVENTS_PATH := "res://data/events/japan_events_1400_1600.json"
var event_dialog: AcceptDialog
var _event_postponed := false
var _pending_button: Button
var editor_view: Control
var _clock_level := 1
var _max_speed_running := false
var _max_speed_day_ms := 0.0
var _clock_tick_due := false
var _quitting := false
var _resume_after_event := false
var current_map_mode := "Political"
var _advancing := false
var _campaign_generation := 0
var _economy_window: EconomyWindow
var _economy_shade: ColorRect
var _finance_menu: FinanceMenu
var _finance_route_tab: FinanceMenu
var _trade_routes_menu: TradeRoutesMenu
var _selected_market := ""
var _direct_trade := false
var _economy_refresh_queued := false
var _economy_refresh_date := ""
var _difficulty := "Normal"
var _binding_action := ""
var _binding_button: Button
var _bindings_dialog: AcceptDialog
var _siege_dialog: AcceptDialog
var _province_siege: Button
var _battle_dialog: AcceptDialog
var _road_menu: Control
var _road_builder: Button
var _building_grid: GridContainer
var _building_category := "all"
var _battle_province: String=""
var _peace_dialog: AcceptDialog
var _peace_target: String=""
var _peace_restore_running: bool=false
var _diplomacy_was_at_war: bool=false
var _nation_dialog: AcceptDialog
var _nation_panel: NationManagement
var _diplomacy_dock: ClanDiplomacy
var _province_diplomacy: Button
var _logs_dialog: AcceptDialog
var map_stage: Control
var _army_sidebar: ScrollContainer
var _army_inspector: Control
var _selection_kind := "province"
var sidebar: ScrollContainer
var minimap: Control
var _world_preload: WorldMapPreload
var _setup_map_text := ""
var _setup_map_path := ""
var _setup_map_modified := 0
var _setup_revision := 0
var _title: Control
var _options: Control
var _options_running := false
var _title_audio := preload("res://ui/title_audio.gd").new()
var _music_bar := preload("res://ui/music_bar.gd").new()
var _preferences := preload("res://ui/game_preferences.gd").new()
var _files := preload("res://ui/campaign_files.gd").new()


func _ready() -> void:
	_realm_text = preload("res://ui/realm_text.gd").new()
	add_child(_realm_text)
	_realm_text.setup(self)
	get_window().title = "World Conquest"
	preload("res://ui/localization.gd").set_language("en")
	Keybindings.install()
	set_process(false)
	get_tree().auto_accept_quit = false
	get_tree().root.close_requested.connect(_request_exit)
	_build_interface()
	add_child(_title_audio)
	_preferences.restore()
	_preferences.apply(self,_preferences.values)
	resized.connect(_resize_economy_window)
	resized.connect(_fit_campaign_canvas,CONNECT_DEFERRED)
	rule_data = Native.rules()
	# Only applies to Japan campaigns without an explicit saved visibility setting.
	rule_data["default_reveal_map"] = false
	scenarios = Native.read_json("res://data/scenarios/index.json").get("scenarios", []).filter(func(entry: Dictionary): return entry.get("id", "") == "japan_1400")
	var engine_status := Native.invoke("ping")
	if not engine_status.get("ok", false):
		_message("The C++ library could not be loaded. Rebuild it with tools/build_native.cmd.")
		return
	print("Simulation CPU | %s | physical cores %d | logical CPUs %d | simulation threads %d" % [
		OS.get_processor_name(), engine_status.get("physical_cores", 0), engine_status.get("logical_cpus", 0), engine_status.get("sim_lanes", 1)])
	if "--smoke" not in OS.get_cmdline_user_args():
		_show_title()


func _title_visible() -> bool:
	return is_instance_valid(_title) and _title.visible


func _title_available() -> bool:
	if _quitting or is_instance_valid(_options): return false
	for popup: Window in get_viewport().get_embedded_subwindows():
		if popup.visible: return false
	return _title_visible()


func _show_title() -> void:
	_pause_clock()
	_resume_after_event = false
	if is_instance_valid(_imperial_button): _imperial_button.hide()
	if is_instance_valid(_imperial_dialog): _imperial_dialog.queue_free()
	_imperial_dialog = null
	if is_instance_valid(event_dialog):
		event_dialog.hide()
		event_dialog.queue_free()
		event_dialog = null
	if not is_instance_valid(_title):
		_title = preload("res://ui/title_menu.gd").new()
		add_child(_title)
		_title.setup(self)
	_close_economy_window()
	for popup: Window in get_viewport().get_embedded_subwindows():
		if popup.visible: popup.hide()
	campaign_interface.hide()
	_title.present()


func _resume_from_title() -> void:
	if _title_visible():
		_title.hide()
	_title_audio.set_music_active(map_catalog.get("id","") == "japan_1400")
	campaign_interface.show()
	if not state.is_empty() and not state.get("events",[]).is_empty(): _defer_next_event()


func _exit_from_title() -> void:
	if state.is_empty():
		_request_exit()
		return
	var prompt := ConfirmationDialog.new()
	prompt.title = "Exit World Conquest?"
	prompt.dialog_text = "The current campaign is still open. Unsaved progress will be lost."
	prompt.ok_button_text = "Exit Game"
	_theme_dialog(prompt)
	add_child(prompt)
	prompt.confirmed.connect(_request_exit)
	prompt.canceled.connect(prompt.queue_free)
	prompt.popup_centered()


func _open_historical_timeline() -> void:
	var previous := get_node_or_null("HistoricalTimelineWindow")
	if previous != null:
		previous.grab_focus()
		return
	preload("res://ui/historical_timeline.gd").open(self)

func _open_options() -> void:
	if is_instance_valid(_options) or _quitting: return
	_options_running = _clock_running()
	_pause_clock()
	world_map.set_process(false)
	campaign_interface.focus_behavior_recursive = Control.FOCUS_BEHAVIOR_DISABLED
	if _title_visible(): _title.set_options_open(true)
	_preferences.values.dark_theme = dark_theme
	_preferences.values.difficulty = _difficulty
	for key: String in _preferences.MAP_FLAGS: _preferences.values[key] = world_map.get(key)
	_preferences.values.show_borders = world_map.preferred_borders()
	_options = preload("res://ui/game_options.gd").new()
	add_child(_options)
	_options.setup(self)


func _options_closed() -> void:
	world_map.set_process(true)
	_sync_weather_button()
	campaign_interface.focus_behavior_recursive = Control.FOCUS_BEHAVIOR_INHERITED
	if _title_visible():
		_title.set_options_open(false)
		_title.buttons.Options.grab_focus()
	elif not state.get("events",[]).is_empty():
		_defer_next_event()
	elif _options_running:
		_run_clock()
	_options_running = false


func _maybe_autosave(before: Dictionary, after: Dictionary) -> void:
	var interval := 1 if _ironman() else int(_preferences.values.autosave)
	if interval == 0 or before.is_empty() or after.is_empty(): return
	var old := int(before.year)*12+int(before.month)-1
	var current := int(after.year)*12+int(after.month)-1
	if current <= old or floori(float(current)/interval)==floori(float(old)/interval): return
	var err: Error = _files.autosave(Native.invoke_raw("save"))
	_message("Campaign autosaved." if err == OK else "Autosave failed. " + error_string(err))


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
	if _quick_bar.is_inside_tree(): _quick_bar.refresh_hints()
	$Backdrop.color = CampaignStyle.NAVY if dark_theme else Color(PALETTE.bg)
	if is_instance_valid(_campaign_tabs):
		_campaign_tabs.theme = CampaignStyle.parchment_theme() if dark_theme else null
	if is_instance_valid(_province_inspector):
		_province_inspector.compact_tabs()
		_province_inspector.set_image_theme(dark_theme)
	for popup: PopupMenu in [_game_actions, _map_actions]:
		if is_instance_valid(popup):
			popup.theme = theme
	for child: Node in get_children():
		if child is AcceptDialog: _theme_dialog(child)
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
	for kind: String in ["Button", "MenuButton", "OptionButton", "CheckBox", "CheckButton", "PopupMenu"]:
		for state_name: String in ["font_color", "font_focus_color", "font_hover_color", "font_pressed_color"]:
			t.set_color(state_name, kind, Color.WHITE)
	t.set_color("font_color", "TooltipLabel", Color.WHITE)
	t.set_stylebox("panel", "TooltipPanel", _style("#17212b", "#b4b1a8", 8))
	var widgets = preload("res://ui/imperial_controls.gd")
	widgets.details(t)
	widgets.lists(t, true)
	for kind in ["Button","MenuButton","OptionButton","CheckButton","CheckBox","PopupMenu","TabBar","TabContainer"]:
		for role in ["font_color","font_hover_color","font_pressed_color","font_focus_color","font_hover_pressed_color","font_selected_color","font_unselected_color"]:
			t.set_color(role,kind,Color(colors.text))
	for kind in ["LineEdit","TextEdit","Tree"]:
		t.set_stylebox("panel" if kind=="Tree" else "normal",kind,_style(colors.field,colors.accent,6))
		t.set_color("font_color",kind,Color(colors.text))
		t.set_color("caret_color",kind,Color(colors.text))
	t.set_stylebox("hover","PopupMenu",_style(colors.selected,colors.accent,4))
	t.set_stylebox("tab_selected","TabBar",_style(colors.selected,colors.accent,7))
	t.set_stylebox("tab_unselected","TabBar",_style(colors.panel,colors.accent,7))
	t.set_stylebox("tab_hovered","TabBar",_style(colors.hover,colors.accent,7))
	return t

func _theme_dialog(dialog: AcceptDialog) -> void:
	if dialog is FileDialog:
		dialog.theme = CampaignStyle.make_theme() if dark_theme else CampaignStyle.dialog_theme(theme)
		return
	if dialog == _imperial_dialog:
		# The painted court uses one palette and typeface in both HUD themes.
		if dialog.theme != null: return
		dialog.theme = CampaignStyle.dialog_theme()
		dialog.theme.set_stylebox("panel", "AcceptDialog", StyleBoxEmpty.new())
		dialog.theme.set_constant("buttons_separation", "AcceptDialog", 0)
		return
	dialog.theme = CampaignStyle.dialog_theme(null if dark_theme else theme)


func _button(parent: Node, title: String, action: Callable, wait_for_day: bool = true) -> Button:
	var button := Button.new()
	button.text = title
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	if wait_for_day:
		button.pressed.connect(func(): _after_day(button, action))
	else:
		button.pressed.connect(action)
	parent.add_child(button)
	return button


func _after_day(source: Object, action: Callable) -> void:
	while _advancing and not _quitting:
		await day_advanced
	if not _quitting and is_instance_valid(source) and not source.is_queued_for_deletion() and action.is_valid():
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


func _open_action_menu(popup: PopupMenu, anchor: Control = null) -> void:
	if anchor == null: anchor = find_child("GameMenuButton", true, false)
	var origin := Vector2i(anchor.global_position + Vector2(0, anchor.size.y + 3.0))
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
	group.name = text.get_slice("\n", 0).get_slice(" ", 0) + "Stat"
	group.mouse_filter = Control.MOUSE_FILTER_PASS
	group.add_theme_constant_override("separation", 4)
	group.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var emblem := CampaignStyle.icon(symbol, 21)
	emblem.mouse_filter = Control.MOUSE_FILTER_IGNORE
	group.add_child(emblem)
	parent.add_child(group)
	var label := _label(group, text)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size", 15)
	label.custom_minimum_size = Vector2(102 if symbol=="manpower" else 78,40)
	label.clip_text = true
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	group.custom_minimum_size = Vector2(127 if symbol=="manpower" else 103,42)
	group.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return label


func _set_hud_tooltip(label: Label, text: String) -> void:
	# The entire stat (including its emblem) is one hover target.
	label.tooltip_text = text
	label.get_parent().tooltip_text = label.text + "\n" + text


func _hud_signed_change(field: String, change: float) -> String:
	if field == "manpower":
		return "%+d men" % int(change)
	if absf(change) < 0.005:
		change = 0.0
	return "%+.2f %s" % [change, "gold" if field == "treasury" else "points"]


func _hud_period_dates(period: Dictionary) -> String:
	var first: Dictionary = period.get("from_date", {})
	var last: Dictionary = period.get("to_date", {})
	if first.is_empty() or last.is_empty():
		return ""
	var start := "%d %s" % [int(first.day), MONTHS[int(first.month) - 1]]
	if first.year != last.year:
		start += " %d" % int(first.year)
	return "%s – %d %s %d" % [start, int(last.day), MONTHS[int(last.month) - 1], int(last.year)]


# All six resource tooltips use the same reporting periods. Resolve their
# dates once per snapshot, including the first partial month after a load.
func _hud_periods() -> Array[Dictionary]:
	var periods: Array[Dictionary] = []
	var observed: Dictionary = state.get("hud_monthly_change", {})
	if observed.get("country", "") != state.get("player_tag", ""):
		periods.append({"title": "Monthly change: not observed yet."})
		return periods
	var closed: Variant = observed.get("last_closed")
	if closed is Dictionary:
		var title: String
		if closed.get("full_month", false):
			var date: Dictionary = closed.from_date
			title = "Last completed month (%s %d)" % [MONTHS[int(date.month) - 1], int(date.year)]
		else:
			title = "Last observed period (since load; %s)" % _hud_period_dates(closed)
		periods.append({"title": title, "change": closed.change})
	else:
		periods.append({"title": "Last completed month: not observed yet."})
	var current: Dictionary = observed.get("current", {})
	if not current.is_empty():
		var title := "Since load" if current.get("origin", "") == "load" else "This month so far"
		periods.append({"title": "%s (%s)" % [title, _hud_period_dates(current)], "change": current.get("change", {})})
	return periods


func _hud_monthly_lines(field: String, periods: Array[Dictionary] = []) -> PackedStringArray:
	if periods.is_empty(): periods = _hud_periods()
	var lines := PackedStringArray()
	for period in periods:
		var line: String = period.title
		if period.has("change"):
			line += ": " + _hud_signed_change(field, float(period.change.get(field, 0.0)))
		lines.append(line)
	return lines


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
	add_child(toolbar)
	toolbar.hide()
	_game_actions = _action_menu(["New Campaign", "Save Campaign", "Load Campaign", "Map Editor", "Logs", "Advance One Day", "Interface Theme", "Keybindings", "Developer Options", "Options", "Main Menu", "Exit"],
		[_show_setup, func(): _file_dialog(true), func(): _file_dialog(false), _open_editor, _open_logs, func(): advance(1), _change_theme, _open_keybindings, _open_developer, _open_options, _show_title, _request_exit])
	var mode_names: Array = MapModes.GAME.duplicate()
	var mode_actions: Array = []
	mapmode_menu = OptionButton.new()
	mapmode_menu.name = "MapmodeSelector"
	mapmode_menu.custom_minimum_size = Vector2(164, 32)
	mapmode_menu.tooltip_text = "Map mode"
	mapmode_menu.item_selected.connect(func(index: int): _after_day(mapmode_menu, _choose_map_mode.bind(str(mapmode_menu.get_item_metadata(index)))))
	for mode in mode_names:
		mapmode_menu.add_item(mode)
		mapmode_menu.set_item_metadata(mapmode_menu.item_count-1,mode)
		mode_actions.append(func(): _choose_map_mode(mode))
	mode_names.append_array(["Reset View", "Country Names"])
	mode_actions.append_array([world_fit, func(): _toggle_labels("country_names")])
	_map_actions = _action_menu(mode_names, mode_actions)
	var menu_button := Button.new()
	menu_button.text = "Menu"
	menu_button.pressed.connect(func(): _open_action_menu(_game_actions, menu_button))
	menu_button.name = "GameMenuButton"
	menu_button.tooltip_text = "Game menu (" + Keybindings.caption("menu") + ")"
	menu_button.custom_minimum_size = Vector2(90, 40)
	var panel := _hud_frame("strip")
	root.add_child(panel)
	var strip := HBoxContainer.new()
	strip.add_theme_constant_override("separation", 4)
	strip.name = "FixedInfobar"
	panel.custom_minimum_size.y = 56
	panel.add_child(strip)
	country_flag = TextureRect.new()
	country_flag.name = "NationManagementFlag"
	country_flag.tooltip_text = "Nation Management"
	country_flag.mouse_filter = Control.MOUSE_FILTER_STOP
	country_flag.gui_input.connect(func(event: InputEvent):
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
			_after_day(country_flag, _open_nation_management)
			country_flag.accept_event())
	country_flag.custom_minimum_size = Vector2(52, 33)
	country_flag.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	country_flag.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	strip.add_child(country_flag)
	realm_name = _label(strip, "")
	realm_name.name = "PlayerRealmName"
	realm_name.custom_minimum_size = Vector2(102,42)
	realm_name.clip_text = true
	realm_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	realm_name.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	realm_name.add_theme_font_size_override("font_size",15)
	treasury_label = _hud_stat(strip, "Gold —", "income")
	_hud_divider(strip)
	manpower_label = _hud_stat(strip, "Manpower —", "manpower")
	manpower_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	manpower_label.get_parent().name = "ManpowerStat"
	manpower_label.get_parent().mouse_filter = Control.MOUSE_FILTER_PASS
	_hud_divider(strip)
	stability_label = _hud_stat(strip, "Stability —", "scale")
	_hud_divider(strip)
	prestige_label = _hud_stat(strip, "Prestige\n10", "crown")
	prestige_label.tooltip_text = "Prestige (-100 to 100): an earned diplomatic resource. Spent on agreements, diets and religious policy. Earned gradually and through victories."
	_hud_divider(strip)
	infamy_label = _hud_stat(strip, "Infamy\n0", "scale")
	infamy_label.tooltip_text = "Infamy (flat value): conquest and hostile actions increase it; it decays monthly. Higher infamy reduces diplomatic opinion and acceptance."
	_hud_divider(strip)
	corruption_label = _hud_stat(strip, "Corruption\n0%", "scale")
	var gap := Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	strip.add_child(gap)
	_button(strip, "+", func(): world_map.zoom_in(), false).custom_minimum_size = Vector2(37, 39)
	_button(strip, "−", func(): world_map.zoom_out(), false).custom_minimum_size = Vector2(37, 39)
	strip.add_child(menu_button)
	menu_button.custom_minimum_size = Vector2(80, 39)
	date_label = _label(strip, "1 Jan 1400")
	date_label.name = "CampaignDate"
	date_label.custom_minimum_size = Vector2(108,42)
	date_label.clip_text = true
	date_label.add_theme_font_size_override("font_size", 16)
	date_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	speed = SpeedControl.new()
	speed.name = "CampaignSpeed"
	speed.speed_requested.connect(_set_clock_level)
	speed.pause_requested.connect(_toggle_clock)
	strip.add_child(speed)
	var agent_row:=HBoxContainer.new();agent_row.name="AgentInfobar";root.add_child(agent_row)
	for role: String in ["adventurer","merchant","priest"]:
		var button := _button(agent_row, _agent_role_name(role)+" 1/1", _agent_pressed.bind(role))
		if role == "merchant":
			button.gui_input.connect(func(event: InputEvent):
				if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT and state.get("id","") == "japan_1400":
					button.accept_event()
					_after_day(button, _open_agents.bind("merchant")))
		button.custom_minimum_size=Vector2(174,34);button.icon=_texture("res://Assets/ui/agents/"+role+".png");button.expand_icon=true;button.add_theme_constant_override("icon_max_width",22);button.tooltip_text="Select a province, then assign a "+_agent_role_name(role)+". Available / maximum. Assignments reserve a tracked person until completion or cancellation.";agent_buttons[role]=button
	agent_row.add_child(_quick_bar)
	_quick_bar.setup(self)
	map_stage = Control.new()
	map_stage.name = "MapStage"
	map_stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	map_stage.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root.add_child(map_stage)
	map_stage.resized.connect(_layout_map_overlays)
	var map_frame := _hud_frame("map")
	map_frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	map_stage.add_child(map_frame)
	map_frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var map_column := VBoxContainer.new()
	map_frame.add_child(map_column)
	world_map = WorldMap.instantiate()
	world_map.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	world_map.size_flags_vertical = Control.SIZE_EXPAND_FILL
	map_column.add_child(world_map)
	war_banner_bar = HFlowContainer.new()
	war_banner_bar.name = "WarBanners"
	var banner_area := MarginContainer.new()
	banner_area.name = "WarBannerArea"
	banner_area.add_theme_constant_override("margin_right", 444)
	map_column.add_child(banner_area)
	banner_area.add_child(war_banner_bar)
	war_banner_bar.visibility_changed.connect(func(): banner_area.visible = war_banner_bar.visible)
	war_banner_bar.hide()
	_connect_world_map()
	map_stage.add_child(_order_watch)
	_order_watch.setup(self)
	sidebar = ScrollContainer.new()
	world_map.set_meta("inspector", sidebar)
	sidebar.name = "SelectionSidebar"
	sidebar.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	sidebar.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sidebar.custom_minimum_size.x = 426
	map_stage.add_child(sidebar)
	var sidebar_content := VBoxContainer.new()
	sidebar_content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sidebar_content.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sidebar.add_child(sidebar_content)
	var province_heading := _sidebar_close(sidebar_content)
	_province_diplomacy = _button(province_heading, "Diplomacy", _open_province_diplomacy)
	_province_diplomacy.name = "ProvinceDiplomacy"
	_province_diplomacy.size_flags_horizontal = SIZE_EXPAND_FILL
	_province_diplomacy.expand_icon = true
	_province_diplomacy.add_theme_constant_override("icon_max_width",28)
	_province_diplomacy.clip_text = true
	_province_diplomacy.hide()
	_province_siege=_button(province_heading,"Siege",func():_open_siege(selected_province))
	_province_siege.name="ProvinceSiege"
	_province_siege.hide()
	province_heading.move_child(_province_diplomacy,0)
	province_heading.get_child(1).size_flags_stretch_ratio = 0.1
	minimap = preload("res://ui/minimap.gd").new()
	minimap.name = "Minimap"
	map_stage.add_child(minimap)
	minimap.bind_map(world_map)
	world_map.set_meta("minimap", minimap)
	sidebar.hide()
	_layout_map_overlays.call_deferred()
	var tabs := TabContainer.new()
	_campaign_tabs = tabs
	tabs.name = "CampaignInspectorTabs"
	tabs.tabs_visible = false
	tabs.theme = CampaignStyle.parchment_theme()
	tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sidebar_content.add_child(tabs)
	var location := VBoxContainer.new()
	location.name = "Location Details"
	tabs.add_child(location)
	_province_inspector = ProvinceInspector.new()
	_province_inspector.host = self
	_province_inspector.name = "ProvinceInspector"
	_province_inspector.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_province_inspector.nation_focus.connect(func(tag: String):
		var capital := str(world_map.data.countries.get(tag, {}).get("capital", ""))
		if not capital.is_empty(): world_map.focus_province(capital))
	_province_inspector.nation_diplomacy.connect(func(tag: String): _after_day(_province_inspector, _diplomacy.bind(tag)))
	location.add_child(_province_inspector)
	var building_page := _province_inspector.page_body("Buildings")
	var goods_page := _province_inspector.page_body("Goods")
	_mount_sidebar_close(province_heading.get_node("CloseSelection"), _province_inspector._preview)
	province_heading.reparent(_province_inspector.page_body("Details"))
	_province_inspector.page_body("Details").move_child(province_heading,0)
	var focus := HBoxContainer.new()
	focus.name = "DevelopmentFocus"
	goods_page.add_child(focus)
	for kind in ["Agriculture", "Commerce", "Infrastructure"]:
		var button:=_button(focus,kind,func():_act("focus",{"province":selected_province,"focus":kind}),false)
		button.name="Focus_"+kind;button.toggle_mode=true;button.size_flags_horizontal=Control.SIZE_EXPAND_FILL
		button.custom_minimum_size=Vector2(74,66)
		button.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;button.clip_text=true;button.add_theme_font_size_override("font_size",14)
		button.icon=preload("res://ui/economy_style.gd")._icon_texture({"Agriculture":"food","Commerce":"gold","Infrastructure":"development"}[kind],28)
		button.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER;button.vertical_icon_alignment=VERTICAL_ALIGNMENT_TOP
		button.add_theme_constant_override("icon_max_width",28)
	var build_help := _label(building_page, "Click to build · Right-click to remove")
	build_help.name = "BuildHelp"
	build_help.add_theme_font_size_override("font_size",14)
	building_page.add_child(_irrigation)
	_irrigation.setup(self)
	building_page.add_child(_mine_sites)
	_mine_sites.setup(self)
	_road_builder = preload("res://ui/japan_road_builder.gd").new()
	_road_builder.setup(self)
	var filters := HBoxContainer.new()
	filters.name = "BuildingFilters"
	filters.add_theme_constant_override("separation",1)
	building_page.add_child(filters)
	filters.hide()
	var filter_group := ButtonGroup.new()
	for key: String in ["all","economy","trade","military","research","admin"]:
		var title: String = {"all":"All","economy":"Income","trade":"Trade","military":"Army","research":"Study","admin":"State"}[key]
		var tab := _button(filters,title,_filter_buildings.bind(key),false)
		tab.name = key
		tab.tooltip_text = {"all":"All buildings","economy":"Economic production","trade":"Trade and export","military":"Army capacity and local training","research":"Education and research","admin":"Administration"}[key]
		tab.toggle_mode = true
		tab.button_group = filter_group
		tab.button_pressed = key == "all"
		tab.add_theme_font_size_override("font_size",13)
		tab.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var buildings := GridContainer.new()
	_building_grid = buildings
	buildings.name = "BuildingIcons"
	buildings.columns = 4
	building_page.add_child(buildings)
	var trade_rules := Native.read_json("res://data/content/trade_type_1.json")
	var building_catalog: Dictionary = trade_rules.get("buildings", {}).duplicate()
	var japan_catalog: Dictionary = trade_rules.get("japan_buildings",{})
	for extra: String in japan_catalog:
		if not building_catalog.has(extra):
			building_catalog[extra] = japan_catalog[extra]
	var icons := {"Farm": "food", "Mine": "iron", "Market": "gold", "Fort": "weapons", "Smithy": "tools", "Weavery": "cloth",
		"Paper Mill": "paper", "Porcelain Kiln": "porcelain", "Luxury Weavery": "fine_cloth", "Glassworks": "glass", "Jeweler": "jewelry", "Armory": "weapons", "Master Armory":"weapons", "Agricultural Office":"food", "Commercial Office":"gold", "Public Works Office":"courthouse", "Nitrary":"nitrary", "Pasture":"pasture", "Wineyard": "wine"}
	for kind: String in building_catalog:
		var definition: Dictionary = building_catalog[kind]
		var button := BuildingButton.new()
		button.name = "Build_" + kind.replace(" ", "_")
		button.building = kind
		button.japan_only = not trade_rules.buildings.has(kind)
		button.category = japan_catalog.get(kind,{}).get("group","")
		button.set_meta("stock_index",buildings.get_child_count())
		button.set_meta("japan_index",japan_catalog.keys().find(kind))
		button.get_preview = _province_inspector.building_preview
		button.pressed.connect(_building_action.bind(kind,false))
		buildings.add_child(button)
		button.custom_minimum_size = Vector2(94, 32)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var path := "res://Assets/ui/buildings/" + str(icons.get(kind, "")) + ".png"
		if not ResourceLoader.exists(path): path = "res://Assets/ui/goods/" + str(icons.get(kind, "")) + ".png"
		if definition.has("icon_asset"): path = "res://" + str(definition.icon_asset)
		if button.japan_only:
			button.hide()
		else:
			button.icon = _texture(path)
		button.text = kind if button.icon == null else ""
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width", 24)
		button.tooltip_text = kind
		button.gui_input.connect(func(event: InputEvent):
			if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
				_building_action(kind,true)
				button.accept_event())
	buildings.add_child(_road_builder)
	for unused_slot in maxi(0,20-trade_rules.buildings.size()):
		var slot := Button.new()
		slot.disabled = true
		slot.custom_minimum_size = Vector2(94, 32)
		buildings.add_child(slot)
	_province_inspector._tabs.tab_changed.connect(func(_index: int):
		if _province_inspector.buildings_selected(): _render_inspection(selected_province))

	_frontier_panel.setup(self, _province_inspector.page_body("Details"))
	var province_actions := HBoxContainer.new()
	_province_inspector.page_body("Details").add_child(province_actions)
	_project_buttons["claim"] = _button(province_actions, "Fabricate Claim", _choose_claim_advisor, false)
	_project_buttons["core"] = _button(province_actions, "Core Province", func(): _act("project", {"province": selected_province, "kind": "core"}), false)
	_update_project_actions()
	var military := _province_inspector.page_body("Recruitment")
	recruitment_text = _label(military)
	recruitment_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	recruitment_text.hide()
	_province_roster = JapanUnitRoster.new()
	military.add_child(_province_roster)
	_province_roster.setup(self)
	_province_inspector._tabs.tab_changed.connect(func(_tab: int):
		if not state.is_empty() and _province_roster.visible:
			_update_province_roster(_province_inspector._last_view))
	for kind in ["Infantry", "Cavalry", "Artillery", "Matchlock"]:
		var hire := _button(military, "Recruit " + kind, func(): _act("recruit", {"unit": kind, "province": selected_province}), false)
		_recruit_buttons[kind.to_lower()] = hire
		hire.visible = kind != "Matchlock"
	_cancel_recruit = _button(military, "Cancel Recruitment", func(): _act("cancel_recruit"))
	_button(_province_inspector.page_body("Details"), "Select all local armies", _select_local_armies, false)
	_army_sidebar=ScrollContainer.new();_army_sidebar.name="ArmySidebar";_army_sidebar.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED;map_stage.add_child(_army_sidebar)
	world_map.set_meta("army_inspector", _army_sidebar)
	var army_content:=VBoxContainer.new();army_content.size_flags_horizontal=Control.SIZE_EXPAND_FILL;_army_sidebar.add_child(army_content)
	var army_heading := _sidebar_close(army_content)
	var army_panel:=PanelContainer.new();army_panel.theme=CampaignStyle.parchment_theme();army_content.add_child(army_panel)
	_army_inspector=preload("res://ui/army_inspector.gd").new();army_panel.add_child(_army_inspector);_army_inspector.configure(self);_army_sidebar.hide()
	_mount_sidebar_close(army_heading.get_node("CloseSelection"),army_panel)
	for button: Button in _army_order_buttons:button.disabled=true
	var status_bar := _hud_frame("status")
	root.add_child(status_bar)
	var status_row := HBoxContainer.new()
	status_row.name = "BottomBar"
	# Keep space for the music player and campaign notice at 1280 px.
	status_row.add_theme_constant_override("separation", 4)
	status_row.custom_minimum_size.y = 24
	status_bar.add_child(status_row)
	status_row.add_child(mapmode_menu)
	_borders_only_button = _button(status_row, "Borders only", _toggle_borders_only)
	_borders_only_button.name = "BordersOnly"
	_borders_only_button.toggle_mode = true
	_borders_only_button.focus_mode = Control.FOCUS_NONE
	_borders_only_button.custom_minimum_size = Vector2(116, 32)
	_borders_only_button.hide()
	_fog_button = _button(status_row, "Fog: Off", _toggle_fog)
	_fog_button.name = "FogOfWar"
	_fog_button.toggle_mode = true
	_fog_button.focus_mode = Control.FOCUS_NONE
	_fog_button.custom_minimum_size = Vector2(84, 32)
	_fog_button.hide()
	_weather_button = _button(status_row, "Weather: On", _toggle_weather, false)
	_weather_button.name = "Weather"
	_weather_button.toggle_mode = true
	_weather_button.focus_mode = Control.FOCUS_NONE
	_weather_button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_weather_button.custom_minimum_size = Vector2(124, 32)
	_weather_button.hide()
	_frontier_panel.add_actions(status_row)
	_imperial_button = _button(status_row, "Imperial Court", _open_imperial_court)
	_imperial_button.name = "ImperialCourtButton"
	_imperial_button.text=""
	_imperial_button.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	_imperial_button.vertical_icon_alignment=VERTICAL_ALIGNMENT_CENTER
	status_row.move_child(_imperial_button, mapmode_menu.get_index()+1)
	_imperial_button.icon = preload("res://ui/governing_art.gd").icon("imperial")
	_imperial_button.expand_icon = true
	_imperial_button.add_theme_constant_override("icon_max_width",34)
	_imperial_button.custom_minimum_size = Vector2(42,36)
	preload("res://ui/army_action_art.gd").compact_button(_imperial_button)
	_imperial_button.accessibility_name = "Governing institutions"
	_imperial_button.tooltip_text = "Approach the Emperor, review court support and petition for the shogunate."
	_imperial_button.hide()
	status_row.add_child(_music_bar)
	_music_bar.setup(_title_audio, false)
	_music_bar.hide()
	_pending_button = _button(status_row, "Pending event", _reopen_event, false)
	_pending_button.hide()
	_notice_icon = _label(status_row, "ⓘ")
	_notice_icon.add_theme_color_override("font_color", CampaignStyle.GOLD)
	_notice_icon.hide()
	notice = _label(status_row)
	notice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	notice.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	notice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	timer = Timer.new()
	timer.timeout.connect(func():
		_clock_tick_due = true
		_advance_on_clock())
	add_child(timer)
	_refresh_clock_indicator()


func _texture(path: String) -> Texture2D:
	path = preload("res://ui/asset_paths.gd").canonical(path)
	if path.is_empty() or not FileAccess.file_exists(path):
		return null
	if path.begins_with("res://Assets/flags/"):return preload("res://ui/flag_art.gd").texture(path)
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
	var value := not bool(world_map.get(key))
	world_map.set_display_options({key: value})


func _sync_border_button() -> void:
	var active: bool = world_map.borders_only
	_order_watch.visible = not active and current_scenario.get("id","")=="japan_1400"
	mapmode_menu.allow_reselect = active
	_borders_only_button.set_pressed_no_signal(active)
	_borders_only_button.text = "Restore map" if active else "Borders only"
	_borders_only_button.tooltip_text = ("Restore the %s map." % current_map_mode) if active else "Show the landscape with province borders only. Click again to restore the map."


func _sync_governing_entity() -> void:
	if state.is_empty() or not is_instance_valid(_imperial_button): return
	var country: Dictionary=state.get("countries",{}).get(str(state.get("player_tag","")),{})
	var stamp:=str([_campaign_generation,state.get("id"),state.get("player_tag"),country.get("primary_culture"),country.get("capital"),country.get("government_type"),country.get("reforms",{}).get("1"),state.get("mandate",{}).get("holder"),country.get("overlord"),state.get("mandate",{}).is_empty()])
	if stamp==_governing_stamp:return
	_governing_stamp=stamp
	var member: bool=Native.invoke("imperial_court").get("member",false)
	var ming: bool=not Native.invoke("mandate_status").get("mandate",{}).is_empty()
	_imperial_button.icon=preload("res://ui/governing_art.gd").icon("imperial" if member else "mandate")
	_imperial_button.visible=state.get("id")=="japan_1400" and (ming or member)
	_imperial_button.tooltip_text="Imperial Court of Japan / Mandate of Heaven" if ming and member else "Mandate of Heaven - Emperor and tributaries" if ming else "Approach the Emperor, review court support and petition for the shogunate."


func _toggle_fog() -> void:
	var reveal := not bool(state.get("developer", {}).get("reveal_map", false))
	_act("developer_option", {"option":"reveal_map", "enabled":reveal})


func _sync_fog_button() -> void:
	var fog := not bool(state.get("developer", {}).get("reveal_map", false))
	_fog_button.set_pressed_no_signal(fog)
	var caption := "Fog: On" if fog else "Fog: Off"
	if _fog_button.text == caption and not _fog_button.tooltip_text.is_empty():
		return
	_fog_button.text = caption
	_fog_button.tooltip_text = "Disable fog of war to reveal the whole map." if fog else "Enable fog of war to hide distant armies and ships."


func _sync_weather_button() -> void:
	var active: bool = world_map.weather_enabled
	_weather_button.set_pressed_no_signal(active)
	_weather_button.text = "Weather: On" if active else "Weather: Off"
	var action := "Hide" if active else "Show"
	_weather_button.tooltip_text = action + " moving clouds, shadows, rain and snow.\nHides storm effects on the map only. Weather and typhoon damage still apply."


func _toggle_weather() -> void:
	world_map.set_weather_enabled(not world_map.weather_enabled)
	_sync_weather_button()
	if _preferences.save_weather(world_map.weather_enabled) != OK:
		_message("Weather effects changed for this session. Could not save the setting.")


func _toggle_borders_only() -> void:
	if world_map.borders_only:
		_choose_map_mode(current_map_mode)
	else:
		world_map.set_borders_only(true)
		_sync_border_button()


func _choose_map_mode(mode: String) -> void:
	mode = MapModes.canonical(mode)
	mapmode_menu.tooltip_text = "Roads: brown Dirt / cyan Stone / gold Post Road / violet Imperial Highway" if mode=="Roads" else "Map mode"
	current_map_mode = mode
	for index in range(mapmode_menu.item_count):
		if str(mapmode_menu.get_item_metadata(index)) == mode:
			mapmode_menu.select(index)
			break
	var values: Dictionary = {}
	if not state.is_empty() and mode in NATIVE_MAP_MODES:
		values = Native.invoke("map_layer", {"mode": mode}).get("colors", {})
	world_map.set_map_mode(mode, values)
	_sync_border_button()


func world_fit() -> void:
	world_map.fit_map()


func _input(event: InputEvent) -> void:
	if _title_visible() or is_instance_valid(_options): return
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if not _binding_action.is_empty() and is_instance_valid(_bindings_dialog) and _bindings_dialog.visible:
		get_viewport().set_input_as_handled()
		_capture_binding(event)
		return
	var pause := Keybindings.matches(event, "pause")
	var japan: bool = current_scenario.get("id","") == "japan_1400"
	var level := Keybindings.speed_level(event) if japan else 0
	var closeup := japan and Keybindings.code_for(event) == KEY_F10 and not Keybindings.is_bound(KEY_F10)
	if not pause and level == 0 and not closeup:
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
	if closeup:
		var active: bool = world_map.toggle_closeup()
		var message := "Map close-up detail " + ("on" if active else "off")
		if _preferences.save_closeup(active) != OK:
			message += "   ·   Could not save this setting."
		_message(message)
	elif pause:
		_toggle_clock()
	else:
		_set_clock_level(level)


func _unhandled_key_input(event: InputEvent) -> void:
	if is_instance_valid(_options): return
	if _title_visible():
		if event is InputEventKey and event.pressed and not event.echo and event.keycode==KEY_ESCAPE and _title_available() and not state.is_empty():
			get_viewport().set_input_as_handled()
			_resume_from_title()
		return
	if event is InputEventKey and event.pressed and not event.echo and not is_instance_valid(editor_view):
		if Keybindings.matches(event, "menu"): _open_action_menu(_game_actions)
		elif Keybindings.matches(event, "mapmodes"): _open_action_menu(_map_actions)
		elif Keybindings.matches(event, "fit"): world_fit()
		elif Keybindings.matches(event, "stop"):
			_stop_selected_armies()
		elif Keybindings.matches(event, "sea_chart") and minimap.compass.is_visible_in_tree() and _quick_bar._available():
			var focused := get_viewport().gui_get_focus_owner()
			if focused is LineEdit or focused is TextEdit: return
			minimap.compass.toggle()
		elif Keybindings.matches(event, "orders") and _order_watch.is_visible_in_tree() and _quick_bar._available():
			_order_watch.toggle()
		elif Keybindings.matches(event, "deselect"):
			if _order_watch.is_visible_in_tree() and _order_watch.body.visible: _order_watch.toggle()
			elif is_instance_valid(_diplomacy_dock): _close_diplomacy_dock()
			else: _clear_selection()
		elif not _quick_bar.handle_key(event): return
		get_viewport().set_input_as_handled()


# Embedded dialogs receive keyboard input in their own viewport. Handle it
# before Escape or Enter can close the dialog during key capture.
class BindingCapture extends Node:
	var host: Control
	func _input(event: InputEvent) -> void:
		if not host._binding_action.is_empty() and event is InputEventKey and event.pressed:
			get_viewport().set_input_as_handled()
			if not event.echo: host._capture_binding(event)


func _capture_binding(event: InputEventKey) -> void:
	if event.keycode == KEY_ESCAPE or event.physical_keycode == KEY_ESCAPE:
		_binding_button.text = Keybindings.caption(_binding_action)
		_binding_action = ""
		_bindings_dialog.dialog_close_on_escape = true
		return
	var error := Keybindings.assign(_binding_action, event, Keybindings.FILE, _quick_bar.visible)
	if error.is_empty():
		_binding_button.text = Keybindings.caption(_binding_action)
		_binding_action = ""
		_bindings_dialog.dialog_close_on_escape = true
		_refresh_binding_hints()
	else:
		_binding_button.text = error


func _open_keybindings() -> void:
	_binding_action = ""
	var body := _dialog("Keybindings")
	_bindings_dialog = body.get_meta("dialog")
	var heading := _label(body,"Choose an action and press a key. Escape cancels.")
	heading.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.custom_minimum_size.x = 670 if _quick_bar.visible else 560
	var actions := Keybindings.DEFAULTS.keys()
	var rows: Container = body
	if _quick_bar.visible:
		var capture := BindingCapture.new()
		capture.host = self
		_bindings_dialog.add_child(capture)
		actions.append_array(Keybindings.JAPAN_DEFAULTS.keys())
		var grid := GridContainer.new()
		grid.columns = 2
		grid.add_theme_constant_override("h_separation", 20)
		body.add_child(grid)
		rows = grid
	for action: String in actions:
		var row := HBoxContainer.new()
		row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		rows.add_child(row)
		_label(row, Keybindings.TITLES[action]).size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var button := _button(row, Keybindings.caption(action), func(): pass, false)
		button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		button.custom_minimum_size = Vector2(92,34)
		button.tooltip_text = "Rebind " + str(Keybindings.TITLES[action])
		button.name = "Binding_" + action
		button.pressed.connect(func():
			if not _binding_action.is_empty() and is_instance_valid(_binding_button):
				_binding_button.text = Keybindings.caption(_binding_action)
			_binding_action = action
			if _quick_bar.visible: _bindings_dialog.dialog_close_on_escape = false
			_binding_button = button
			button.text = "Press a key...")
	_button(body, "Reset defaults", func():
		if Keybindings.reset() != OK: _message("Could not save default bindings.")
		_bindings_dialog.dialog_close_on_escape = true
		_binding_action = ""
		_refresh_binding_hints()
		for action: String in actions:
			(body.find_child("Binding_" + action, true, false) as Button).text = Keybindings.caption(action), false)
	PopupLayout.show_body(body)


func _refresh_binding_hints() -> void:
	_quick_bar.refresh_hints()
	if is_instance_valid(minimap): minimap.compass.refresh_hint()
	(find_child("GameMenuButton", true, false) as Button).tooltip_text = "Game menu (" + Keybindings.caption("menu") + ")"
	(find_child("StopMovement", true, false) as Button).tooltip_text = "Stop movement (" + Keybindings.caption("stop") + ")"


func _open_developer() -> void:
	if _ironman():_message("Developer tools are disabled in Ironman mode.");return
	if state.is_empty(): return
	var body := _dialog("Developer Options")
	var warning := _label(body, "These test settings are saved with this campaign.")
	warning.add_theme_font_size_override("font_size",18)
	for option: String in ["reveal_map", "reveal_information", "show_person_chances", "accept_player_peace"]:
		var toggle := CheckButton.new()
		toggle.name = option
		toggle.custom_minimum_size.y = 39
		toggle.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		toggle.text = {"reveal_map":"Reveal the entire map","reveal_information":"Reveal army strengths and war statistics","show_person_chances":"Show monthly mortality chances", "accept_player_peace":"Rivals accept all valid peace offers"}[option]
		toggle.button_pressed = state.get("developer", {}).get(option, false)
		toggle.toggled.connect(func(enabled: bool): _act("developer_option", {"option": option, "enabled": enabled}))
		body.add_child(toggle)
	_label(body, "Neighbour wars retain treaty/subject restrictions and normal costs.")
	_button(body, "Declare neighbour wars", func(): _act("developer_neighbour_wars"))
	PopupLayout.show_body(body)


func _show_setup(preferred_map: String = "") -> void:
	_close_nation_picker()
	_pause_clock()
	if is_instance_valid(setup_window):
		setup_window.hide()
		setup_window.queue_free()
	setup_window = AcceptDialog.new()
	_theme_dialog(setup_window)
	# An exclusive child suppresses the title bar's close request on Windows.
	setup_window.exclusive = false
	setup_window.title = "Choose a Realm"
	setup_window.ok_button_text = "Begin"
	setup_window.get_ok_button().custom_minimum_size = Vector2(188,40)
	setup_window.get_ok_button().theme = CampaignStyle.make_theme()
	setup_window.get_ok_button().theme_type_variation = "EconomyGoldButton"
	var dialog := setup_window
	dialog.canceled.connect(func():
		if setup_window == dialog:
			_release_setup_catalog()
			_discard_world_preload()
			if _title_visible() or (state.is_empty() and not is_instance_valid(editor_view)):
				_show_title())
	var body := VBoxContainer.new()
	body.custom_minimum_size = Vector2(620, 135)
	add_child(setup_window)
	PopupLayout.attach(setup_window, body)
	_label(body, "Interface colors")
	var colors := OptionButton.new()
	colors.name = "ThemeSelector"
	colors.add_item("Navy / Gold and Parchment")
	colors.add_item("Light Brown / Silver")
	colors.select(0 if dark_theme else 1)
	colors.item_selected.connect(func(index: int):
		dark_theme = index == 0
		_apply_theme())
	body.add_child(colors)
	_label(body, "Rival rulers")
	var difficulty := OptionButton.new()
	difficulty.name = "DifficultySelector"
	for value: String in ["Easy", "Normal", "Hard"]: difficulty.add_item(value)
	difficulty.select(["Easy", "Normal", "Hard"].find(_difficulty))
	difficulty.item_selected.connect(func(index: int): _difficulty = ["Easy","Normal","Hard"][index])
	body.add_child(difficulty)
	SetupOptions.add_selectors(self,body)
	# Keep internal setup metadata, without offering another playable map.
	scenario_menu = OptionButton.new()
	body.add_child(scenario_menu)
	scenario_menu.hide()
	var first_ready := -1
	for entry in scenarios:
		var i := scenario_menu.item_count
		scenario_menu.add_item(entry.name if entry.ready else entry.name + " (geometry unavailable)")
		scenario_menu.set_item_metadata(i, entry)
		scenario_menu.set_item_disabled(i, not entry.ready)
		if entry.ready and (first_ready < 0 or entry.map == preferred_map):
			first_ready = i
	_label(body, "Country")
	var country_row := _realm_banner(body)
	country_menu = OptionButton.new()
	country_menu.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	country_row.add_child(country_menu)
	country_menu.hide()
	setup_flag = TextureRect.new()
	setup_flag.custom_minimum_size = Vector2(78, 50)
	setup_flag.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	setup_flag.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	country_row.add_child(setup_flag)
	_setup_identity = _label(country_row)
	_setup_identity.name = "ChosenRealmIdentity"
	_setup_identity.add_theme_color_override("font_color",Color("#fff2cf"))
	_setup_identity.add_theme_font_size_override("font_size",19)
	_setup_identity.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_setup_identity.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_setup_identity.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	recommended_continents = TabBar.new()
	recommended_continents.name = "RecommendedContinents"
	recommended_continents.add_theme_font_size_override("font_size",14)
	for continent: String in ["Asia", "Europe", "Africa", "Americas", "Oceania"]: recommended_continents.add_tab(continent)
	body.add_child(recommended_continents)
	recommended_continents.tab_changed.connect(_filter_recommended_continent)
	_label(body, "Recommended nations")
	recommended_empty = _label(body, "Recommendations for this continent are coming later.")
	recommended_empty.hide()
	recommended_flags = HFlowContainer.new()
	recommended_flags.name = "RecommendedFlags"
	body.add_child(recommended_flags)
	var other: Button = _button(body, "Other nations", _open_nation_picker)
	other.name = "OtherNations"
	other.tooltip_text = "Search all playable countries by name or capital, or choose one on the map."
	other.custom_minimum_size.y = 36
	scenario_menu.item_selected.connect(_setup_map_selected)
	country_menu.item_selected.connect(_setup_country_selected)
	setup_window.confirmed.connect(_start_from_setup)
	if first_ready >= 0:
		scenario_menu.select(first_ready)
		_setup_map_selected(first_ready)
	PopupLayout.show_body(body)


func _realm_banner(body: VBoxContainer) -> HBoxContainer:
	var panel := PanelContainer.new()
	panel.name = "SelectedRealmBanner"
	panel.add_theme_stylebox_override("panel",preload("res://ui/imperial_controls.gd").plate("#102127","#b28d50",2))
	body.add_child(panel)
	var art := TextureRect.new()
	art.texture = _texture("res://Assets/backgrounds/japan_menu_dawn.png")
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(art)
	var shade := GradientTexture2D.new()
	shade.gradient = Gradient.new()
	shade.gradient.offsets = PackedFloat32Array([0.0,0.42,0.92])
	shade.gradient.colors = PackedColorArray([Color("#0c1a21fa"),Color("#0c1a21e6"),Color("#0c1a211a")])
	shade.width = 256
	shade.height = 1
	var mask := TextureRect.new()
	mask.texture = shade
	mask.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	mask.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(mask)
	var inset := MarginContainer.new()
	for side in ["top","bottom","left","right"]: inset.add_theme_constant_override("margin_"+side,14)
	panel.add_child(inset)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation",15)
	inset.add_child(row)
	return row


func _start_from_setup() -> void:
	if _quitting or scenario_menu.selected < 0 or country_menu.selected < 0:
		return
	_close_nation_picker()
	var dialog := setup_window
	var entry: Dictionary = scenario_menu.get_item_metadata(scenario_menu.selected)
	var chosen: Dictionary = country_menu.get_item_metadata(country_menu.selected)
	if _world_preload != null and _world_preload.running and _world_preload.matches(entry):
		var generation := _campaign_generation
		var revision := _setup_revision
		_world_preload.prioritize()
		_message("Preparing map…")
		await _world_preload.finished
		if setup_window != dialog or generation != _campaign_generation or revision != _setup_revision or is_instance_valid(editor_view):
			return
		_message("")
	if is_instance_valid(dialog): dialog.hide()
	if not start_campaign(entry, str(chosen.tag)) and is_instance_valid(dialog): dialog.show()


func _release_setup_catalog() -> void:
	_close_nation_picker()
	_setup_revision += 1
	_setup_map_path = ""
	_setup_map_modified = 0
	_setup_map_text = ""
	_setup_catalog = {}
	_setup_all_countries = {}
	# Save loads can open a map without ever showing the setup dialog.
	if not is_instance_valid(setup_window): return
	country_menu.clear()
	setup_flag.texture = null
	# Every recommended flag owns a reference to the setup catalog.
	for child: Node in recommended_flags.get_children():
		recommended_flags.remove_child(child); child.queue_free()

func _setup_map_selected(index: int) -> void:
	_release_setup_catalog()
	var entry: Dictionary = scenario_menu.get_item_metadata(index)
	_setup_map_path = str(entry.map)
	_setup_map_modified = FileAccess.get_modified_time(_setup_map_path)
	_setup_map_text = FileAccess.get_file_as_string(_setup_map_path)
	var parsed = JSON.parse_string(_setup_map_text)
	_setup_catalog = parsed if parsed is Dictionary else {}
	_prepare_setup_map(entry)
	_setup_all_countries = _setup_catalog.get("countries", {})
	_realm_text.configure(_setup_all_countries)
	var active: Dictionary = {}
	for province: Dictionary in _setup_catalog.get("provinces", {}).values():
		if province.get("habitable", false) and not province.get("water", false) and str(province.get("terrain", "")) not in ["Ocean", "Sea Zone"] and not province.get("impassable", false): active[str(province.owner)] = int(active.get(str(province.owner), 0)) + 1
	var eligible := preload("res://ui/nation_picker.gd").playable_tags(_setup_catalog)
	var options: Array = []
	for tag: String in Native.read_json("res://data/content/world_systems.json").get("recommended", {}).get(str(entry.id), []):
		if tag in eligible and tag not in options: options.append(tag)
	var ranked: Array = eligible.duplicate()
	if "JMNG" in eligible:
		for throne: String in ["JMNG","JM01","JJOS"]:
			if throne in eligible and throne not in options:
				options.insert(mini(1+["JMNG","JM01","JJOS"].find(throne),options.size()),throne)
	if "PTON" in eligible and "VDAI" in eligible and "XNYU" in eligible:
		options = options.slice(0,5) + ["PTON","VDAI","XNYU"]
	ranked.sort_custom(func(a, b): return int(active[a]) > int(active[b]))
	for tag: String in ranked:
		if options.size() >= 8: break
		if tag not in options and tag != "Neutral": options.append(tag)
	for tag: String in Native.read_json("res://data/content/world_systems.json").get("recommended_by_continent",{}).get(str(entry.id),{}).get("Oceania",[]):
		if tag in eligible and tag not in options:options.append(tag)
	for tag: String in options:
		if tag not in eligible: continue
		var country: Dictionary = _setup_all_countries[tag]
		var i := country_menu.item_count
		country_menu.add_item(str(country.get("short_name",country.name)))
		country_menu.set_item_metadata(i, country)
		country_menu.get_popup().set_item_tooltip(i,str(country.get("name",tag))+"\nRuler: "+str(country.get("starting_ruler",""))+"\n"+preload("res://ui/nation_content.gd").tooltip(_setup_catalog,country))
		var flag := preload("res://ui/nation_flag_button.gd").new()
		flag.icon = _texture(str(country.get("flag_texture", "")))
		flag.expand_icon = true
		flag.custom_minimum_size = Vector2(74,54) if "JMNG" in eligible else Vector2(82,56)
		flag.add_theme_constant_override("icon_max_width", 68); flag.toggle_mode = true
		flag.nation = country; flag.catalog = _setup_catalog
		flag.accessibility_name = str(country.get("name",tag))
		flag.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		flag.name = "Recommended_" + tag; flag.set_meta("continent", str(country.get("continent","Asia"))); recommended_flags.add_child(flag)
		flag.pressed.connect(func(): _choose_setup_tag(tag))
	# Keep the tab order, but don't send the player into empty categories.
	for i in recommended_continents.tab_count:
		var continent := recommended_continents.get_tab_title(i)
		var present := false
		for flag: Button in recommended_flags.get_children():
			var home: String = flag.get_meta("continent","Asia")
			if home == continent or (continent == "Americas" and home in ["North America","South America"]):
				present = true
				break
		recommended_continents.set_tab_disabled(i, not present)
		recommended_continents.set_tab_tooltip(i, "" if present else "No recommended nations here in this scenario.")
	recommended_continents.current_tab = 0
	_filter_recommended_continent(recommended_continents.current_tab)
	if country_menu.item_count > 0:
		country_menu.select(0); _setup_country_selected(0)

func _filter_recommended_continent(index: int) -> void:
	if not is_instance_valid(recommended_flags): return
	var continent := recommended_continents.get_tab_title(index)
	var visible_count := 0
	for flag: Button in recommended_flags.get_children():
		var home := str(flag.get_meta("continent", "Asia"))
		flag.visible = home == continent or (continent == "Americas" and home in ["North America", "South America"])
		if flag.visible: visible_count += 1
	recommended_empty.visible = visible_count == 0


func _prepare_setup_map(entry: Dictionary) -> void:
	if _world_preload != null and not _world_preload.matches(entry):
		_discard_world_preload()
	if _world_preload != null or not state.is_empty() or entry.id != "world_1400" or not entry.ready or "--smoke" in OS.get_cmdline_user_args():
		return
	_world_preload = WorldMapPreload.new()
	add_child(_world_preload)
	_world_preload.start(entry.map, entry.polygons, _setup_catalog)

func _setup_catalog_matches(entry: Dictionary) -> bool:
	return str(entry.map) == _setup_map_path and FileAccess.get_modified_time(_setup_map_path) == _setup_map_modified

func _choose_setup_tag(tag: String) -> void:
	if tag not in preload("res://ui/nation_picker.gd").playable_tags(_setup_catalog): return
	for i in country_menu.item_count:
		if country_menu.get_item_metadata(i).tag == tag:
			country_menu.select(i); _setup_country_selected(i); return
	var record: Dictionary = _setup_all_countries[tag].duplicate()
	record["tag"] = tag
	var index := country_menu.item_count
	country_menu.add_item("%s - %s" % [tag, record.name]); country_menu.set_item_metadata(index, record)
	country_menu.select(index); _setup_country_selected(index)

func _open_nation_picker() -> void:
	if not is_instance_valid(scenario_menu) or scenario_menu.selected < 0: return
	if is_instance_valid(_nation_picker_dialog):
		_nation_picker_dialog.grab_focus()
		return
	var entry: Dictionary = scenario_menu.get_item_metadata(scenario_menu.selected)
	var revision := _setup_revision
	var body := _dialog("Choose a nation")
	var dialog: AcceptDialog = body.get_meta("dialog")
	_nation_picker_dialog = dialog
	var picker := preload("res://ui/nation_picker.gd").new()
	body.add_child(picker)
	picker.configure(self, entry, _setup_catalog)
	picker.nation_chosen.connect(func(tag: String):
		if revision != _setup_revision or not _setup_catalog_matches(entry):
			_close_nation_picker()
			return
		if tag not in picker.country_tags: return
		_choose_setup_tag(tag)
		_close_nation_picker()
		_start_from_setup())
	PopupLayout.show_body(body)

func _close_nation_picker() -> void:
	if is_instance_valid(_nation_picker_dialog):
		_nation_picker_dialog.hide()
		_nation_picker_dialog.queue_free()
	_nation_picker_dialog = null


func _setup_country_selected(index: int) -> void:
	var country: Dictionary = country_menu.get_item_metadata(index)
	setup_flag.texture = _texture(country.get("flag_texture", ""))
	_setup_identity.text = "%s\nRuler: %s" % [country.get("short_name",country.get("name","")),str(country.get("starting_ruler","Not recorded")).split(" (")[0]]
	_setup_identity.text += "\n" + preload("res://ui/nation_content.gd").marker(_setup_catalog,country)
	_setup_identity.tooltip_text = preload("res://ui/nation_content.gd").tooltip(_setup_catalog,country)
	var starter: Dictionary=Native.invoke("clan_origins",{"tags":[country.tag]}).get("entries",{}).get(country.tag,{})
	_setup_identity.text+="\nStarter idea: "+str(starter.get("origin","Landholders"))
	for button: Button in recommended_flags.get_children(): button.set_pressed_no_signal(button.nation.tag == country.tag)
	# Retain the complete country record so the flag and current tag stay in sync.


func start_campaign(entry: Dictionary, country: String) -> bool:
	if entry.get("id","") != "japan_1400":
		_message("Only the Japan campaign is playable on this branch.")
		return false
	if not entry.get("ready", false):
		_message("This scenario requires its original province geometry.")
		return false
	if _world_preload != null and not _world_preload.matches(entry):
		_discard_world_preload()
	var candidate := _read_campaign_map(entry)
	if candidate == null: return false
	var payload := rule_data.duplicate()
	payload.map_json = _setup_map_text if not _setup_map_text.is_empty() and _setup_catalog_matches(entry) else FileAccess.get_file_as_string(entry.map)
	payload.map_path = ProjectSettings.localize_path(str(entry.map))
	payload.country = country
	payload.difficulty = _difficulty
	payload.campaign_options = campaign_options.duplicate()
	payload.seed = 235 if "--smoke" in OS.get_cmdline_user_args() else int(randi())
	if entry.id == "japan_1400":
		payload.japan_events_json = FileAccess.get_file_as_string(JP_EVENTS_PATH)
		payload.frontier_events_json = FileAccess.get_file_as_string("res://data/events/frontier_events.json")
	payload.prime_map = true
	var response := Native.invoke("start", payload)
	if not response.ok:
		_message(response.get("message", "Could not start campaign."))
		return false
	# Release UTF-32 input before allocating any map layers. If the renderer
	# fails, the picker still has its parsed catalog and retry rereads the file.
	payload.clear()
	_setup_map_text = ""
	return _open_map(entry, response, candidate)


func _read_campaign_map(entry: Dictionary) -> WCWorldMap.MapData:
	if _world_preload != null and _world_preload.matches(entry) and _world_preload.ready_map != null:
		return _world_preload.ready_map.data
	var catalog := _setup_catalog if _setup_catalog_matches(entry) else {}
	return world_map.read_scenario(entry.map, entry.polygons, catalog)


func _open_map(entry: Dictionary, response: Dictionary, candidate: WCWorldMap.MapData = null) -> bool:
	if candidate == null:
		candidate = _read_campaign_map(entry)
		if candidate == null: return false
	# The candidate has passed all scenery and geometry checks. Do not reread
	# files after Native.start/load has already replaced the current campaign.
	var prepared: WCWorldMap = _world_preload.ready_map if _world_preload != null else null
	if prepared != null and prepared.data == candidate:
		_use_prepared_map(prepared)
	else:
		world_map.install_scenario(candidate)
	_discard_world_preload()
	if is_instance_valid(setup_window): setup_window.hide()
	_release_setup_catalog()
	if _title_visible():
		_title.hide()
		campaign_interface.show()
	_resume_after_event = false
	_pause_clock()
	_campaign_generation += 1
	_close_diplomacy_dock(false)
	_max_speed_day_ms = 0.0
	for child: Node in get_children():
		if child is AcceptDialog and child != setup_window:
			child.hide()
			child.queue_free()
	event_dialog = null
	_pending_button.hide()
	_close_economy_window()
	_selected_market = ""
	current_scenario = entry
	_fit_campaign_canvas.call_deferred()
	map_catalog = world_map.data.scenario
	_layout_map_overlays()
	_realm_text.configure(response.get("countries",map_catalog.get("countries",{})))
	var japan : bool = map_catalog.get("id","")=="japan_1400"
	_quick_bar.visible = japan
	_title_audio.set_music_active(japan)
	_music_bar.visible = japan
	_borders_only_button.visible = japan
	_fog_button.visible = japan
	var court_member: bool=Native.invoke("imperial_court").get("member",false)
	_imperial_button.visible = japan and (not response.get("mandate",{}).is_empty() or court_member)
	var ming: bool = not response.get("mandate",{}).is_empty()
	_imperial_button.text = ""
	_imperial_button.tooltip_text = "Mandate of Heaven · Emperor, command seats and sworn vassals" if ming and not court_member else "Approach the Emperor, review court support and petition for the shogunate."
	_weather_button.visible = japan
	_frontier_panel.reset(japan and map_catalog.get("region_modules", []).any(func(p: Dictionary):return p.id=="frontier")) # Keep storm reports and any expeditions from older saves.
	_sync_weather_button()
	_sync_border_button()
	var building_grid := _building_grid
	var filter_bar := find_child("BuildingFilters",true,false)
	filter_bar.visible = japan
	filter_bar.get_child(0).button_pressed = true
	var ordered := building_grid.get_children()
	var order_key := "japan_index" if japan else "stock_index"
	ordered.sort_custom(func(a:Node,b:Node): return int(a.get_meta(order_key,100)) < int(b.get_meta(order_key,100)))
	for i in ordered.size():
		var tile: Node = ordered[i]
		building_grid.move_child(tile,i)
		if tile is BuildingButton:
			tile.set_japan_style(japan)
			tile.units = response.get("military",{}).get("unit_roster",[]) if japan else []
		elif tile == _road_builder:
			tile.visible = japan
		else:
			tile.visible = not japan
	selected_province = ""
	selected_army = ""
	selected_armies.clear()
	_province_inspector.clear_details()
	_update_project_actions()
	_render_state(response)
	var country: Dictionary = state.countries[state.player_tag]
	country_flag.texture = _texture(country.get("flag_texture", ""))
	var capital: String = country.get("capital", "")
	if not capital.is_empty():
		world_map.focus_province(capital, 1.0)
		_select_province(capital)
	if _ironman():_files.autosave(Native.invoke_raw("save"))
	return true


func _connect_world_map() -> void:
	if is_instance_valid(minimap): minimap.bind_map(world_map)
	world_map.selecting_diplomacy = _map_diplomacy_active
	world_map.province_selected.connect(_map_province_clicked)
	world_map.recruitment_selected.connect(_show_training_site)
	world_map.construction_selected.connect(_show_building_site)
	world_map.army_selected.connect(_select_army)
	world_map.armies_box_selected.connect(_select_army_box)
	world_map.battle_selected.connect(func(id: String): _after_day(self,_open_battle.bind(id)))
	world_map.siege_selected.connect(func(id: String): _after_day(self,_open_siege.bind(id)))
	world_map.province_context_requested.connect(_map_context)
	world_map.road_context_requested.connect(func(id: String, road_id: String): _map_context(id, false, road_id))
	world_map.province_diplomacy_requested.connect(func(id: String): _map_context(id, true))
	world_map.load_failed.connect(_message)


func _use_prepared_map(prepared: WCWorldMap) -> void:
	var previous: WCWorldMap = world_map
	var parent := previous.get_parent()
	var index := previous.get_index()
	var options := {}
	for key in ["show_country_names", "show_locations", "show_capitals", "show_armies"]:
		options[key] = previous.get(key)
	options["show_borders"] = previous.preferred_borders()
	prepared.size_flags_horizontal = previous.size_flags_horizontal
	prepared.size_flags_vertical = previous.size_flags_vertical
	parent.remove_child(previous)
	prepared.reparent(parent, false)
	parent.move_child(prepared, index)
	prepared.size = previous.size
	prepared.set_display_options(options)
	if previous.political_layer.mode != "Political":
		prepared.set_map_mode(previous.political_layer.mode, previous.political_layer.mode_values)
	prepared.set_process(true)
	previous.queue_free()
	world_map = prepared
	_preferences.apply(self,_preferences.values,false)
	world_map.set_meta("minimap", minimap)
	world_map.set_meta("inspector", sidebar)
	world_map.set_meta("army_inspector", _army_sidebar)
	_connect_world_map()


func _discard_world_preload() -> void:
	if _world_preload != null:
		_world_preload.discard()
		_world_preload = null


func _message(message: String) -> void:
	notice.text = message
	notice.mouse_filter = Control.MOUSE_FILTER_IGNORE if message.is_empty() else Control.MOUSE_FILTER_PASS
	notice.tooltip_text = message
	_notice_icon.visible = not message.is_empty()
	if _title_visible(): _title.status(message)


func _building_action(kind: String, remove: bool) -> void:
	if _province_inspector._last_view.get("province",{}).get("owner","")!=state.get("player_tag",""): return
	if kind == "Artificial Island":
		preload("res://ui/japan_trade_island.gd").review(self,remove)
	elif kind == "Irrigated Rice" and not remove:
		_irrigation.order_rice()
	else:
		_act("remove_building" if remove else "build",{"province":selected_province,"building":kind})


func _act(command: String, payload: Dictionary = {}) -> void:
	var generation := _campaign_generation
	while _advancing and not _quitting:
		await day_advanced
	if _quitting or state.is_empty() or generation != _campaign_generation:
		return
	var response := Native.invoke(command, payload)
	if command == "developer_option" and payload.get("option") == "reveal_map" and response.get("ok", false):
		_message("Fog of war disabled." if payload.enabled else "Fog of war enabled.")
	else:
		_message(response.get("message", response.get("reason", "")))
	if response.get("ok", false):
		if is_instance_valid(_nation_panel):
			if command in ["revolt_concede","formation","split_army","merge_armies","assign_general","hire_general","replenish","stop_move"]:
				_nation_panel.invalidate("Military")
			if command in ["culture_status","foreign_estate","estate_action","enact_law"]: _nation_panel.invalidate("Finance")
			if command in ["culture_status", "state_religion"]: _nation_panel.invalidate("Estates")
			if command in ["enact_law","reform","government"]: _nation_panel.invalidate("Society")
			if command in ["enact_law", "imperial_order"]: _nation_panel.invalidate("Country")
			if command in ["imperial_order","ming_commission","imperial_call"]: _nation_panel.invalidate("Finance")
			if command in ["ming_commission","imperial_call"]:
				_nation_panel.invalidate("Military")
				_nation_panel.invalidate("Diplomacy")
				_nation_panel.invalidate("Country")
			if command == "research":
				if map_catalog.get("id","") == "japan_1400":
					_nation_panel.invalidate("Finance")
				else:
					_nation_panel.invalidate("Technology")
			if command in ["settlement_start","settlement_cancel","advisor","decision","agent_task","upgrade_road","maritime_order","clan_order"]: _nation_panel.invalidate("Finance")
			if command in ["royal_marriage","clan_order"]: _nation_panel.invalidate("Diplomacy")
			if command in ["take_loan","repay_loan","bankruptcy","hire_person","hire_general","developer_option","reform","government","royal_marriage","advisor","decision","agent_task"]: _nation_panel.invalidate("Country")
		_render_state(Native.invoke("snapshot", {"prime_map": true}))
		if command == "decision":_realm_text.configure(state.countries)
		if is_instance_valid(_nation_panel):
			var section: String=NationManagement.SECTIONS[_nation_panel.current_tab]
			if not _nation_panel.built.has(section):
				_nation_panel.populate(section)


func advance(days: int) -> void:
	while _advancing and not _quitting:
		await day_advanced
	if _quitting or state.is_empty():
		return
	var mode := current_map_mode if not world_map.borders_only and current_map_mode in NATIVE_MAP_MODES else ""
	var response := Native.invoke("advance_background", {"days": days, "map_overlay": mode,
		"compact_snapshot": true, "map_delta": true, "map_base": int(state.get("map_frame", 0))})
	if not response.get("ok", false):
		_finish_advance(response)
		return
	_advancing = true
	set_process(true)
	await day_advanced


func _exit_tree() -> void:
	Native.discard_decode()


func _process(_delta: float) -> void:
	var response := Native.poll_advance(state)
	if response.get("pending", false):
		return
	set_process(false)
	_advancing = false
	if _quitting:
		day_advanced.emit()
		return
	_finish_advance(response)
	day_advanced.emit()
	_advance_on_clock.call_deferred()
	_queue_max_speed()


func _request_exit() -> void:
	if _ironman() and not _advancing:_files.autosave(Native.invoke_raw("save"))
	if _quitting:
		return
	_quitting = true
	_setup_revision += 1
	_pause_clock()
	var preload_task := _world_preload
	if is_instance_valid(preload_task):
		preload_task.discard()
	_message("Closing World Conquest…")
	if _advancing:
		Native.invoke("cancel_advance")
		await day_advanced
	if is_instance_valid(preload_task) and preload_task.running:
		await preload_task.finished
	if _ironman():_files.autosave(Native.invoke_raw("save"))
	get_tree().quit()


func _advance_on_clock() -> void:
	if _quitting or timer.is_stopped() or not _clock_tick_due or _advancing:
		return
	_clock_tick_due = false
	if not state.get("game_over", false) and state.get("events", []).is_empty():
		advance(1)
	elif not state.get("events",[]).is_empty():
		_defer_next_event()


func _finish_advance(response: Dictionary) -> void:
	if not response.get("ok", false):
		_pause_clock()
		_message(response.get("message", "Could not advance."))
		return
	var before: Dictionary = state.get("date",{})
	_render_frame(response)
	_maybe_autosave(before,state.get("date",{}))


func _render_frame(response: Dictionary) -> void:
	# Rebuild only against the exact acknowledged map. Shallow-copy edited
	# dictionaries to keep every previous layer immutable for render caches.
	if response.has("reuse_map") or response.has("map_delta"):
		var layers: Array = response.get("reuse_map", [])
		var patches: Dictionary = response.get("map_delta", {})
		if response.map_base == state.get("map_frame") and state.has_all(layers) and state.has_all(patches.keys()):
			for key: String in layers:
				response[key] = state[key]
			if not patches.is_empty() and not response.has("_patch_base"):
				Native.prepare_patches(response, state)
			response.erase("reuse_map")
			response.erase("map_base")
		else:
			var full := Native.invoke("snapshot", {"prime_map": true})
			if response.has("map_overlay"):
				full.map_overlay = response.map_overlay
			response = full
	_render_state(response)
	response.erase("map_delta")
	response.erase("_patch_base")


func _set_clock_level(level: int) -> void:
	if level < 1 or level > SpeedControl.MAX_LEVEL or level == _clock_level:
		return
	_clock_level = level
	if _clock_running():
		_run_clock()
	else:
		_refresh_clock_indicator()


func _toggle_clock() -> void:
	if state.is_empty() or state.get("game_over", false):
		return
	if _clock_running():
		_pause_clock()
	elif state.get("events", []).is_empty():
		_run_clock()
	else:
		_reopen_event()


func _run_clock() -> void:
	if _quitting or state.get("game_over", false) or not state.get("events", []).is_empty():
		return
	_clock_tick_due = false
	_max_speed_running = _clock_level == SpeedControl.MAX_LEVEL
	if _max_speed_running:
		timer.stop()
		_queue_max_speed()
	else:
		timer.start(DAY_INTERVALS[_clock_level - 1])
	_refresh_clock_indicator()


func _pause_clock() -> void:
	if _clock_running():
		var stack:=get_stack()
		print("[Clock] pause day=",state.get("day",0)," source=",stack[1].get("function","") if stack.size()>1 else "unknown"," pending=",state.get("events",[]).size())
	_clock_tick_due = false
	_max_speed_running = false
	timer.stop()
	_refresh_clock_indicator()


func _refresh_clock_indicator() -> void:
	speed.set_clock(_clock_level, not _clock_running())
	if is_instance_valid(world_map) and is_instance_valid(world_map.overlay_layer) and world_map.overlay_layer.marches.enabled():
		var overlay = world_map.overlay_layer
		overlay.marches.restart_clock()
		overlay.set_process(overlay.marches.is_running())


func _clock_running() -> bool:
	return _max_speed_running or not timer.is_stopped()


func _queue_max_speed() -> void:
	# Let any orders waiting on day_advanced run before requesting more days.
	if _max_speed_running:
		_advance_at_capacity.call_deferred()


func _advance_at_capacity() -> void:
	if not _max_speed_running or _advancing or state.is_empty() or state.get("game_over", false) or not state.get("events", []).is_empty():
		return
	var days := 1
	if _max_speed_day_ms > 0.0 and not _order_watch.watch.button_pressed:
		days = clampi(roundi(MAX_SPEED_BATCH_MS / _max_speed_day_ms), 1, MAX_SPEED_BATCH_DAYS)
	var generation := _campaign_generation
	var before := int(state.day)
	var started := Time.get_ticks_usec()
	await advance(days)
	var completed := int(state.get("day", before)) - before
	if generation != _campaign_generation or completed <= 0:
		return
	var sample_ms := (Time.get_ticks_usec() - started) / (completed * 1000.0)
	_max_speed_day_ms = sample_ms if _max_speed_day_ms <= 0.0 else lerpf(_max_speed_day_ms, sample_ms, 0.35)


func _render_state(next: Dictionary) -> void:
	if not next.get("ok", false):
		return
	state = next
	if state.get("events",[]).is_empty():_event_postponed=false
	var messages:=int(state.get("diplomatic_inbox_count",0))
	_pending_button.visible=_event_postponed or messages>0
	_pending_button.text="Diplomatic messages (%d)"%messages if messages>0 and not _event_postponed else "Pending event"
	if is_instance_valid(_game_actions):
		_game_actions.set_item_disabled(3,_ironman());_game_actions.set_item_disabled(8,_ironman())
	_sync_governing_entity()
	_frontier_panel.update_reports(state)
	if state.get("id") == "japan_1400":
		_sync_fog_button()
	_sync_context_windows()
	_update_war_banners(state.get("war_banners", []))
	var date: Dictionary = state.date
	date_label.text = "%d %s %d" % [date.day, MONTHS[int(date.month) - 1], date.year]
	var country: Dictionary = state.countries[state.player_tag]
	realm_name.text = str(country.get("short_name",country.get("name","")))
	realm_name.tooltip_text = realm_name.text
	treasury_label.text = "Gold\n%.2f" % country.get("treasury", 0.0)
	stability_label.text = "Stability\n%d" % country.get("stability", 0)
	var periods := _hud_periods()
	var gold_lines := PackedStringArray(["Treasury balance. Actual net changes include spending, loans and events."])
	gold_lines.append_array(_hud_monthly_lines("treasury", periods))
	var office: Dictionary = state.get("shogunate",{})
	if not office.get("tag","").is_empty():
		var holder := str(state.countries.get(office.tag,{}).get("name",office.tag))
		gold_lines.append("Shogunal tariff  %d%%   ·   Kyoto held by %s" % [office.rate,holder])
		var report: Dictionary = country.get("last_economy_report",{})
		if report.has("shogun_tariff"):
			gold_lines.append("Last tariff settlement  %+.2f gold" % report.shogun_tariff)
	var monthly: Dictionary = state.get("hud_monthly_change", {})
	if monthly.has("finance_settlement_net"):
		gold_lines.append("Last Finance settlement net: %s." % _hud_signed_change("treasury", float(monthly.finance_settlement_net)))
	_set_hud_tooltip(treasury_label, "\n".join(gold_lines))
	_set_hud_tooltip(stability_label, "Stability.\n" + "\n".join(_hud_monthly_lines("stability", periods)))
	_refresh_manpower(state.military, periods)
	prestige_label.text = "Prestige\n%.1f" % country.get("prestige", 0.)
	_set_hud_tooltip(prestige_label, "Prestige (-100 to 100): an earned diplomatic resource. Spent on agreements, diets and religious policy. Earned gradually and through victories.\n" + "\n".join(_hud_monthly_lines("prestige", periods)))
	for role: String in agent_buttons:
		var count: Dictionary=country.get("agent_summary",{}).get(role,{})
		var role_name := _agent_role_name(role)
		agent_buttons[role].tooltip_text = preload("res://ui/agent_tooltips.gd").purpose(role, role_name)
		agent_buttons[role].text="%s %d/%d" % [role_name,count.get("available",0),count.get("max",1)]
		if role == "merchant":
			var hint := "Click for Trade Routes. Right-click for merchant assignments." if state.id == "japan_1400" else "Select a province, then click Merchant to assign a task."
			agent_buttons[role].tooltip_text += "\n" + hint + "\n" + TradeRouteView.merchant_tooltip(count)
	_queue_economy_refresh()
	infamy_label.text = "Infamy\n%.1f" % country.get("infamy", 0.)
	_set_hud_tooltip(infamy_label, "Infamy (flat value): conquest and hostile actions increase it; it decays monthly. Higher infamy reduces diplomatic opinion and acceptance.\n" + "\n".join(_hud_monthly_lines("infamy", periods)))
	corruption_label.text = "Corruption\n%.1f%%" % country.get("corruption", 0.)
	_set_hud_tooltip(corruption_label, "Corruption raises non-money power costs by +%.1f%%.\nAdministrative capacity: %d / %.1f territories.\nProjected monthly corruption: %+.2f points.\nInflation: %.2f%% (higher gold prices).\n%s" % [country.get("corruption", 0), country.get("governed_territories", 0), country.get("administrative_capacity", 0), country.get("corruption_monthly_change", 0), country.get("inflation", 0), "\n".join(_hud_monthly_lines("corruption", periods))])

	var has_roster := not (state.military.get("unit_roster", []) as Array).is_empty()
	_province_roster.visible = has_roster
	_cancel_recruit.visible = not has_roster
	for kind: String in _recruit_buttons:
		var hire: Button = _recruit_buttons[kind]
		hire.visible = not has_roster
		if has_roster: continue
		var quote: Dictionary = state.military.get("recruitment_prices",{}).get(kind,{})
		if kind=="matchlock":
			hire.visible = state.military.has("matchlocks_unlocked")
			hire.disabled = not state.military.get("matchlocks_unlocked",false)
		hire.tooltip_text = "Research Matchlock Adoption first." if hire.disabled and kind=="matchlock" else ("%.2f gold on completion · %d days · 200 manpower" % [quote.gold,quote.days] if not quote.is_empty() else "")
	var queue: Array = state.military.recruitment_queue
	if has_roster:
		var slots := mini(state.military.recruitment_queue_slots, state.military.recruitment_army_slots)
		recruitment_text.text = "Soldiers %d / %d     ·     Open slots %d" % [state.military.men, state.military.army_capacity, slots]
		recruitment_text.tooltip_text = "One regiment requires 200 manpower and one army slot. Gold and manpower are charged on completion."
	else:
		recruitment_text.text = "Soldiers %d / %d\nQueue: %d order(s)" % [state.military.men, state.military.army_capacity, queue.size()]
		recruitment_text.tooltip_text = ""
	# apply_state publishes the army list once, with selection already reconciled.
	_update_army_selection(false)
	world_map.overlay_layer.sync_march_clock(timer, int(state.day), state.armies)
	world_map.apply_state(state)
	_order_watch.refresh(state,_campaign_generation)
	if is_instance_valid(_road_menu): _road_menu.refresh()
	if not world_map.borders_only and current_map_mode in NATIVE_MAP_MODES:
		var layer: Dictionary = state.get("map_overlay", {})
		if layer.get("mode") == current_map_mode:
			world_map.set_map_mode(current_map_mode, layer.colors)
		else:
			_choose_map_mode(current_map_mode)
	if is_instance_valid(journal): journal.refresh(state.get("log",[]))
	if not selected_province.is_empty():
		_render_inspection(selected_province)
	if next.get("game_over", false):
		_resume_after_event = false
		_pause_clock()
		_message("The historical campaign concludes.")
	if not state.get("events", []).is_empty() and "--smoke" not in OS.get_cmdline_user_args():
		_defer_next_event()


func _refresh_manpower(military: Dictionary, periods: Array[Dictionary] = []) -> void:
	var reserve := int(military.manpower)
	var reserve_limit := int(military.manpower_capacity)
	var source_country: Dictionary=state.countries.get(str(state.player_tag),{})
	var daily:=float(source_country.get("manpower_daily_rate",0.0))
	var credit:=float(source_country.get("manpower_recovery_credit",0.0))
	var next_gain := mini(int(floor(daily+credit+0.000000001)), maxi(0, reserve_limit - reserve))
	var spent := int(military.manpower_spent_today)
	var queued := int(military.manpower_queued)
	if maxi(reserve,reserve_limit) >= 100000:
		manpower_label.text = "Manpower\n%dk / %dk" % [roundi(reserve/1000.),roundi(reserve_limit/1000.)]
	else:
		manpower_label.text = "Manpower\n%d / %d" % [reserve, reserve_limit]
	var lines := PackedStringArray([
		"Manpower reserves  %d / %d" % [reserve, reserve_limit],
		"Mobilization per day  +%.2f (while new reserve is being raised)" % daily,
		"Next day  +%d people (including carried fraction)" % next_gain,
	])
	lines.append("Spent today  " + ("−%d" % spent if spent > 0 else "0"))
	lines.append("Queued recruitment  " + ("−%d on completion" % queued if queued > 0 else "0"))
	lines.append("Army size / limit  %d / %d" % [military.men, military.army_capacity])
	var guard := int(state.get("shogunate",{}).get("force_bonus",0))
	if guard > 0: lines.append("Includes +%d army capacity for holding Kyoto." % guard)
	lines.append_array(_hud_monthly_lines("manpower", periods))
	lines.append("Last month population growth diverted  +%d" % int(source_country.get("growth_manpower_last_month",0)))
	lines.append("Growth share: %.2f%%, scaled by provincial Authority. Only Peasant regiments refill, monthly on owned core land." % (100.*float(source_country.get("conscription_fraction",0.015))))
	_set_hud_tooltip(manpower_label, "\n".join(lines))


func _defer_next_event() -> void:
	call_deferred("_show_next_event")


func _postpone_event(dialog: AcceptDialog) -> void:
	_event_postponed=true
	if dialog != event_dialog: return
	event_dialog = null
	dialog.hide()
	dialog.queue_free()
	_resume_after_event = false
	_pending_button.tooltip_text = str(state.events[0].get("title", "")) if not state.events.is_empty() else ""
	_pending_button.visible = not state.events.is_empty()


func _reopen_event() -> void:
	_event_postponed=false
	if state.get("events",[]).is_empty() and int(state.get("diplomatic_inbox_count",0))>0:
		var response:=Native.invoke("open_diplomatic_message")
		if response.get("ok",false):_render_state(Native.invoke("snapshot"))
	_pending_button.hide()
	_defer_next_event()


func _show_next_event() -> void:
	if _title_visible() or is_instance_valid(_options) or _event_postponed: return
	if _quitting or not is_inside_tree() or is_instance_valid(event_dialog) or state.get("events", []).is_empty():
		return
	if is_instance_valid(editor_view):
		if not editor_view.tree_exited.is_connected(_defer_next_event):
			editor_view.tree_exited.connect(_defer_next_event, CONNECT_ONE_SHOT)
		return
	for window: Window in find_children("*", "Window", true, false):
		if window.visible and (window.exclusive or window == setup_window):
			_pending_button.visible=true
			_pending_button.tooltip_text="Awaiting response: "+str(state.events[0].get("title","Event"))
			if not window.visibility_changed.is_connected(_defer_next_event):
				window.visibility_changed.connect(_defer_next_event, CONNECT_ONE_SHOT)
			if not window.tree_exited.is_connected(_defer_next_event):
				window.tree_exited.connect(_defer_next_event, CONNECT_ONE_SHOT)
			return
	var item: Dictionary = state.events[0]
	if _clock_running():
		_resume_after_event = true
		_pause_clock()
	event_dialog = AcceptDialog.new()
	_theme_dialog(event_dialog)
	if current_scenario.get("id","") == "japan_1400":
		var view := item.duplicate(true)
		if item.type not in ["jp_choice","jp_outcome"]:
			view.type = "jp_choice" if item.type in ["choice", "ai_diplomacy"] else "jp_outcome"
			view.category = "diplomacy" if item.type in ["ai_diplomacy","peace"] else "historical"
			if not view.get("effect",{}).is_empty():view.effect_tooltip=preload("res://ui/event_effects.gd").block(view.effect)
			for opt: Dictionary in view.get("options", []):
				opt.effects = [{"text_en":str(opt.get("outcome",""))}]
		add_child(event_dialog)
		event_dialog.canceled.connect(_postpone_event.bind(event_dialog))
		preload("res://ui/japan_event_panel.gd").populate(self,event_dialog,view)
		return
	event_dialog.title = item.get("heading", "Campaign Event")
	var body := VBoxContainer.new()
	body.custom_minimum_size.x = 560
	add_child(event_dialog)
	PopupLayout.attach(event_dialog, body)
	var images := Native.read_json("res://data/events/wc_image_map.json")
	var image_path = images.get("images", {}).get(item.get("image", "img_event_001"), "")
	if image_path is String and not image_path.is_empty():
		var texture := _texture("res://Assets/event_images/" + image_path.get_file())
		if texture != null:
			var art := TextureRect.new()
			art.texture = texture
			art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			art.custom_minimum_size.y = minf(120.0, size.y / 7.0)
			body.add_child(art)
	var title := _label(body, item.get("title", "Event"))
	title.add_theme_font_size_override("font_size", 20)
	_label(body, item.get("description", "")).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var options: Array = item.get("options", [])
	if item.get("type", "") in ["choice", "ai_diplomacy"]:
		var i := 0
		for option in options:
			var index := i
			var choice := _button(body, option.get("label", "Choose"), func(): _event_answer(index))
			choice.tooltip_text = preload("res://ui/event_effects.gd").tooltip(option)
			i += 1
		event_dialog.get_ok_button().hide()
	else:
		event_dialog.confirmed.connect(func(): _event_answer(-1))
	event_dialog.canceled.connect(func(): _event_answer(0 if item.get("type", "") in ["choice", "ai_diplomacy"] else -1))
	PopupLayout.show_body(body)


func _event_answer(option: int) -> void:
	if not is_instance_valid(event_dialog) or state.get("events", []).is_empty():
		return
	var current: Dictionary = state.events[0]
	var closed := event_dialog
	event_dialog = null
	closed.hide()
	closed.queue_free()
	# Keep the current level of detail when resuming from a timed event.
	# Opening decisions still return full records until the first advance.
	var payload := {"option": option}
	if state.has("map_frame") and not state.has("known"):
		payload.merge({"map_base": int(state.map_frame), "compact_snapshot": true, "map_delta": true})
	else:
		payload.prime_map = true
	var result := Native.invoke("event", payload)
	if result.get("ok", false):
		_render_frame(result)
		if current.get("type", "") == "peace":
			call_deferred("_open_peace", current.get("target", ""))
		if state.get("events", []).is_empty() and _resume_after_event:
			_resume_after_event = false
			_run_clock()
	else:
		_message(result.get("message", "Could not answer the campaign event."))
		_defer_next_event()


func _show_building_site(province: String) -> void:
	if state.get("id","") != "japan_1400" or not map_catalog.provinces.has(province): return
	_select_province(province)
	_province_inspector._tabs.current_tab = _province_inspector.page_body("Buildings").get_parent().get_index()
	_province_inspector.page_body("Buildings").get_parent().scroll_vertical = 0


func _show_training_site(province: String, centre := false) -> void:
	if state.get("id", "") != "japan_1400" or not map_catalog.provinces.has(province): return
	_select_province(province)
	_province_inspector._tabs.current_tab = _province_inspector.page_body("Recruitment").get_parent().get_index()
	if centre: world_map.focus_province(province)


func _select_province(province: String, clear_army: bool = true) -> void:
	_close_diplomacy_dock(false)
	if clear_army:
		selected_army = ""
		selected_armies.clear()
		_update_army_selection()
	selected_province = province
	_selection_kind="province" if clear_army or selected_army.is_empty() else "army"
	world_map.set_selected_province(province)
	_render_inspection(province)


func _render_inspection(province: String) -> void:
	_sync_sidebar_visibility()
	if is_instance_valid(_diplomacy_dock): return
	_update_diplomacy_button(province)
	_province_siege.visible=state.get("map_markers",[]).any(func(pin: Dictionary):return pin.get("kind")=="siege" and pin.get("province")==province)
	if _selection_kind=="army" and not selected_army.is_empty():
		if not _advancing:
			var selection: Array=[]
			for army: Dictionary in state.get("armies",[]):
				if str(army.id)==selected_army or str(army.id) in selected_armies:selection.append(army)
			_army_inspector.show_selection(selection)
		return
	if province.is_empty():
		_province_inspector.clear_details()
		_update_project_actions()
		return
	if _advancing:
		return
	var view := Native.invoke("inspect", {"province": province, "building_previews": _province_inspector.buildings_selected()})
	if not view.get("ok", false):
		_province_inspector.clear_details(view.get("message", "This location is unavailable."))
		_update_project_actions()
		return
	_province_inspector.show_province(view)
	var focus_bar:=_province_inspector.find_child("DevelopmentFocus",true,false)
	if focus_bar!=null:
		for button: Button in focus_bar.get_children():
			var kind:=str(button.name).trim_prefix("Focus_")
			button.set_pressed_no_signal(view.province.get("development_focus","")==kind)
			button.text=("Active\n" if button.button_pressed else "")+kind
			button.disabled=view.province.get("owner","")!=state.player_tag or view.province.get("controller",view.province.get("owner",""))!=state.player_tag
			var budget:float=float(state.countries[state.player_tag].get("budget",{}).get("development",50))
			var rate:float=(.018+clampf(budget,0,100)*.00055)*(2.2 if button.button_pressed else .22)
			var office_jobs:=0.
			var local_buildings:Dictionary=view.province.get("buildings",{})
			for office:String in ["Agricultural Office","Commercial Office","Public Works Office"]:office_jobs+=1500.*float(local_buildings.get(office,0))
			var office_name:String={"Agriculture":"Agricultural Office","Commerce":"Commercial Office","Infrastructure":"Public Works Office"}.get(kind,"")
			var elite:float=float(view.province.get("demographics",{}).get("social_counts",{}).get("Elite",0))
			if int(local_buildings.get(office_name,0))>0:rate*=1.+.5*minf(1.,elite/maxf(1.,office_jobs))
			var progress:float=float(view.province.get("development_progress",{}).get(kind,0))
			var level:int=int(view.province.get("development",{}).get(kind,0))
			button.tooltip_text="%s development focus\nLevel %d/10 - progress %.1f%%\nAt current Development budget: +%.2f%% per month. About %d months to the next level.\nActive focus receives 2.2x growth; other categories 0.22x."%[kind,level,100*progress,100*rate,maxi(0,ceili((1-progress)/rate))]
			if level>=10:button.tooltip_text="Maximum development level (10)."
	_frontier_panel.refresh(view.province)
	_irrigation.sync()
	_mine_sites.sync()
	if _province_inspector.buildings_selected():
		_filter_buildings(_building_category)
	_update_province_roster(view)
	_update_project_actions(view)


func _update_province_roster(view: Dictionary) -> void:
	if not _province_roster.visible or not view.has("province"): return
	var tabs := _province_inspector._tabs
	var recruiting := tabs.get_current_tab_control() == _province_inspector.page_body("Recruitment").get_parent()
	_province_inspector._preview.visible = true
	if recruiting:
		_province_roster.show_province(state.military, view.province)


func _update_project_actions(view: Dictionary = {}) -> void:
	var actions: Dictionary = view.get("project_actions", {})
	for kind: String in _project_buttons:
		var button: Button = _project_buttons[kind]
		var availability: Dictionary = actions.get(kind, {})
		button.visible = not view.get("province",{}).get("water",true) and view.get("province",{}).get("owner","Neutral")!="Neutral" and not view.get("province",{}).get("impassable",false)
		button.disabled = not availability.get("ok", false)
		button.tooltip_text = str(availability.get("message", "Select an explored land location."))
		if availability.get("ok",false):button.tooltip_text+="\n%d days. Cost: %.2f %s." % [availability.get("required_days",0),availability.get("cost",0),availability.get("currency","gold")]


func _select_army(id: String, allow_multi: bool = true) -> void:
	for army in state.get("armies", []):
		if str(army.id) == id:
			if allow_multi and army.owner == state.player_tag and Input.is_key_pressed(KEY_CTRL):
				if id in selected_armies: selected_armies.erase(id)
				else: selected_armies.append(id)
			else:
				selected_armies.assign([id] if army.owner == state.player_tag else [])
			selected_army = id
			if army.owner == state.player_tag and not id in selected_armies:
				selected_army = selected_armies.back() if not selected_armies.is_empty() else ""
			_select_province(army.province, false)
			_update_army_selection()
			break


func _select_local_armies() -> void:
	selected_armies.clear()
	for army: Dictionary in state.get("armies", []):
		if army.owner == state.player_tag and army.province == selected_province:
			selected_armies.append(str(army.id))
	selected_army = selected_armies.front() if not selected_armies.is_empty() else ""
	_selection_kind = "army" if not selected_army.is_empty() else "province"
	_update_army_selection()
	_render_inspection(selected_province)
	_message("Selected %d local armies. Ctrl-click own markers to change the group." % selected_armies.size())


func _stop_selected_armies() -> void:
	if selected_armies.size() > 1:
		_act("army_group", {"action": "stop", "armies": selected_armies.duplicate()})
	elif not selected_army.is_empty():
		_act("stop_move", {"army": selected_army})


func _update_army_selection(update_map := true) -> void:
	if state.is_empty():
		return
	var group := {}
	var track_lead := not selected_army.is_empty()
	if not selected_armies.is_empty():
		var owned := {}
		for army: Dictionary in state.armies:
			if army.owner == state.player_tag: owned[str(army.id)] = true
		selected_armies.assign(selected_armies.filter(func(id: String): return owned.has(id)))
		for id: String in selected_armies: group[id] = true
		if not group.has(selected_army):
			selected_army = selected_armies.front() if not selected_armies.is_empty() else ""
	var can_order := false
	var found := false
	for army: Dictionary in state.armies:
		var id := str(army.id)
		army.selected = id == selected_army or group.has(id)
		if id == selected_army:
			can_order = army.owner == state.player_tag
			found = true
			# Keep the highlight and province shortcuts on the lead army's current
			# province without moving the camera or reopening the inspector.
			var location := str(army.get("province", ""))
			if _selection_kind == "army" and not location.is_empty() and location != selected_province:
				selected_province = location
				world_map.set_selected_province(location)
	# A foreign army is never in the player's multi-selection. Drop its last
	# visible details as soon as the observed snapshot omits the formation.
	if track_lead and not found:
		selected_army = ""
		if _selection_kind == "army":
			_selection_kind = ""
			selected_province = ""
			world_map.set_selected_province("")
			_army_inspector.show_selection([])
			_sync_sidebar_visibility()
	for button: Button in _army_order_buttons: button.disabled = not can_order
	if can_order:_army_inspector.refresh_actions()
	if update_map: world_map.set_armies(state.armies)


func _map_context(id: String, diplomatic: bool = false, road_id: String = "") -> void:
	if state.is_empty():
		return
	diplomatic = diplomatic or Input.is_key_pressed(KEY_SHIFT) or _map_diplomacy_active()
	if not _player_army(selected_army).is_empty() and not diplomatic:
		if selected_armies.size() > 1:
			if selected_armies.all(func(key: String): return _player_army(key).get("province") == id and _player_army(key).get("status") == "moving"):
				_stop_selected_armies()
			else:
				_act("army_group", {"action": "move", "armies": selected_armies.duplicate(), "province": id})
			return
		if _player_army(selected_army).get("province") == id:
			_after_day(self, _stop_army_at.bind(selected_army, id))
		else:
			_act("move", {"army": selected_army, "province": id})
		return
	if not diplomatic and not road_id.is_empty() and map_catalog.provinces.get(road_id,{}).get("region_pack","") in ["ming","frontier","southern"]:
		_after_day(self, _open_road_menu.bind(road_id, _campaign_generation))
		return
	var tag: String = state.territory_owner.get(id, "Neutral")
	if diplomatic and tag != "Neutral":
		if state.id == "japan_1400":
			_after_day(self, _choose_diplomatic_province.bind(id, _campaign_generation))
		else:
			_after_day(self, _diplomacy.bind(tag))


func _open_road_menu(id: String, generation: int) -> void:
	if generation != _campaign_generation or current_scenario.get("id") != "japan_1400": return
	if not is_instance_valid(_road_menu) or _road_menu.dialog.is_queued_for_deletion():
		_road_menu = preload("res://ui/japan_road_menu.gd").new()
		_road_menu.setup(self)
	_road_menu.open(id)


func _player_army(id: String) -> Dictionary:
	if id.is_empty(): return {}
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
	_theme_dialog(dialog)
	dialog.title = title
	dialog.exclusive = false
	dialog.ok_button_text = "Close"
	dialog.get_ok_button().custom_minimum_size = Vector2(126,34)
	var body := VBoxContainer.new()
	body.custom_minimum_size = Vector2(560, 100)
	add_child(dialog)
	PopupLayout.attach(dialog, body)
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	return body


func _open_nation_management(section: String = "Society", tag: String = "") -> void:
	if state.is_empty(): return
	_close_diplomacy_dock()
	if section=="Diplomacy":
		_close_battle()
		_close_peace()
	if not is_instance_valid(_nation_dialog) or _nation_dialog.is_queued_for_deletion():
		var body := _dialog("Nation Management")
		_nation_dialog = body.get_meta("dialog")
		_nation_dialog.set_meta("fixed_content_size", Vector2(1120,740))
		body.size_flags_vertical = Control.SIZE_EXPAND_FILL
		_nation_panel = NationManagement.new()
		_nation_panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
		body.add_child(_nation_panel)
		_nation_panel.configure(self, str(state.player_tag))
		_nation_dialog.confirmed.connect(_flush_nation_finance)
		_nation_dialog.canceled.connect(_flush_nation_finance)
	_nation_panel.show_section(section, tag)
	if section=="Diplomacy":_diplomacy_was_at_war=_at_war_with(_nation_panel.target)
	PopupLayout.show_body(_nation_dialog.get_meta("content"))


func _flush_nation_finance() -> void:
	if is_instance_valid(_finance_menu): _finance_menu.flush_pending_budget_changes()


func _open_logs() -> void:
	if is_instance_valid(_logs_dialog) and not _logs_dialog.is_queued_for_deletion():
		PopupLayout.show_body(_logs_dialog.get_meta("content"))
		return
	var body := _dialog("Game Log")
	_logs_dialog = body.get_meta("dialog")
	journal = ChronicleLog.new()
	journal.setup(body,_realm_text)
	journal.refresh(state.get("log",[]))
	PopupLayout.show_body(body)


func _known_clan(province: String) -> String:
	if state.get("id","") != "japan_1400" or province.is_empty(): return ""
	# Snapshot owners are remembered under fog, but completely unexplored land
	# has a live fallback which must never be shown in the inspector.
	if int(state.visibility.get(province,0)) == 0: return ""
	var tag := str(state.territory_owner.get(province,""))
	if tag == "Neutral" or not state.countries.has(tag) or state.countries[tag].get("eliminated",false): return ""
	return tag


func _update_diplomacy_button(province: String) -> void:
	var tag := _known_clan(province)
	_province_diplomacy.visible = not tag.is_empty() and tag != state.get("player_tag","")
	if not _province_diplomacy.visible or _province_diplomacy.get_meta("owner_tag","") == tag: return
	_province_diplomacy.set_meta("owner_tag",tag)
	_province_diplomacy.icon = world_map.data.flag(tag)
	var clan := str(state.countries[tag].get("short_name",state.countries[tag].get("name",tag)))
	_province_diplomacy.text = "Diplomacy   ·   " + clan
	_province_diplomacy.tooltip_text = "Open diplomacy with %s, the owner of this province." % clan


func _map_diplomacy_active() -> bool:
	if state.get("id","") != "japan_1400": return false
	if is_instance_valid(_diplomacy_dock): return true
	return is_instance_valid(_nation_dialog) and _nation_dialog.visible and not _nation_dialog.is_queued_for_deletion() \
		and is_instance_valid(_nation_panel) and _nation_panel.current_tab == NationManagement.SECTIONS.find("Diplomacy")


func _map_province_clicked(province: String) -> void:
	if not _map_diplomacy_active():
		_select_province(province)
		return
	var source: Control = _diplomacy_dock if is_instance_valid(_diplomacy_dock) else _nation_panel
	_after_day(source, _choose_diplomatic_province.bind(province,_campaign_generation,true))


func _open_province_diplomacy() -> void:
	if _province_diplomacy.visible and not _known_clan(selected_province).is_empty():
		_choose_diplomatic_province(selected_province,_campaign_generation)


func _choose_diplomatic_province(province: String, generation: int, from_panel := false) -> void:
	if generation != _campaign_generation or (from_panel and not _map_diplomacy_active()): return
	var tag := _known_clan(province)
	if tag.is_empty():
		_message("Choose an explored province belonging to a clan.")
		return
	selected_army = ""
	selected_armies.clear()
	_selection_kind = "province"
	selected_province = province
	world_map.set_selected_province(province)
	_update_army_selection()
	if _map_diplomacy_active() and not is_instance_valid(_diplomacy_dock):
		_render_inspection(province)
		var current := _nation_panel.bodies.Diplomacy.get_node_or_null("ClanDiplomacy") as ClanDiplomacy
		if current != null: current.select_clan(tag)
		else: _nation_panel.show_section("Diplomacy",tag)
		return
	_show_diplomacy_dock(tag)


func _toggle_map_diplomacy() -> void:
	if _map_diplomacy_active():
		_close_diplomacy()
		return
	var tag := _known_clan(selected_province)
	_show_diplomacy_dock(str(state.player_tag) if tag.is_empty() else tag)


func _show_diplomacy_dock(tag: String) -> void:
	if state.get("id","") != "japan_1400": return
	if is_instance_valid(_diplomacy_dock):
		_diplomacy_dock.select_clan(tag)
		return
	_close_battle()
	_close_peace()
	if is_instance_valid(_nation_dialog) and not _nation_dialog.is_queued_for_deletion():
		_flush_nation_finance()
		_nation_dialog.hide()
		_nation_dialog.queue_free()
		_nation_panel = null
		_nation_dialog = null
	_diplomacy_dock = ClanDiplomacy.new()
	map_stage.add_child(_diplomacy_dock)
	world_map.set_meta("diplomacy_inspector",_diplomacy_dock)
	_diplomacy_dock.setup(self,tag,true)
	_quick_bar.get_node("diplomacy").set_pressed_no_signal(true)
	_quick_bar.refresh_hints()
	_sync_sidebar_visibility()
	_layout_map_overlays()


func _close_diplomacy_dock(restore := true) -> void:
	if not is_instance_valid(_diplomacy_dock): return
	_diplomacy_dock.hide()
	_diplomacy_dock.queue_free()
	_diplomacy_dock = null
	world_map.remove_meta("diplomacy_inspector")
	minimap.queue_redraw()
	_quick_bar.get_node("diplomacy").set_pressed_no_signal(false)
	_quick_bar.refresh_hints()
	if restore: _render_inspection(selected_province)


func _diplomacy(tag: String, body: VBoxContainer = null) -> void:
	if state.is_empty() or not state.countries.has(tag): return
	if body == null:
		if is_instance_valid(_diplomacy_dock):
			_diplomacy_dock.select_clan(tag)
			return
		_open_nation_management("Diplomacy", tag)
		return
	if state.id == "japan_1400":
		var diplomacy := ClanDiplomacy.new()
		body.add_child(diplomacy)
		diplomacy.setup(self,tag)
		return
	var picker := OptionButton.new()
	picker.name = "DiplomacyTarget"
	for country: String in state.countries:
		if country == "Neutral": continue
		picker.add_item(str(state.countries[country].get("name", country)))
		picker.set_item_metadata(picker.item_count - 1, country)
		if country == tag: picker.select(picker.item_count - 1)
	picker.item_selected.connect(func(index: int): _after_day(picker, _diplomacy.bind(str(picker.get_item_metadata(index)))))
	body.add_child(picker)
	var details := Native.invoke("diplomacy", {"country": tag})
	_nation_flag(body, tag)
	_label(body, "Army size: " + ("??" if details.get("army_men") == null else str(details.army_men)))
	for category: String in ["allies", "enemies", "rivals", "subjects"]:
		_label(body, category.capitalize())
		var flags := HFlowContainer.new()
		body.add_child(flags)
		for entry: Variant in details.get(category, []):
			_nation_flag(flags, str(entry.get("tag", "")) if entry is Dictionary else str(entry))
	var lord := str(details.get("overlord", ""))
	if not lord.is_empty():
		_label(body, "Personal union senior partner" if state.countries.get(tag,{}).get("subject_kind")=="personal_union" else "Overlord")
		_nation_flag(body, lord)
		var liberty: Dictionary = details.get("liberty_desire", {})
		var desire := _label(body, "Liberty desire: %.1f%%" % liberty.get("value", 0.))
		var lines := PackedStringArray()
		for key: String in liberty.get("breakdown", {}): lines.append("%s: %+.2f" % [key, liberty.breakdown[key]])
		desire.tooltip_text = "\n".join(lines)
	if tag == state.player_tag: return
	var reputation: Dictionary = Native.invoke("diplomacy", {"country": tag})
	_label(body, "Prestige %.1f | Infamy %.1f | Diplomatic standing %+.1f" % [reputation.get("prestige", 0), reputation.get("infamy", 0), reputation.get("diplomatic_standing", 0)])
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
			var agreement: Button = _button(body, treaty[0], func(): _act("treaty", {"country": tag, "action": treaty[1]}))
			agreement.tooltip_text = "Prestige cost: %s. Infamy reduces acceptance." % Native.read_json("res://data/content/world_systems.json").get("diplomacy_costs", {}).get(treaty[1], 0)
		var marriage_state:=Native.invoke("marriage_options",{"country":tag})
		var marriage: Button=_button(body,"Clan Marriage" if map_catalog.get("id","")=="japan_1400" else "Royal Marriage",func(): _act("royal_marriage",{"country":tag}))
		marriage.disabled=not str(marriage_state.get("reason","")).is_empty()
		marriage.tooltip_text=str(marriage_state.get("reason","")) if marriage.disabled else ("35 gold for a marriage between clans. +20 opinion, +3 legitimacy and ten years of ties." if map_catalog.get("id","")=="japan_1400" else "A royal marriage costs 5 base prestige.")
		_button(body, "Offer Vassalage", func(): _act("subject", {"country": tag, "kind": "vassal"}))
		_button(body, "Offer Tributary Status", func(): _act("subject", {"country": tag, "kind": "tributary"}))
		_button(body, "Prepare Declaration of War", func(): _open_declaration(tag))


func _nation_flag(parent: Node, tag: String) -> Button:
	var name := str(state.get("countries", {}).get(tag, {}).get("short_name",state.get("countries", {}).get(tag, {}).get("name",tag)))
	var button := _button(parent, name, func():
		var capital := str(world_map.data.countries.get(tag, {}).get("capital", ""))
		if not capital.is_empty(): world_map.focus_province(capital))
	button.name = "Flag_" + tag
	button.icon = world_map.data.flag(tag)
	button.expand_icon = true
	button.custom_minimum_size = Vector2(button.get_theme_font("font").get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, button.get_theme_font_size("font_size")).x + 64, 36)
	button.add_theme_constant_override("icon_max_width", 32)
	button.tooltip_text = tag + "\nClick: capital\nShift+right-click: diplomacy"
	button.gui_input.connect(func(event: InputEvent):
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT and event.shift_pressed:
			_after_day(button, _diplomacy.bind(tag))
			button.accept_event())
	return button

func _open_declaration(tag: String) -> void:
	var title := "Declare War"
	if state.id == "japan_1400":
		title += "  ·  " + str(state.countries[tag].get("name",tag))
	var body := _dialog(title)
	var panel := WarDeclaration.new()
	body.add_child(panel)
	panel.configure(self, tag)
	PopupLayout.show_body(body)

func _update_war_banners(records: Array) -> void:
	var active := {}
	for record: Dictionary in records:
		var id := str(record.id)
		active[id] = true
		if not _war_banner_buttons.has(id):
			var button := _button(war_banner_bar, "", _open_war_summary.bind(id))
			button.expand_icon = true
			button.custom_minimum_size = Vector2(180, 36)
			button.add_theme_constant_override("icon_max_width", 32)
			button.gui_input.connect(func(event: InputEvent):
				if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
					_after_day(button, _open_peace.bind(str(record.enemy)))
					button.accept_event())
			_war_banner_buttons[id] = button
		var button: Button = _war_banner_buttons[id]
		button.text = "%s  %+.1f%%" % [record.enemy, record.get("score", 0)]
		button.tooltip_text = "Left-click: war summary\nRight-click: negotiate peace"
		if world_map.data != null: button.icon = world_map.data.flag(str(record.enemy))
	for id: String in _war_banner_buttons.keys():
		if not active.has(id):
			_war_banner_buttons[id].queue_free()
			_war_banner_buttons.erase(id)
	war_banner_bar.visible = not records.is_empty()

func _open_war_summary(id: String) -> void:
	var report := Native.invoke("war_report", {"declaration": id})
	if not report.get("ok", false):
		_message(report.get("message", "War unavailable."))
		return
	var body := _dialog("War Summary")
	var panel := WarSummary.new()
	body.add_child(panel)
	panel.configure(self, report)
	PopupLayout.show_body(body)

func _open_peace(target: String) -> void:
	if is_instance_valid(_peace_dialog) and not _peace_dialog.is_queued_for_deletion() and _peace_target==target:
		PopupLayout.show_body(_peace_dialog.get_meta("content"));return
	var result:=Native.invoke("peace_offer",{"country":target})
	if not result.get("ok",false) or target.is_empty():return
	var was_running: bool=_clock_running() or (is_instance_valid(_peace_dialog) and _peace_restore_running)
	_close_battle();_close_diplomacy();_close_peace()
	var body:=_dialog("Peace Terms - "+str(state.countries.get(target,{}).get("name",target)))
	_pause_clock()
	var dialog: AcceptDialog=body.get_meta("dialog")
	_peace_dialog=dialog;_peace_target=target;_peace_restore_running=was_running
	dialog.exclusive=true
	dialog.tree_exited.connect(_resume_after_peace.bind(was_running,_campaign_generation),CONNECT_ONE_SHOT)
	if result.get("unconditional",false):_label(body,"Unconditional surrender")
	var panel:=preload("res://ui/peace_panel.gd").new();panel.name="PeacePanel";body.add_child(panel)
	panel.configure(self,target,result,dialog);PopupLayout.show_body(body)


func _resume_after_peace(was_running: bool, generation: int) -> void:
	if is_instance_valid(_peace_dialog) and not _peace_dialog.is_queued_for_deletion():return
	if was_running and generation == _campaign_generation and is_inside_tree() and state.get("events", []).is_empty() and not state.get("game_over", false):
		_run_clock.call_deferred()

func _open_society(body: VBoxContainer = null) -> void:
	if state.is_empty(): return
	if body == null:
		_open_nation_management("Society")
		return
	var panel := preload("res://ui/society_panel.gd").new()
	body.add_child(panel)
	panel.configure(self, Native.invoke("society"))


func _open_generals() -> void:
	if state.is_empty():
		return
	var previous:=get_node_or_null("GeneralPicker")
	if is_instance_valid(previous):previous.hide();remove_child(previous);previous.queue_free()
	var body := _dialog("Generals")
	body.get_meta("dialog").name="GeneralPicker"
	var recruit := _button(body, "Hire General (10 ruler legitimacy)", func():
		await _act("hire_general")
		_open_generals())
	recruit.icon = _texture("res://Assets/ui/army_actions/general.png")
	recruit.expand_icon = true
	recruit.add_theme_constant_override("icon_max_width",28)
	recruit.custom_minimum_size.y = 42
	_button(body,"Commission ruler as general (5 legitimacy)",func():await _act("ruler_general");_open_generals())
	var summary: Dictionary = Native.invoke("society").get("nation", {})
	var count := 0
	for key in summary.get("leaders", {}):
		var leader: Dictionary = summary.leaders[key]
		if leader.get("owner") != state.player_tag or leader.get("retired", false): continue
		count += 1
		body.add_child(HSeparator.new())
		if leader.has("jp_command"): preload("res://ui/battle_command.gd").add_card(body,leader.jp_command)
		var abilities := PackedStringArray()
		var skills: Variant = leader.get("skills",{})
		if skills is Dictionary:
			for skill: String in skills:
				abilities.append("%s %s" % [skill.capitalize(),str(skills[skill])])
		var person_label := _label(body, "%s | Service until %s" % [leader.get("name",key), preload("res://ui/campaign_date.gd").expires(int(leader.until_day),state) if leader.get("until_day")!=null else "No fixed end"])
		if not abilities.is_empty(): person_label.text += "\n" + "    ·    ".join(abilities)
		person_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		preload("res://ui/character_card.gd").bind_person(person_label,self,str(leader.get("person_id","")))
		var assign := _button(body, "Assign " + leader.get("name", str(key)), func():
			await _act("assign_general", {"leader": key, "army": selected_army})
			_open_generals(), false)
		var wait := int(leader.get("unavailable_days", 0))
		var assigned := str(leader.get("assigned_army", ""))
		var army := _player_army(selected_army)
		var locked := false
		for regiment: Dictionary in army.get("regiments", []): locked = locked or not str(regiment.get("ronin_company", "")).is_empty()
		assign.disabled = wait > 0 or locked or army.is_empty() or (not assigned.is_empty() and assigned != selected_army)
		assign.tooltip_text = "Select one of your armies first." if army.is_empty() else "Ronin commanders cannot be changed." if locked else "Unavailable for %d more days." % wait if wait > 0 else "Already commands another army." if not assigned.is_empty() and assigned != selected_army else "Replacing a commander makes the dismissed general unavailable for 45 days."
	if count == 0:
		_label(body,"No generals in service. Hire one to lead a selected army.").autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	PopupLayout.show_body(body)


func _mandate_places(parent: Node, dialog: AcceptDialog, title: String, sites: Dictionary) -> void:
	var place := MenuButton.new()
	place.text = title + "   ▾"
	place.name = title.replace(" ","")
	place.flat = false
	place.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(place)
	var menu := place.get_popup()
	for key: String in sites:
		var record: Dictionary = sites[key]
		var point := Vector2(record.at[0],record.at[1])
		var id := str(record.get("province",record.get("pid","")))
		if int(world_map.data.visibility.get(id,0)) < 1: continue
		var idx := menu.item_count
		menu.add_item(key)
		menu.set_item_metadata(idx,point)
	menu.max_size = Vector2i(430,440)
	place.disabled = menu.item_count == 0
	menu.index_pressed.connect(func(idx: int):
		var spot: Vector2 = menu.get_item_metadata(idx)
		dialog.queue_free()
		world_map.focus_position(spot,14.))

func _imperial_works(rows: VBoxContainer, dlg: AcceptDialog) -> void:
	var engineering = world_map._ming_heritage.engineering
	for site: Dictionary in engineering.sites.values():
		var id: String = site.province
		var sight := int(world_map.data.visibility.get(id,0))
		if sight<1: continue
		var line := HBoxContainer.new()
		rows.add_child(line)
		var spot := Vector2(site.at[0],site.at[1])
		var jump := _button(line,site.title,func():
			dlg.queue_free()
			if not world_map.borders_only and current_map_mode not in ["Political","Terrain","Ownership (polygons)","Provinces"]:
				_choose_map_mode("Terrain")
			if not world_map.show_locations:
				world_map.set_display_options({"show_locations":true})
			world_map.focus_position(spot,24.))
		jump.name = "Visit_"+str(site.kind)
		jump.alignment = HORIZONTAL_ALIGNMENT_LEFT
		jump.custom_minimum_size.x = 253
		jump.tooltip_text = "Show this site on the map"
		var place: Dictionary = map_catalog.provinces[id]
		var control := "Last known"
		if sight==2:
			var held_by: String = world_map.data.controller(id)
			var country: Dictionary = state.countries.get(held_by,{})
			control = ("Occupied by " if held_by!=world_map.data.owner(id) else "")+str(country.get("short_name",country.get("name",held_by)))
		var location := _label(line,str(place.name)+"   ·   "+control)
		location.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		location.clip_text = true
		location.tooltip_text = location.text
		var note := _label(rows,engineering.description(site))
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		note.add_theme_font_size_override("font_size",16)
		rows.add_child(HSeparator.new())
	if rows.get_child_count()==0: _label(rows,"No imperial works are visible yet.")

func _open_mandate() -> void:
	var mandate: Dictionary = Native.invoke("mandate_status").get("mandate", {})
	if mandate.is_empty():
		_message("The imperial court has fallen. The mandate is vacant.")
		return
	var previous := get_node_or_null("MandateWindow")
	if previous != null:
		remove_child(previous)
		previous.queue_free()
	var dialog := AcceptDialog.new()
	dialog.name = "MandateWindow"
	dialog.title = "Mandate of Heaven"
	dialog.exclusive = false
	dialog.borderless = true
	dialog.unresizable = true
	dialog.wrap_controls = false
	dialog.get_ok_button().hide()
	_theme_dialog(dialog)
	add_child(dialog)
	var panel := preload("res://ui/mandate_court.gd").new()
	dialog.add_child(panel)
	panel.configure(self, mandate)
	panel.present()


func _open_imperial_court(japanese_only: bool = false) -> void:
	if state.get("id", "") != "japan_1400": return
	var member: bool=Native.invoke("imperial_court").get("member",false)
	var mandate_access: bool=not Native.invoke("mandate_status").get("mandate",{}).is_empty()
	if member and mandate_access and not japanese_only:
		var choice: VBoxContainer=_dialog("Governing entities")
		var window: AcceptDialog=choice.get_meta("dialog")
		var imperial: Button=_button(choice,"Imperial Court of Japan",func():window.queue_free();_open_imperial_court(true))
		var mandate: Button=_button(choice,"Mandate of Heaven",func():window.queue_free();_open_mandate())
		for button: Button in [imperial,mandate]:
			button.icon=preload("res://ui/governing_art.gd").icon("imperial" if button==imperial else "mandate")
			button.expand_icon=true;button.add_theme_constant_override("icon_max_width",34)
		PopupLayout.show_body(choice)
		return
	if not member and mandate_access:
		_open_mandate()
		return
	if not member: return
	if not is_instance_valid(_imperial_dialog) or _imperial_dialog.is_queued_for_deletion():
		_imperial_dialog = AcceptDialog.new()
		_imperial_dialog.name = "ImperialCourtWindow"
		_imperial_dialog.title = "Imperial Court"
		_imperial_dialog.exclusive = false
		_imperial_dialog.borderless = true
		_imperial_dialog.unresizable = true
		_imperial_dialog.wrap_controls = false
		_imperial_dialog.get_ok_button().hide()
		_theme_dialog(_imperial_dialog)
		add_child(_imperial_dialog)
		var panel := preload("res://ui/imperial_court.gd").new()
		_imperial_dialog.add_child(panel)
		panel.configure(self)
	_imperial_dialog.get_node("ImperialCourt").present()


func _open_estates(body: VBoxContainer = null) -> void:
	if state.is_empty(): return
	if body == null:
		_open_nation_management("Estates")
		return
	var panel := preload("res://ui/estates_panel.gd").new()
	body.add_child(panel)
	panel.configure(self)


func _open_military(body: VBoxContainer = null) -> void:
	if state.is_empty(): return
	if body == null:
		_open_nation_management("Military")
		return
	var pages:=TabContainer.new();pages.size_flags_vertical=Control.SIZE_EXPAND_FILL;body.add_child(pages)
	var armies_page:=VBoxContainer.new();armies_page.name="Armies";pages.add_child(armies_page)
	var pools := Native.invoke("ronins")
	if pools.get("ronin_available",false):
		var ronins:=preload("res://ui/ronin_panel.gd").new();pages.add_child(ronins);ronins.configure(self)
	if pools.get("mercenary_available",false):
		var mercenaries:=preload("res://ui/ronin_panel.gd").new();pages.add_child(mercenaries);mercenaries.configure(self,"mercenary")
	var supply_page:=preload("res://ui/army_supplies_panel.gd").new();pages.add_child(supply_page);supply_page.configure(self)
	var revolts:=preload("res://ui/revolts_panel.gd").new();pages.add_child(revolts);revolts.configure(self)
	_open_military_overview(armies_page)

func _open_military_overview(body: VBoxContainer) -> void:
	preload("res://ui/field_orders.gd").overview(self,body)


func _merge_sidebar_armies(all_here: bool) -> void:
	var selected := _player_army(selected_army)
	if selected.is_empty():return
	var group: Array=[]
	for army: Dictionary in state.armies:
		if army.owner==state.player_tag and army.province==selected.province and (all_here or str(army.id) in selected_armies):group.append(str(army.id))
	if group.size()<2:
		_message("Select at least two own armies at the same location.");return
	await _act("merge_armies",{"armies":group})
	var survivors: Array=[]
	for army: Dictionary in state.armies:
		if str(army.id) in group:survivors.append(str(army.id))
	if survivors.size()==1:_select_army(survivors[0],false)


func _open_army_commands() -> void:
	var selected := _player_army(selected_army)
	if selected.is_empty():
		_message("Select your own army first.")
		return

	var body := _dialog("Army Commands")
	preload("res://ui/field_orders.gd").orders(self,body,selected)
	PopupLayout.show_body(body)


func _filter_buildings(category:String) -> void:
	_building_category = category
	var own: bool = _province_inspector._last_view.get("province",{}).get("owner","")==state.get("player_tag","")
	_irrigation.visible = own and category in ["all","economy"] and _irrigation._show.visible
	_mine_sites.visible = own and category in ["all","economy"] and _mine_sites._show.visible
	_road_builder.category_visible = category in ["all","admin"]
	_road_builder.sync()
	for child in _building_grid.get_children():
		if child is BuildingButton:
			child.update_availability(_province_inspector.building_preview(child.building), category=="all" or child.category==category)

func _open_editor() -> void:
	if _ironman():_message("The editor is disabled during an Ironman campaign.");return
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


func _open_finance(body: VBoxContainer = null) -> void:
	if state.is_empty():
		return
	if body == null:
		_open_nation_management("Finance")
		return
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false):
		_message(result.get("message", "Could not open Finance."))
		return
	var market: Dictionary = result.market
	var routes := _finance_routes(market)
	var markets := _owned_market_options(market)
	if not market.get("policies", {}).has(_selected_market):
		var capital: String = state.countries[state.player_tag].get("capital", "")
		for hub: Dictionary in markets:
			if market.centres.get(hub.id) == capital:
				_selected_market = hub.id
				break
	_finance_menu = FinanceMenu.new()
	_finance_menu.japanese_combat = map_catalog.get("id", "") == "japan_1400"
	_trade_routes_menu = null
	var finance_tabs:=TabContainer.new();finance_tabs.name="FinanceTabs";body.add_child(finance_tabs)
	_finance_menu.name="Budget";finance_tabs.add_child(_finance_menu)
	_finance_route_tab=preload("res://ui/finance_routes_tab.gd").new();finance_tabs.add_child(_finance_route_tab)
	_finance_route_tab.configure_routes(routes,markets,_selected_market,_merchant_summary())
	_finance_route_tab.routes_requested.connect(func(hub: String,destination: String):_after_day(_finance_route_tab,_open_trade_routes.bind(hub,destination)))
	_finance_route_tab.refresh_requested.connect(func():_queue_economy_refresh(true))
	_finance_menu.setup(result.finance, state.countries[state.player_tag].budget, routes, markets, _selected_market, _merchant_summary())
	var debt := preload("res://ui/debt_panel.gd").new()
	debt.name = "Loans"
	finance_tabs.add_child(debt); debt.configure(self)
	_finance_menu.budget_requested.connect(_set_finance_budget)
	_finance_menu.routes_requested.connect(func(hub: String, destination: String):
		_after_day(_finance_menu, _open_trade_routes.bind(hub, destination)))
	_finance_menu.refresh_requested.connect(func(): _queue_economy_refresh(true))
	_economy_refresh_date = JSON.stringify(state.get("date", {}))


func _market_name(market: Dictionary, id: String) -> String:
	return str(market.get("names", {}).get(id, id.capitalize()))


func _merchant_summary() -> Dictionary:
	return state.get("countries", {}).get(state.get("player_tag", ""), {}).get("agent_summary", {}).get("merchant", {})


func _owned_market_options(market: Dictionary) -> Array[Dictionary]:
	var markets: Array[Dictionary] = []
	for hub: String in market.get("policies", {}):
		markets.append({"id": hub, "name": _market_name(market, hub)})
	markets.sort_custom(func(a: Dictionary, b: Dictionary): return a.name.naturalnocasecmp_to(b.name) < 0)
	return markets


func _finance_routes(market: Dictionary) -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for id: String in market.get("forecast", {}).get("routes", {}):
		var row: Dictionary = market.forecast.routes[id].duplicate(true)
		var allocation: float = market.get("policies", {}).get(str(row.source), {}).get("shares", {}).get(str(row.target), 0.0)
		if not row.get("active", false) and not row.get("merchant_limited", false) and allocation <= 0.0: continue
		row["id"] = id
		row["name"] = "%s → %s" % [_market_name(market, str(row.source)), _market_name(market, str(row.target))]
		row["export"] = row.get("accepted", 0.0)
		rows.append(row)
	return rows


func _trade_destinations(market: Dictionary, hub: String) -> Array[Dictionary]:
	var destinations: Array[Dictionary] = []
	var shares: Dictionary = market.get("policies", {}).get(hub, {}).get("shares", {})
	var forecast: Dictionary = market.get("forecast", {}).get("routes", {})
	var candidates: Dictionary = market.get("candidates", {})
	for target: String in market.get("centres", {}):
		if target == hub:
			continue
		var key := "%s>%s" % [hub, target]
		var actual: Dictionary = forecast.get(key, {})
		# Explicit route networks may permit only some centre pairs.
		if not candidates.has(key) and actual.is_empty() and float(shares.get(target, 0.0)) <= 0.0: continue
		var row: Dictionary = candidates.get(key, {}).duplicate(true)
		row["id"] = target
		row["name"] = _market_name(market, target)
		row["share"] = shares.get(target, 0.0)
		row["candidate_available"] = candidates.has(key)
		row["active"] = actual.get("active", false)
		row["merchant_limited"] = actual.get("merchant_limited", false)
		row["current_player_profit"] = actual.get("player_profit", 0.0)
		destinations.append(row)
	return destinations


func _trade_context(market: Dictionary, hub: String) -> Dictionary:
	var context := {"source": hub, "markets": _owned_market_options(market), "merchant": _merchant_summary()}
	if state.get("id", "") == "japan_1400" and context.markets.is_empty():
		context.observed = _finance_routes(market)
	return context


func _agent_pressed(role: String) -> void:
	if not state.is_empty(): _open_agents(role)


func _open_trade_routes(hub: String, destination: String = "", direct := false) -> void:
	_flush_nation_finance()
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false):
		_message(result.get("message", "Could not open Trade Routes."))
		return
	var market: Dictionary = result.market
	var policies: Dictionary = market.get("policies", {})
	if direct:
		hub = _selected_market if policies.has(_selected_market) else ""
		if hub.is_empty():
			var capital: String = state.countries[state.player_tag].get("capital", "")
			for option: Dictionary in _owned_market_options(market):
				if hub.is_empty(): hub = option.id
				if market.centres.get(option.id) == capital:
					hub = option.id
					break
	elif not policies.has(hub):
		_message("Only the market centre owner controls its routes.")
		return
	_direct_trade = direct
	_selected_market = hub
	var market_name := _market_name(market, hub) if not hub.is_empty() else "No market centre"
	_trade_routes_menu = TradeRoutesMenu.new()
	_finance_menu = null
	_show_economy_page(_trade_routes_menu, "Trade Routes")
	_trade_routes_menu.setup(market_name, _trade_destinations(market, hub), bool(policies.get(hub, {}).get("manual", false)), _trade_context(market, hub))
	_trade_routes_menu.focus_destination(destination)
	_trade_routes_menu.manual_requested.connect(func(shares: Dictionary):
		_after_day(_trade_routes_menu, _set_trade_routes.bind(_selected_market, true, shares)))
	_trade_routes_menu.automatic_requested.connect(func():
		_after_day(_trade_routes_menu, _set_trade_routes.bind(_selected_market, false, {})))
	_trade_routes_menu.source_requested.connect(func(source: String):
		_after_day(_trade_routes_menu, _change_trade_source.bind(source)))
	_trade_routes_menu.refresh_requested.connect(func(): _queue_economy_refresh(true))
	_economy_refresh_date = JSON.stringify(state.get("date", {}))


func _change_trade_source(hub: String) -> void:
	if not is_instance_valid(_trade_routes_menu): return
	if hub == _selected_market:
		_queue_economy_refresh(true)
		return
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false) or not result.market.get("policies", {}).has(hub):
		_trade_routes_menu.show_result("Only the source market centre's legal owner controls its routes.", false)
		_queue_economy_refresh(true)
		return
	_selected_market = hub
	_trade_routes_menu.setup(_market_name(result.market, hub), _trade_destinations(result.market, hub), result.market.policies[hub].manual, _trade_context(result.market, hub))


func _set_finance_budget(kind: String, value: int) -> void:
	var generation := _campaign_generation
	while _advancing and not _quitting:
		await day_advanced
	if _quitting or generation != _campaign_generation:
		return
	_act("budget", {"kind": kind, "value": value})
	if is_instance_valid(_finance_menu):
		var result := Native.invoke("finance", {"compact": true})
		if result.get("ok", false):
			_finance_menu.update_totals(result.finance)


func _set_trade_routes(hub: String, manual: bool, shares: Dictionary) -> void:
	if not is_instance_valid(_trade_routes_menu): return
	var response := Native.invoke("trade_policy", {"market": hub, "manual": manual, "shares": shares})
	var message: String = response.get("message", "Could not update trade routes.")
	var success: bool = response.get("ok", false)
	_message(message)
	if success:
		_trade_routes_menu.accept_policy()
		_render_state(Native.invoke("snapshot", {"prime_map": true}))
		var result := Native.invoke("finance", {"compact": true})
		if result.get("ok", false) and result.market.get("policies", {}).has(hub):
			_trade_routes_menu.refresh_market(_trade_destinations(result.market, hub), result.market.policies[hub].manual, _trade_context(result.market, hub))
			_economy_refresh_date = JSON.stringify(state.get("date", {}))
	_trade_routes_menu.show_result(message, success)


func _queue_economy_refresh(force: bool = false) -> void:
	var has_trade := is_instance_valid(_trade_routes_menu) and not _trade_routes_menu.is_queued_for_deletion()
	var has_finance := is_instance_valid(_finance_menu) and not _finance_menu.is_queued_for_deletion() and (_finance_menu.is_visible_in_tree() or (is_instance_valid(_finance_route_tab) and _finance_route_tab.is_visible_in_tree()))
	if not has_trade and not has_finance: return
	var date_key := JSON.stringify(state.get("date", {}))
	if _economy_refresh_queued or (not force and date_key == _economy_refresh_date): return
	_economy_refresh_queued = true
	_refresh_economy_context.call_deferred(_campaign_generation)


func _refresh_economy_context(generation: int) -> void:
	while _advancing and not _quitting: await day_advanced
	_economy_refresh_queued = false
	if _quitting or generation != _campaign_generation: return
	var has_trade := is_instance_valid(_trade_routes_menu) and not _trade_routes_menu.is_queued_for_deletion()
	var has_finance := is_instance_valid(_finance_menu) and not _finance_menu.is_queued_for_deletion() and (_finance_menu.is_visible_in_tree() or (is_instance_valid(_finance_route_tab) and _finance_route_tab.is_visible_in_tree()))
	if not has_trade and not has_finance: return
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false):
		if has_trade: _trade_routes_menu.show_result(str(result.get("message", "Could not refresh forecasts.")), false)
		return
	_economy_refresh_date = JSON.stringify(state.get("date", {}))
	var market: Dictionary = result.market
	if has_finance:
		_finance_menu.update_totals(result.finance)
		_finance_menu.update_routes(_finance_routes(market), _owned_market_options(market), _merchant_summary())
		if is_instance_valid(_finance_route_tab):_finance_route_tab.update_routes(_finance_routes(market),_owned_market_options(market),_merchant_summary())
	if has_trade:
		if not market.get("policies", {}).has(_selected_market):
			var owned := _owned_market_options(market)
			if not owned.is_empty():
				_change_trade_source(str(owned.front().id))
				return
		_trade_routes_menu.refresh_market(_trade_destinations(market, _selected_market) if market.get("policies", {}).has(_selected_market) else [], bool(market.get("policies", {}).get(_selected_market, {}).get("manual", false)), _trade_context(market, _selected_market))


func _show_economy_page(page: Control, heading: String) -> void:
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
	_economy_window.display_page(page, heading)


func _dismiss_economy_page() -> void:
	if is_instance_valid(_trade_routes_menu):
		var direct := _direct_trade
		_close_economy_window()
		if is_instance_valid(_nation_panel): _nation_panel.invalidate("Finance")
		if not direct: _open_finance()
		return
	if is_instance_valid(_finance_menu):
		_finance_menu.flush_pending_budget_changes()
	_close_economy_window()
	if is_instance_valid(_nation_dialog):
		_nation_dialog.hide()
		_nation_dialog.queue_free()


func _close_economy_window() -> void:
	_direct_trade = false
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


func _open_technology(body: VBoxContainer = null) -> void:
	if state.is_empty():
		return
	if body == null:
		_open_nation_management("Technology")
		return
	if map_catalog.get("id","") == "japan_1400":
		var japan_tree := preload("res://ui/japan_technology.gd").new()
		body.add_child(japan_tree)
		japan_tree.configure(self)
		return
	var tree:=preload("res://ui/technology_tree.gd").new();body.add_child(tree);tree.configure(self)


func _file_dialog(write: bool) -> void:
	if write and _ironman():
		var err := _files.autosave(Native.invoke_raw("save"))
		_message("Ironman saved." if err==OK else "Ironman save failed.")
		return
	if write and state.is_empty():
		return
	_pause_clock()
	var dialog := FileDialog.new()
	_theme_dialog(dialog)
	dialog.display_mode = FileDialog.DISPLAY_LIST
	dialog.get_ok_button().custom_minimum_size = Vector2(124,36)
	dialog.get_cancel_button().custom_minimum_size = Vector2(124,36)
	if dark_theme: dialog.get_ok_button().theme_type_variation = "EconomyGoldButton"
	dialog.title = "Save Campaign" if write else "Load Campaign"
	dialog.file_mode = FileDialog.FILE_MODE_SAVE_FILE if write else FileDialog.FILE_MODE_OPEN_FILE
	dialog.access = FileDialog.ACCESS_FILESYSTEM
	var home: String = _files.directory()
	if not home.is_empty(): dialog.current_dir = home
	if write: dialog.current_file = "%s-%04d-%02d-%02d.wcport" % [state.player_tag, state.date.year, state.date.month, state.date.day]
	dialog.filters = PackedStringArray(["*.wcport ; Campaigns"])
	add_child(dialog)
	dialog.file_selected.connect(func(path: String):
		if write:
			var destination := path if path.get_extension().to_lower()=="wcport" else path+".wcport"
			var err := _files.write(destination,Native.invoke_raw("save"))
			_message("Campaign saved." if err==OK else "Could not save campaign. "+error_string(err))
		else:
			_load_saved(path)
		dialog.queue_free())
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered_clamped(Vector2i(940, 540),0.94)


func _load_saved(path: String) -> void:
	var save := Native.read_json(path)
	if not save.get("state") is Dictionary:
		_message("This file is missing or is not a campaign save.")
		return
	var map_id: String = str(save.state.get("id",""))
	var configured_path: String = save.get("state", {}).get("map_path", "")
	for entry in scenarios:
		if entry.id != map_id or not entry.ready:
			continue
		# Preserve the original boundaries, economy and ownership of campaigns
		# created before extra regions were added. Never change the menu entry.
		if entry.has("legacy_map") and (configured_path == entry.legacy_map or (configured_path.is_empty() and not save.state.has("region_modules"))):
			entry = entry.duplicate()
			entry.map = entry.legacy_map
		elif entry.has("ming_map") and configured_path in ["",entry.map,entry.ming_map] and save.state.get("region_modules",[]).size() == 3:
			entry = entry.duplicate()
			entry.map = entry.ming_map
			configured_path = entry.map
		elif entry.has("korea_map") and configured_path in ["",entry.map,entry.korea_map] and save.state.get("region_modules",[]).size() == 2:
			entry = entry.duplicate()
			entry.map = entry.korea_map
			configured_path = entry.map
		elif entry.has("ryukyu_map") and configured_path in ["",entry.map,entry.ryukyu_map,entry.get("korea_map","")]:
			var packs: Array = save.state.get("region_modules",[])
			if packs.size() == 1 and packs[0].get("id","") == "ryukyu":
				entry = entry.duplicate()
				entry.map = entry.ryukyu_map
				configured_path = entry.map
		if not configured_path.is_empty() and not configured_path.contains("..") and configured_path != entry.map:
			var config := Native.read_json(configured_path)
			var configuration: Dictionary = config.get("configuration", {})
			if config.get("id", "") != map_id or configuration.get("schema", 0) != 1 or \
					ProjectSettings.localize_path(str(configuration.get("polygons_path", ""))) != ProjectSettings.localize_path(str(entry.polygons)):
				_message("Saved map configuration is missing or differs from the original geometry.")
				return
			entry = entry.duplicate()
			entry.map = configured_path
		# Only the native loader needs the full save now. Pass the original
		# text to preserve integer precision and drop the parsed inspection copy.
		save.clear()
		var candidate := _read_campaign_map(entry)
		if candidate == null: return
		var payload := rule_data.duplicate()
		payload.map_json = FileAccess.get_file_as_string(entry.map)
		payload.save_json = FileAccess.get_file_as_string(path)
		if entry.id == "japan_1400":
			payload.japan_events_json = FileAccess.get_file_as_string(JP_EVENTS_PATH)
			payload.frontier_events_json = FileAccess.get_file_as_string("res://data/events/frontier_events.json")
		payload.prime_map = true
		var result := Native.invoke("load", payload)
		payload.clear()
		if result.get("ok", false):
			if _open_map(entry, result, candidate): _files.remember(path)
		else:
			_message(result.get("message", "Campaign file could not be loaded."))
		return
	_message("Campaign map is unavailable.")


# The project normally uses a 1400-wide expandable canvas. An embedded
# window may override it with physical pixels and clip both sides of the HUD.
# Keep the real window size and let Godot scale input and text together.
func _fit_campaign_canvas() -> void:
	if not is_inside_tree() or state.is_empty() or not campaign_interface.visible: return
	if size.x >= 1400 and size.y >= 790: return
	var win := get_window()
	if win.content_scale_mode != Window.CONTENT_SCALE_MODE_CANVAS_ITEMS: return
	var minimum := Vector2i(1400,820)
	if win.content_scale_size.x < 1400 or win.content_scale_size.y < 790:
		win.content_scale_size = minimum

func _layout_map_overlays() -> void:
	if not is_instance_valid(minimap) or not is_instance_valid(sidebar): return
	var width := minf(426.0, map_stage.size.x * .45)
	var mini_height := clampf(map_stage.size.y * .24, 110.0, 190.0)
	# Keep the political raster at its original scale, without the wide
	# empty wings that used to cover the south-east corner of the board.
	var mini_width := width
	if map_catalog.get("id", "") == "japan_1400" and world_map.data != null:
		mini_width = minf(width, ceilf((mini_height - 12) * world_map.data.world_rect.size.aspect()) + 12)
	mini_width = minf(map_stage.size.x-64,mini_width*1.5)
	minimap.position = Vector2(map_stage.size.x - mini_width - 6, map_stage.size.y - mini_height - 6)
	minimap.size = Vector2(mini_width, mini_height)
	sidebar.position = Vector2(map_stage.size.x - width - 6, 6)
	sidebar.size = Vector2(width, maxf(0, minimap.position.y - 12))
	if is_instance_valid(_army_sidebar):_army_sidebar.position=sidebar.position;_army_sidebar.size=sidebar.size
	if is_instance_valid(_diplomacy_dock):
		var panel_width := clampf(map_stage.size.x * 0.38, 464.0, 558.0)
		_diplomacy_dock.position = Vector2(map_stage.size.x - panel_width - 6, 6)
		_diplomacy_dock.size = Vector2(panel_width,sidebar.size.y)

func _sync_sidebar_visibility() -> void:
	if is_instance_valid(minimap): minimap.queue_redraw()
	if is_instance_valid(_diplomacy_dock):
		sidebar.hide()
		_army_sidebar.hide()
		return
	if is_instance_valid(sidebar):
		sidebar.visible = not state.is_empty() and _selection_kind=="province" and not selected_province.is_empty()
	if is_instance_valid(_army_sidebar):_army_sidebar.visible=not state.is_empty() and _selection_kind=="army" and not selected_army.is_empty()

func _clear_selection() -> void:
	_close_diplomacy_dock(false)
	selected_army = ""
	selected_armies.clear()
	selected_province = ""
	world_map.set_selected_province("")
	_province_inspector.clear_details()
	_update_project_actions()
	_update_army_selection()
	_sync_sidebar_visibility()

func _open_battle(id: String) -> void:
	var response:=Native.invoke("battle_report",{"province":id})
	if not response.get("ok",false) or response.get("battle",{}).get("status")!="active":return
	if is_instance_valid(_battle_dialog) and not _battle_dialog.is_queued_for_deletion() and _battle_province==id:
		PopupLayout.show_body(_battle_dialog.get_meta("content"));return
	_close_battle();_close_peace();_close_diplomacy()
	var body:=_dialog("Battle - "+str(map_catalog.provinces.get(id,{}).get("name",id)))
	_battle_dialog=body.get_meta("dialog");_battle_province=id
	body.custom_minimum_size.x=clampf(get_window().get_visible_rect().size.x-90.0,960,1140) if map_catalog.get("id","")=="japan_1400" else 1000
	var panel:=preload("res://ui/battle_panel.gd").new();panel.name="BattlePanel";body.add_child(panel)
	panel.configure(self,id,response);PopupLayout.show_body(body)

func _close_battle() -> void:
	if is_instance_valid(_battle_dialog):_battle_dialog.hide();_battle_dialog.queue_free()
	_battle_dialog=null;_battle_province=""

func _close_peace() -> void:
	if is_instance_valid(_peace_dialog):_peace_dialog.hide();_peace_dialog.queue_free()
	_peace_dialog=null;_peace_target=""

func _close_diplomacy(target: String="") -> void:
	if is_instance_valid(_diplomacy_dock) and (target.is_empty() or target==_diplomacy_dock.target):
		_close_diplomacy_dock()
	if not is_instance_valid(_nation_dialog) or not is_instance_valid(_nation_panel):return
	if _nation_panel.current_tab!=NationManagement.SECTIONS.find("Diplomacy"):return
	if not target.is_empty() and _nation_panel.target!=target:return
	_nation_dialog.hide();_nation_dialog.queue_free();_nation_dialog=null;_nation_panel=null;_diplomacy_was_at_war=false

func _peace_completed(target: String) -> void:
	_close_diplomacy(target)
	if _peace_target==target:_close_peace()
	_sync_context_windows()

func _at_war_with(target: String) -> bool:
	if target == state.get("player_tag", ""):
		return false
	for war: Dictionary in state.get("military",{}).get("wars",[]):
		if target in [str(war.get("a","")),str(war.get("b",""))]:return true
	return false

func _sync_context_windows() -> void:
	if is_instance_valid(_siege_dialog) and not _siege_dialog.is_queued_for_deletion():
		var siege_panel: Node=_siege_dialog.find_child("SiegePanel",true,false)
		if siege_panel!=null:siege_panel.refresh()
	if is_instance_valid(_diplomacy_dock): _diplomacy_dock.refresh()
	if is_instance_valid(_peace_dialog) and not _peace_dialog.is_queued_for_deletion() and not _at_war_with(_peace_target):_close_peace()
	if is_instance_valid(_battle_dialog) and not _battle_dialog.is_queued_for_deletion():
		var panel: Node=_battle_dialog.find_child("BattlePanel",true,false)
		if panel!=null:panel._refresh()
	if is_instance_valid(_nation_dialog) and is_instance_valid(_nation_panel) and _nation_panel.current_tab==NationManagement.SECTIONS.find("Diplomacy"):
		var at_war: bool=_at_war_with(_nation_panel.target)
		if _diplomacy_was_at_war and not at_war:_close_diplomacy(_nation_panel.target)
		else:
			_diplomacy_was_at_war=at_war
			var relations: Node = _nation_panel.bodies.Diplomacy.get_node_or_null("ClanDiplomacy")
			if is_instance_valid(relations) and relations.is_visible_in_tree(): relations.refresh()

func _select_army_box(ids: Array[String], additive: bool) -> void:
	if not additive: selected_armies.clear()
	for id: String in ids:
		if not _player_army(id).is_empty() and not id in selected_armies: selected_armies.append(id)
	selected_army = selected_armies.front() if not selected_armies.is_empty() else ""
	if not selected_army.is_empty(): _select_province(_player_army(selected_army).province, false)
	_update_army_selection()
	if selected_army.is_empty(): _sync_sidebar_visibility()

func _sidebar_close(body: Control) -> HBoxContainer:
	var row:=HBoxContainer.new();body.add_child(row)
	var gap:=Control.new();gap.size_flags_horizontal=Control.SIZE_EXPAND_FILL;row.add_child(gap)
	var button:=Button.new();button.name="CloseSelection";button.text="X";button.tooltip_text="Close selection";button.custom_minimum_size=Vector2(28,28);row.add_child(button);button.pressed.connect(_clear_selection)
	for state_name: String in ["normal","hover","pressed"]:
		var style:=StyleBoxFlat.new();style.bg_color=Color("#756b59") if state_name=="normal" else Color("#99866a");style.border_color=Color("#d9c8a9");style.set_border_width_all(1);style.set_corner_radius_all(14);button.add_theme_stylebox_override(state_name,style)
	button.add_theme_color_override("font_color",Color.WHITE)
	return row

func _mount_sidebar_close(button: Button, panel: Control) -> void:
	var overlay := Control.new()
	overlay.name = "CornerControls"
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(overlay)
	button.reparent(overlay)
	button.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	button.offset_left = -32
	button.offset_right = -4
	button.offset_top = 4
	button.offset_bottom = 32

func _choose_claim_advisor() -> void:
	if selected_province.is_empty():return
	var target:=selected_province
	var data:=Native.invoke("actors")
	var title := "Choose claim advisor"
	if state.id == "japan_1400": title += "  ·  " + str(map_catalog.provinces[target].get("name",target))
	var body:=_dialog(title)
	var free_subjects := -float(state.countries[state.player_tag].get("values",{}).get("authority",0))
	var unadvised := "Permanent claim" if free_subjects >= 4 else "Standard claim (5 years)" if free_subjects >= 3 else "Weak claim (1 year)"
	_label(body,"Without advisor: " + unadvised + ". One free Adventurer is reserved for 90 days. Free Subjects tiers 3 and 4 improve unadvised claims. Higher DIP improves advised claims.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	_button(body,"Without advisor - " + unadvised,func():body.get_meta("dialog").queue_free();_act("project",{"province":target,"kind":"claim","advisor":""}))
	for id: String in data.get("employed",[]):
		var p: Dictionary=data.persons.get(id,{})
		var dip:=int(p.get("skills",{}).get("diplomatic",0))
		var quality: String="Permanent claim" if dip>=4 else "Standard (5 years)" if dip>=2 else "Weak (1 year)"
		var button: Button=_button(body,"%s | DIP %d | %s" % [p.get("name",id),dip,quality],func():body.get_meta("dialog").queue_free();_act("project",{"province":target,"kind":"claim","advisor":id}))
		button.disabled=not str(p.get("advisor_task","")).is_empty()
		button.tooltip_text="90 days and one free Adventurer. Busy advisors cannot take another assignment."
	PopupLayout.show_body(body)

func _open_agents(role: String) -> void:
	var body := _dialog(_agent_role_name(role) + " assignments")
	var panel := preload("res://ui/agent_assignments.gd").new()
	body.add_child(panel)
	panel.configure(self, role, body.get_meta("dialog"))
	PopupLayout.show_body(body)


func _agent_role_name(role: String, country := "") -> String:
	if role != "adventurer": return role.capitalize()
	var tag := country if not country.is_empty() else str(state.get("player_tag", ""))
	var capital := str(state.get("countries", {}).get(tag, {}).get("capital", ""))
	var region := str(map_catalog.get("provinces", {}).get(capital, {}).get("region", ""))
	return "Ninja" if region in ["Hokkaido", "Tohoku", "Kanto", "Chubu", "Kansai", "Chugoku", "Shikoku", "Kyushu and islands", "Japan"] else "Adventurer"

func _open_siege(id: String) -> void:
	var response:=Native.invoke("siege_report",{"province":id})
	if not response.get("ok",false):return
	if is_instance_valid(_siege_dialog):_siege_dialog.hide();_siege_dialog.queue_free()
	var body:=_dialog("Siege - "+str(map_catalog.provinces.get(id,{}).get("name",id)))
	_siege_dialog=body.get_meta("dialog")
	body.custom_minimum_size.x=520
	var panel:=preload("res://ui/siege_panel.gd").new();panel.name="SiegePanel";body.add_child(panel)
	panel.configure(self,id,_siege_dialog,response);PopupLayout.show_body(body)

func _ironman() -> bool:
	return bool(state.get("campaign_options",{}).get("ironman",false))
