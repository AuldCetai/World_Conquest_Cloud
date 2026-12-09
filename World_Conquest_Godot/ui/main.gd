extends Control

signal day_advanced

const Native = preload("res://ui/native_campaign.gd")
const WorldMap = preload("res://map/WorldMap.tscn")
const WorldMapPreload = preload("res://map/world_map_preload.gd")
const EconomyWindow = preload("res://ui/economy_window.gd")
const FinanceMenu = preload("res://ui/finance_menu.gd")
const TradeRoutesMenu = preload("res://ui/trade_routes_menu.gd")
const SpeedControl = preload("res://ui/speed_control.gd")
const CampaignStyle = preload("res://ui/campaign_style.gd")
const ProvinceInspector = preload("res://ui/province_inspector.gd")
const PopupLayout = preload("res://ui/popup_layout.gd")
const WarDeclaration = preload("res://ui/war_declaration.gd")
const WarSummary = preload("res://ui/war_summary.gd")
const Keybindings = preload("res://ui/keybindings.gd")
const NationManagement = preload("res://ui/nation_management.gd")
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
var selected_armies: Array[String] = []
var dark_theme := true
var world_map
var timer: Timer
var campaign_interface: VBoxContainer
var toolbar: HBoxContainer
var _game_actions: PopupMenu
var _map_actions: PopupMenu
var mapmode_menu: OptionButton
var war_banner_bar: HFlowContainer
var _war_banner_buttons: Dictionary = {}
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
var recruitment_text: Label
var army_menu: OptionButton
var _army_order_buttons: Array[Button] = []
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
var _difficulty := "Normal"
var _binding_action := ""
var _binding_button: Button
var _bindings_dialog: AcceptDialog
var _nation_dialog: AcceptDialog
var _nation_panel: NationManagement
var _logs_dialog: AcceptDialog
var _world_preload: WorldMapPreload


func _ready() -> void:
	Keybindings.install()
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
		for entry: Dictionary in scenarios:
			if entry.id == "world_1400" and entry.ready:
				_world_preload = WorldMapPreload.new()
				add_child(_world_preload)
				_world_preload.start(entry.map, entry.polygons)
				break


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
	if is_instance_valid(_province_inspector): _province_inspector.compact_tabs()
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
	t.set_color("font_color", "TooltipLabel", Color.WHITE)
	t.set_stylebox("panel", "TooltipPanel", _style("#17212b", "#b4b1a8", 8))
	return t

func _theme_dialog(dialog: AcceptDialog) -> void:
	dialog.theme = CampaignStyle.dialog_theme(null if dark_theme else theme)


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
	_game_actions = _action_menu(["New Campaign", "Save Campaign", "Load Campaign", "Map Editor", "Logs", "Advance One Day", "Interface Theme", "Keybindings", "Developer Options", "Exit"],
		[_show_setup, func(): _file_dialog(true), func(): _file_dialog(false), _open_editor, _open_logs, func(): advance(1), _change_theme, _open_keybindings, _open_developer, func(): get_tree().quit()])
	var mode_names := ["Political", "Ownership (polygons)", "Terrain", "Terrain type", "Trade goods", "Areas", "Regions",
		"Markets", "Local Culture", "Primary Culture", "Religion", "Development", "Infrastructure", "Claims", "Unrest",
		"Relations", "Army strength", "Economy"]
	var mode_actions: Array = []
	mapmode_menu = OptionButton.new()
	mapmode_menu.name = "MapmodeSelector"
	mapmode_menu.custom_minimum_size = Vector2(220, 32)
	mapmode_menu.tooltip_text = "Map mode"
	mapmode_menu.item_selected.connect(func(index: int): _after_day(mapmode_menu, _choose_map_mode.bind(mapmode_menu.get_item_text(index))))
	for mode in mode_names:
		mapmode_menu.add_item(mode)
		mode_actions.append(func(): _choose_map_mode(mode))
	mode_names.append_array(["Reset View", "Country Names"])
	mode_actions.append_array([world_fit, func(): _toggle_labels("country_names")])
	_map_actions = _action_menu(mode_names, mode_actions)
	var filler := Control.new()
	filler.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	toolbar.add_child(filler)
	date_label = _label(toolbar, "1 Jan 1400")
	date_label.add_theme_font_size_override("font_size", 19)
	date_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	var menu_button := _button(toolbar, "Menu", func(): _open_action_menu(_game_actions), false)
	menu_button.name = "GameMenuButton"
	menu_button.tooltip_text = "Game menu (" + Keybindings.caption("menu") + ")"
	menu_button.custom_minimum_size = Vector2(90, 40)
	var panel := _hud_frame("strip")
	root.add_child(panel)
	var strip := HBoxContainer.new()
	strip.add_theme_constant_override("separation", 14)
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
	var map_column := VBoxContainer.new()
	map_frame.add_child(map_column)
	world_map = WorldMap.instantiate()
	world_map.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	world_map.size_flags_vertical = Control.SIZE_EXPAND_FILL
	map_column.add_child(world_map)
	war_banner_bar = HFlowContainer.new()
	war_banner_bar.name = "WarBanners"
	map_column.add_child(war_banner_bar)
	war_banner_bar.hide()
	_connect_world_map()
	var sidebar := VBoxContainer.new()
	sidebar.custom_minimum_size.x = 426
	columns.add_child(sidebar)
	var tabs := TabContainer.new()
	_campaign_tabs = tabs
	tabs.name = "CampaignInspectorTabs"
	tabs.tabs_visible = false
	tabs.theme = CampaignStyle.parchment_theme()
	tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sidebar.add_child(tabs)
	var location := VBoxContainer.new()
	location.name = "Location Details"
	tabs.add_child(location)
	_province_inspector = ProvinceInspector.new()
	_province_inspector.name = "ProvinceInspector"
	_province_inspector.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_province_inspector.nation_focus.connect(func(tag: String):
		var capital := str(world_map.data.countries.get(tag, {}).get("capital", ""))
		if not capital.is_empty(): world_map.focus_province(capital))
	_province_inspector.nation_diplomacy.connect(func(tag: String): _after_day(_province_inspector, _diplomacy.bind(tag)))
	location.add_child(_province_inspector)
	var building_page := _province_inspector.page_body("Buildings")
	var goods_page := _province_inspector.page_body("Goods")
	var focus := HBoxContainer.new()
	focus.name = "DevelopmentFocus"
	goods_page.add_child(focus)
	for kind in ["Agriculture", "Commerce", "Infrastructure"]:
		_button(focus, kind, func(): _act("focus", {"province": selected_province, "focus": kind}), false).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_label(building_page, "Click to build; right-click to remove")
	var buildings := GridContainer.new()
	buildings.name = "BuildingIcons"
	buildings.columns = 4
	building_page.add_child(buildings)
	var durations := Native.read_json("res://data/content/construction.json")
	var building_catalog: Dictionary = Native.read_json("res://data/content/trade_type_1.json").get("buildings", {})
	var icons := {"Farm": "food", "Mine": "iron", "Market": "gold", "Fort": "weapons", "Smithy": "tools", "Weavery": "cloth",
		"Paper Mill": "paper", "Porcelain Kiln": "porcelain", "Luxury Weavery": "fine_cloth", "Glassworks": "glass", "Jeweler": "jewelry", "Armory": "weapons", "Wineyard": "wine"}
	for kind: String in building_catalog:
		var definition: Dictionary = building_catalog[kind]
		var button := _button(buildings, "", func(): _act("build", {"province": selected_province, "building": kind}), false)
		button.custom_minimum_size = Vector2(94, 32)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var path := "res://assets/ui/buildings/" + str(icons.get(kind, "")) + ".png"
		if not ResourceLoader.exists(path): path = "res://assets/ui/goods/" + str(icons.get(kind, "")) + ".png"
		button.icon = _texture(path)
		button.text = kind if button.icon == null else ""
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width", 24)
		button.tooltip_text = "%s - %d gold - %d days\nRight-click to remove a level" % [kind, definition.get("cost", 0), durations.get("buildings", {}).get(kind, 30)]
		button.gui_input.connect(func(event: InputEvent):
			if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
				_act("remove_building", {"province": selected_province, "building": kind})
				button.accept_event())
	while buildings.get_child_count() < 20:
		var slot := Button.new()
		slot.disabled = true
		slot.custom_minimum_size = Vector2(94, 32)
		buildings.add_child(slot)

	var province_actions := HBoxContainer.new()
	_province_inspector.page_body("Details").add_child(province_actions)
	_button(province_actions, "Fabricate Claim", func(): _act("project", {"province": selected_province, "kind": "claim"}), false)
	_button(province_actions, "Core Province", func(): _act("project", {"province": selected_province, "kind": "core"}), false)
	var military := _province_inspector.page_body("Recruitment")
	recruitment_text = _label(military)
	recruitment_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for kind in ["Infantry", "Cavalry", "Artillery"]:
		_button(military, "Recruit " + kind, func(): _act("recruit", {"unit": kind, "province": selected_province}), false)
	_button(military, "Cancel Recruitment", func(): _act("cancel_recruit"))
	military.add_child(HSeparator.new())
	army_menu = OptionButton.new()
	army_menu.item_selected.connect(func(i: int): _select_army(str(army_menu.get_item_metadata(i))))
	military.add_child(army_menu)
	_button(military, "Select all armies in this province", _select_local_armies, false)
	_army_order_buttons.append(_button(military, "Replenish", func(): _act("replenish", {"army": selected_army}), false))
	_army_order_buttons.append(_button(military, "Retreat", func(): _act("retreat", {"army": selected_army}), false))
	var stop := _button(military, "Stop Movement", _stop_selected_armies, false)
	stop.name = "StopMovement"
	stop.tooltip_text = "Stop movement (" + Keybindings.caption("stop") + ")"
	_army_order_buttons.append(stop)
	_button(military, "Generals", _open_generals)
	_army_order_buttons.append(_button(military, "Army Commands", _open_army_commands))
	for button: Button in _army_order_buttons: button.disabled = true
	var status_bar := _hud_frame("status")
	root.add_child(status_bar)
	var status_row := HBoxContainer.new()
	status_row.name = "BottomBar"
	status_row.custom_minimum_size.y = 24
	status_bar.add_child(status_row)
	status_row.add_child(mapmode_menu)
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
	var value := not bool(world_map.get(key))
	world_map.set_display_options({key: value})


func _choose_map_mode(mode: String) -> void:
	current_map_mode = mode
	for index in range(mapmode_menu.item_count):
		if mapmode_menu.get_item_text(index) == mode:
			mapmode_menu.select(index)
			break
	var values: Dictionary = {}
	if not state.is_empty() and mode in NATIVE_MAP_MODES:
		values = Native.invoke("map_layer", {"mode": mode}).get("colors", {})
	world_map.set_map_mode(mode, values)


func world_fit() -> void:
	world_map.fit_map()


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if not _binding_action.is_empty() and is_instance_valid(_bindings_dialog) and _bindings_dialog.visible:
		get_viewport().set_input_as_handled()
		if event.keycode == KEY_ESCAPE:
			_binding_button.text = Keybindings.caption(_binding_action)
			_binding_action = ""
			return
		var error := Keybindings.assign(_binding_action, event)
		if error.is_empty():
			_binding_button.text = Keybindings.caption(_binding_action)
			_binding_action = ""
			_refresh_binding_hints()
		else: _binding_button.text = error
		return
	if not Keybindings.matches(event, "pause"):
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
		if Keybindings.matches(event, "menu"): _open_action_menu(_game_actions)
		elif Keybindings.matches(event, "mapmodes"): _open_action_menu(_map_actions)
		elif Keybindings.matches(event, "fit"): world_fit()
		elif Keybindings.matches(event, "stop"):
			_stop_selected_armies()
		elif Keybindings.matches(event, "deselect"):
			selected_army = ""
			selected_armies.clear()
			selected_province = ""
			world_map.set_selected_province("")
			_province_inspector.clear_details()
			_update_army_selection()
		else: return
		get_viewport().set_input_as_handled()


func _open_keybindings() -> void:
	_binding_action = ""
	var body := _dialog("Keybindings")
	_bindings_dialog = body.get_meta("dialog")
	_label(body, "Click a binding, then press a key. Escape cancels capture.")
	for action: String in Keybindings.DEFAULTS:
		var row := HBoxContainer.new()
		body.add_child(row)
		_label(row, Keybindings.TITLES[action]).size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var button := _button(row, Keybindings.caption(action), func(): pass, false)
		button.name = "Binding_" + action
		button.pressed.connect(func():
			if not _binding_action.is_empty() and is_instance_valid(_binding_button):
				_binding_button.text = Keybindings.caption(_binding_action)
			_binding_action = action
			_binding_button = button
			button.text = "Press a key...")
	_button(body, "Reset defaults", func():
		if Keybindings.reset() != OK: _message("Could not save default bindings.")
		_binding_action = ""
		_refresh_binding_hints()
		for action: String in Keybindings.DEFAULTS:
			(body.find_child("Binding_" + action, true, false) as Button).text = Keybindings.caption(action), false)
	PopupLayout.show_body(body)


func _refresh_binding_hints() -> void:
	(find_child("GameMenuButton", true, false) as Button).tooltip_text = "Game menu (" + Keybindings.caption("menu") + ")"
	(find_child("StopMovement", true, false) as Button).tooltip_text = "Stop movement (" + Keybindings.caption("stop") + ")"


func _open_developer() -> void:
	if state.is_empty(): return
	var body := _dialog("Developer Options")
	_label(body, "Testing options are saved with this campaign.")
	for option: String in ["reveal_map", "accept_player_peace"]:
		var toggle := CheckButton.new()
		toggle.name = option
		toggle.text = "Reveal map (remove FoW / TI)" if option == "reveal_map" else "AI accepts all valid player peace offers"
		toggle.button_pressed = state.get("developer", {}).get(option, false)
		toggle.toggled.connect(func(enabled: bool): _act("developer_option", {"option": option, "enabled": enabled}))
		body.add_child(toggle)
	_label(body, "Neighbour wars retain treaty/subject restrictions and normal costs.")
	_button(body, "Declare neighbour wars", func(): _act("developer_neighbour_wars"))
	PopupLayout.show_body(body)


func _show_setup(preferred_map: String = "") -> void:
	_pause_clock()
	if is_instance_valid(setup_window):
		setup_window.hide()
		setup_window.queue_free()
	setup_window = AcceptDialog.new()
	_theme_dialog(setup_window)
	setup_window.title = "World Conquest Setup"
	setup_window.ok_button_text = "Start Game"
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
	_label(body, "AI difficulty")
	var difficulty := OptionButton.new()
	difficulty.name = "DifficultySelector"
	for value: String in ["Easy", "Normal", "Hard"]: difficulty.add_item(value)
	difficulty.select(["Easy", "Normal", "Hard"].find(_difficulty))
	difficulty.item_selected.connect(func(index: int): _difficulty = difficulty.get_item_text(index))
	body.add_child(difficulty)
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
	scenario_menu.item_selected.connect(_setup_map_selected)
	country_menu.item_selected.connect(_setup_country_selected)
	setup_window.confirmed.connect(_start_from_setup)
	if first_ready >= 0:
		scenario_menu.select(first_ready)
		_setup_map_selected(first_ready)
	PopupLayout.show_body(body)


func _start_from_setup() -> void:
	if scenario_menu.selected < 0 or country_menu.selected < 0:
		return
	var dialog := setup_window
	var entry: Dictionary = scenario_menu.get_item_metadata(scenario_menu.selected)
	var chosen: Dictionary = country_menu.get_item_metadata(country_menu.selected)
	if _world_preload != null and _world_preload.running and _world_preload.matches(entry):
		var generation := _campaign_generation
		_world_preload.prioritize()
		_message("Preparing map…")
		await _world_preload.finished
		if setup_window != dialog or generation != _campaign_generation or is_instance_valid(editor_view):
			return
		_message("")
	start_campaign(entry, str(chosen.tag))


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
	if _world_preload != null and not _world_preload.matches(entry):
		_discard_world_preload()
	var payload := rule_data.duplicate()
	payload.map_json = FileAccess.get_file_as_string(entry.map)
	payload.map_path = ProjectSettings.localize_path(str(entry.map))
	payload.country = country
	payload.difficulty = _difficulty
	payload.seed = 235 if "--smoke" in OS.get_cmdline_user_args() else int(randi())
	var response := Native.invoke("start", payload)
	if not response.ok:
		_message(response.get("message", "Could not start campaign."))
		return false
	return _open_map(entry, response)


func _open_map(entry: Dictionary, response: Dictionary) -> bool:
	var prepared: WCWorldMap
	if _world_preload != null and _world_preload.matches(entry):
		prepared = _world_preload.ready_map
	if prepared != null:
		_use_prepared_map(prepared)
	_discard_world_preload()
	if prepared == null:
		if not world_map.load_scenario(entry.map, entry.polygons):
			return false
	_resume_after_event = false
	_pause_clock()
	_campaign_generation += 1
	for child: Node in get_children():
		if child is AcceptDialog and child != setup_window:
			child.hide()
			child.queue_free()
	event_dialog = null
	_close_economy_window()
	_selected_market = ""
	current_scenario = entry
	map_catalog = world_map.data.scenario
	selected_province = ""
	selected_army = ""
	selected_armies.clear()
	_province_inspector.clear_details()
	_render_state(response)
	var country: Dictionary = state.countries[state.player_tag]
	country_flag.texture = _texture(country.get("flag_texture", ""))
	var capital: String = country.get("capital", "")
	if not capital.is_empty():
		world_map.focus_province(capital, 1.0)
		_select_province(capital)
	return true


func _connect_world_map() -> void:
	world_map.province_selected.connect(_select_province)
	world_map.army_selected.connect(_select_army)
	world_map.province_context_requested.connect(_map_context)
	world_map.province_diplomacy_requested.connect(func(id: String): _map_context(id, true))
	world_map.load_failed.connect(_message)


func _use_prepared_map(prepared: WCWorldMap) -> void:
	var previous: WCWorldMap = world_map
	var parent := previous.get_parent()
	var index := previous.get_index()
	var options := {}
	for key in ["show_country_names", "show_locations", "show_capitals", "show_armies"]:
		options[key] = previous.get(key)
	options["show_borders"] = previous.border_layer.visible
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
	_connect_world_map()


func _discard_world_preload() -> void:
	if _world_preload != null:
		_world_preload.discard()
		_world_preload = null


func _message(message: String) -> void:
	notice.text = message
	_notice_icon.visible = not message.is_empty()


func _act(command: String, payload: Dictionary = {}) -> void:
	var generation := _campaign_generation
	while _advancing:
		await day_advanced
	if state.is_empty() or generation != _campaign_generation:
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
	_update_war_banners(state.get("war_banners", []))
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
		item.selected = str(item.id) in selected_armies or str(item.id) == selected_army
		if item.owner == state.player_tag:
			army_menu.add_item("%s · %d men" % [item.get("name", str(item.id)), item.get("men", 0)])
			army_menu.set_item_metadata(army_menu.item_count - 1, str(item.id))
			if item.selected:
				army_menu.select(army_menu.item_count - 1)
	world_map.apply_state(state)
	_update_army_selection()
	if current_map_mode in NATIVE_MAP_MODES:
		var layer: Dictionary = state.get("map_overlay", {})
		if layer.get("mode") == current_map_mode:
			world_map.set_map_mode(current_map_mode, layer.colors)
		else:
			_choose_map_mode(current_map_mode)
	if is_instance_valid(journal): journal.text = "\n".join(PackedStringArray(state.log))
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
	_theme_dialog(event_dialog)
	event_dialog.title = item.get("heading", "Campaign Event")
	var body := VBoxContainer.new()
	body.custom_minimum_size.x = 560
	add_child(event_dialog)
	PopupLayout.attach(event_dialog, body)
	var images := Native.read_json("res://data/events/wc_image_map.json")
	var image_path = images.get("images", {}).get(item.get("image", "img_event_001"), "")
	if image_path is String and not image_path.is_empty():
		var texture := _texture("res://assets/event_images/" + image_path.get_file())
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
	PopupLayout.show_body(body)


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


func _select_province(province: String, clear_army: bool = true) -> void:
	if clear_army:
		selected_army = ""
		selected_armies.clear()
		_update_army_selection()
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
	var selected: Dictionary = {}
	for army: Dictionary in state.get("armies", []):
		if str(army.get("id", "")) == selected_army:
			selected = army
			break
	_province_inspector.show_army(selected, selected.get("owner") == state.get("player_tag"))
	if selected_armies.size() > 1:
		_province_inspector._army_details.text = "%d armies selected (showing lead army)\n" % selected_armies.size() + _province_inspector._army_details.text


func _select_army(id: String) -> void:
	for army in state.get("armies", []):
		if str(army.id) == id:
			if army.owner == state.player_tag and Input.is_key_pressed(KEY_CTRL):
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
	_update_army_selection()
	_render_inspection(selected_province)
	_message("Selected %d local armies. Ctrl-click own markers to change the group." % selected_armies.size())


func _stop_selected_armies() -> void:
	if selected_armies.size() > 1:
		_act("army_group", {"action": "stop", "armies": selected_armies.duplicate()})
	elif not selected_army.is_empty():
		_act("stop_move", {"army": selected_army})


func _update_army_selection() -> void:
	if state.is_empty():
		return
	var had_group := not selected_armies.is_empty()
	selected_armies.assign(selected_armies.filter(func(id: String): return not _player_army(id).is_empty()))
	if had_group and not selected_army in selected_armies:
		selected_army = selected_armies.front() if not selected_armies.is_empty() else ""
	for army: Dictionary in state.armies:
		army.selected = str(army.id) in selected_armies or str(army.id) == selected_army
	for button: Button in _army_order_buttons: button.disabled = _player_army(selected_army).is_empty()
	army_menu.select(-1)
	for i in range(army_menu.item_count):
		if army_menu.get_item_metadata(i) == selected_army:
			army_menu.select(i)
			break
	world_map.set_armies(state.armies)


func _map_context(id: String, diplomatic: bool = false) -> void:
	if state.is_empty():
		return
	diplomatic = diplomatic or Input.is_key_pressed(KEY_SHIFT)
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
	var tag: String = state.territory_owner.get(id, "Neutral")
	if diplomatic and tag != "Neutral":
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
	_theme_dialog(dialog)
	dialog.title = title
	dialog.exclusive = false
	dialog.ok_button_text = "Close"
	var body := VBoxContainer.new()
	body.custom_minimum_size = Vector2(560, 100)
	add_child(dialog)
	PopupLayout.attach(dialog, body)
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	return body


func _open_nation_management(section: String = "Society", tag: String = "") -> void:
	if state.is_empty(): return
	if not is_instance_valid(_nation_dialog) or _nation_dialog.is_queued_for_deletion():
		var body := _dialog("Nation Management")
		_nation_dialog = body.get_meta("dialog")
		_nation_panel = NationManagement.new()
		body.add_child(_nation_panel)
		_nation_panel.configure(self, str(state.player_tag))
		_nation_dialog.confirmed.connect(_flush_nation_finance)
		_nation_dialog.canceled.connect(_flush_nation_finance)
	_nation_panel.show_section(section, tag)
	PopupLayout.show_body(_nation_dialog.get_meta("content"))


func _flush_nation_finance() -> void:
	if is_instance_valid(_finance_menu): _finance_menu.flush_pending_budget_changes()


func _open_logs() -> void:
	if is_instance_valid(_logs_dialog) and not _logs_dialog.is_queued_for_deletion():
		PopupLayout.show_body(_logs_dialog.get_meta("content"))
		return
	var body := _dialog("Game Log")
	_logs_dialog = body.get_meta("dialog")
	journal = RichTextLabel.new()
	journal.custom_minimum_size = Vector2(560, 300)
	journal.size_flags_vertical = Control.SIZE_EXPAND_FILL
	journal.scroll_following = true
	journal.text = "\n".join(PackedStringArray(state.get("log", [])))
	body.add_child(journal)
	PopupLayout.show_body(body)


func _diplomacy(tag: String, body: VBoxContainer = null) -> void:
	if state.is_empty() or not state.countries.has(tag): return
	if body == null:
		_open_nation_management("Diplomacy", tag)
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
		_label(body, "Overlord")
		_nation_flag(body, lord)
	if tag == state.player_tag: return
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
		_button(body, "Prepare Declaration of War", func(): _open_declaration(tag))


func _nation_flag(parent: Node, tag: String) -> Button:
	var name := str(map_catalog.get("countries", {}).get(tag, {}).get("short_name", state.get("countries", {}).get(tag, {}).get("name", tag)))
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
	var body := _dialog("Declare War")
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
	var result := Native.invoke("peace_offer", {"country": target})
	if not result.get("ok", false) or target.is_empty():
		return
	var body := _dialog("Peace Terms — " + state.countries.get(target, {}).get("name", target))
	var was_running := not timer.is_stopped()
	_pause_clock()
	var dialog: AcceptDialog = body.get_meta("dialog")
	dialog.exclusive = true
	dialog.tree_exited.connect(_resume_after_peace.bind(was_running, _campaign_generation), CONNECT_ONE_SHOT)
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
	PopupLayout.show_body(body)


func _resume_after_peace(was_running: bool, generation: int) -> void:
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
	var body := _dialog("Generals")
	_button(body, "Hire General (50 gold)", func(): _act("hire_general"))
	var summary: Dictionary = Native.invoke("society").get("nation", {})
	for key in summary.get("leaders", {}):
		var leader: Dictionary = summary.leaders[key]
		if leader.get("owner") != state.player_tag or leader.get("retired", false): continue
		_label(body, "%s - skills %s - service until day %s" % [leader.get("name", key), leader.get("skills", {}), leader.get("until_day", "Unknown")])
		_button(body, "Assign " + leader.get("name", str(key)), func():
			_act("assign_general", {"leader": key, "army": selected_army}), false)
	PopupLayout.show_body(body)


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
	_label(body, "Army tradition: %.1f" % state.countries[state.player_tag].get("tradition", 0))
	_label(body, "Soldiers %d / %d · monthly upkeep %.2f" % [state.military.get("men", 0), state.military.get("army_capacity", 0), state.countries[state.player_tag].get("monthly_army_upkeep", 0)])
	_button(body, "Generals", _open_generals)
	for army: Dictionary in state.get("armies", []):
		if army.owner != state.player_tag: continue
		_label(body, "%s - %d men - %s - %s" % [army.get("name", army.id), army.get("men", 0), army.get("status", ""), army.get("formation", "line")])
		_label(body, "Composition: %s - Leader: %s" % [army.get("composition", {}), army.get("general_id", "None")])
		_button(body, "Inspect " + str(army.get("name", army.id)), _select_army.bind(str(army.id)))


func _open_army_commands() -> void:
	var selected := _player_army(selected_army)
	if selected.is_empty():
		_message("Select your own army first.")
		return

	var body := _dialog("Army Commands")
	_label(body, selected.get("name", selected_army))
	if selected_armies.size() > 1:
		var group := selected_armies.duplicate()
		_button(body, "Merge selected armies", func(): _act("merge_armies", {"armies": group}))
	for formation in ["line", "column", "wedge", "skirmish"]:
		_button(body, formation.capitalize(), func(): _act("formation", {"army": str(selected.id), "formation": formation}))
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
			_button(body, "Split off one " + str(unit), func(): _act("split_army", {"army": str(selected.id), "composition": {unit: 1}}))
	PopupLayout.show_body(body)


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
	body.add_child(_finance_menu)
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
	_flush_nation_finance()
	var result := Native.invoke("finance", {"compact": true})
	if not result.get("ok", false) or not result.market.get("policies", {}).has(hub):
		_message(result.get("message", "Only the market centre owner controls its routes."))
		return
	var market: Dictionary = result.market
	_selected_market = hub
	var market_name := _market_name(market, hub)
	_trade_routes_menu = TradeRoutesMenu.new()
	_finance_menu = null
	_show_economy_page(_trade_routes_menu, "Trade Routes — " + market_name)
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
		_close_economy_window()
		if is_instance_valid(_nation_panel): _nation_panel.invalidate("Finance")
		_open_finance()
		return
	if is_instance_valid(_finance_menu):
		_finance_menu.flush_pending_budget_changes()
	_close_economy_window()
	if is_instance_valid(_nation_dialog):
		_nation_dialog.hide()
		_nation_dialog.queue_free()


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


func _open_technology(body: VBoxContainer = null) -> void:
	if state.is_empty():
		return
	if body == null:
		_open_nation_management("Technology")
		return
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
		var payload := rule_data.duplicate()
		payload.map_json = FileAccess.get_file_as_string(entry.map)
		payload.save_json = FileAccess.get_file_as_string(path)
		var result := Native.invoke("load", payload)
		if result.get("ok", false):
			_open_map(entry, result)
		else:
			_message(result.get("message", "Campaign file could not be loaded."))
		return
	_message("Campaign map is unavailable.")
