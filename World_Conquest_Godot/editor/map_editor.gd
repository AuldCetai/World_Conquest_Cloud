class_name WCMapEditor
extends Control
## Edits normalized scenario data in private copies. All source geometries,
## original scenario files and imported assets remain immutable.

signal back_requested
signal launch_configuration_requested(map_path: String, polygons_path: String)
signal configuration_saved(path: String)
signal province_changed(province_id: String)

const MAP_SCENE = preload("res://map/WorldMap.tscn")
const SceneryCache = preload("res://map/scenery_cache_validator.gd")
const Metadata = preload("res://editor/metadata_commands.gd")
const DEFAULT_MAP := "res://data/scenarios/japan_1400/map.json"
const DEFAULT_POLYGONS := "res://data/scenarios/japan_1400/polygons.json"
const PRIVATE_ROOT := "res://editor/configurations"
const METADATA_PROVINCE_FIELDS := ["area_id", "area", "region", "market", "owner", "controller", "cores"]
const BROWN := {"bg": "#ded6c9", "panel": "#cec5b6", "field": "#f3eee6", "text": "#302d29", "accent": "#78634c", "button": "#c0b9ad", "hover": "#ece6db", "selected": "#a89d8b"}

@export var use_source_theme := true
var document: Dictionary = {}
var source_map_path := ""
var polygons_path := ""
var triangles_path := ""
var configuration_path := ""
var selected_id := ""
var dirty := false
var last_error := ""
var undo_stack: Array = []
var redo_stack: Array = []
var fields: Dictionary = {}
var development_fields: Dictionary = {}
var population_fields: Dictionary = {}
var population_total: Label
var _economy_rules: Dictionary = {}
var demographic_fields: Dictionary = {}
var list_ids: Array[String] = []
var _province_labels: Dictionary = {}
var _searchable_labels: Dictionary = {}
var _area_graph: Dictionary = {}
var _search_timer: Timer
var _list_revision := 0
var country_tags: Array[String] = []
var natural_goods: Array = []
var _updating := false
var _form_dirty := false
var _membership_dirty := false
var area_ids: Array[String] = []
var market_ids: Array[String] = []
var area_choice: OptionButton
var market_choice: OptionButton
var market_centre: CheckBox
var membership_info: Label
var membership_apply: Button
var tag_dialog: ConfirmationDialog
var tag_fields: Dictionary = {}
var tag_error_label: Label

var map_view: Control
var province_list: ItemList
var search: LineEdit
var selection_label: Label
var status_label: Label
var scenery_notice: Label
var scenery_issues: Array[String] = []
var _scenery_file_issues: Array[String] = []
var _scenery_authored: Dictionary = {}
var config_name: LineEdit
var apply_button: Button
var undo_button: Button
var redo_button: Button
var play_button: Button
var open_dialog: FileDialog
var save_dialog: FileDialog
var message_dialog: AcceptDialog
var discard_dialog: ConfirmationDialog
var _discard_action: Callable

func _ready() -> void:
	if use_source_theme:
		theme = _source_theme()
	_economy_rules = _read_dictionary("res://data/content/trade_type_1.json")
	_build_ui()
	var catalog := _read_dictionary("res://data/content/trade_goods.json")
	natural_goods = catalog.get("natural_goods", [])
	fields["resource"].tooltip_text = "Natural goods: " + ", ".join(PackedStringArray(natural_goods)) + ". Use none for no primary resource."
	fields["terrain"].tooltip_text = "Original examples: Plains, Hills, Highlands, Mountains, Desert, Marshland, Savanna, Ocean."
	fields["vegetation"].tooltip_text = "Original examples: Grassland, Sparse, Shrubland, Forest, Jungle, Wetland, Tundra, Farmlands, None."
	_update_actions()

func _source_theme() -> Theme:
	var result := Theme.new()
	var font := SystemFont.new()
	font.font_names = PackedStringArray(["Segoe UI", "Arial"])
	result.default_font = font
	result.default_font_size = 14
	for kind: String in ["Label", "Button", "LineEdit", "TextEdit", "CheckBox", "OptionButton", "ItemList", "TabContainer", "PopupMenu", "SpinBox"]:
		result.set_color("font_color", kind, Color(BROWN["text"]))
		result.set_color("font_hover_color", kind, Color(BROWN["text"]))
		result.set_color("font_focus_color", kind, Color(BROWN["text"]))
	result.set_color("font_selected_color", "ItemList", Color(BROWN["text"]))
	result.set_color("font_placeholder_color", "LineEdit", Color("#625c53"))
	result.set_color("font_selected_color", "TabContainer", Color(BROWN["text"]))
	result.set_color("font_unselected_color", "TabContainer", Color("#625c53"))
	result.set_color("font_hovered_color", "TabContainer", Color(BROWN["text"]))
	result.set_color("font_selected_color", "TabBar", Color(BROWN["text"]))
	result.set_color("font_unselected_color", "TabBar", Color("#625c53"))
	result.set_color("font_hovered_color", "TabBar", Color(BROWN["text"]))
	result.set_color("font_hovered_selected_color", "TabBar", Color(BROWN["text"]))
	result.set_color("caret_color", "LineEdit", Color(BROWN["text"]))
	result.set_color("caret_color", "TextEdit", Color(BROWN["text"]))
	for kind: String in ["Button", "OptionButton"]:
		result.set_stylebox("normal", kind, _box(BROWN["button"]))
		result.set_stylebox("hover", kind, _box(BROWN["hover"]))
		result.set_stylebox("pressed", kind, _box(BROWN["selected"]))
		result.set_stylebox("focus", kind, _box("#00000000", BROWN["accent"]))
	for kind: String in ["LineEdit", "TextEdit", "ItemList"]:
		result.set_stylebox("normal", kind, _box(BROWN["field"]))
		result.set_stylebox("focus", kind, _box(BROWN["field"], BROWN["accent"]))
	result.set_stylebox("panel", "PanelContainer", _box(BROWN["panel"]))
	result.set_stylebox("panel", "TabContainer", _box(BROWN["field"]))
	result.set_stylebox("tab_selected", "TabContainer", _box(BROWN["field"]))
	result.set_stylebox("tab_unselected", "TabContainer", _box(BROWN["panel"]))
	result.set_stylebox("selected", "ItemList", _box(BROWN["selected"]))
	result.set_stylebox("panel", "ItemList", _box(BROWN["field"]))
	var widgets = preload("res://ui/imperial_controls.gd")
	widgets.details(result)
	widgets.lists(result,true)
	widgets.window(result)
	result.set_stylebox("panel","AcceptDialog",_box(BROWN["field"],BROWN["accent"]))
	return result

func _box(fill: String, border: String = "#aaa190") -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(fill)
	style.border_color = Color(border)
	style.set_border_width_all(1)
	style.content_margin_left = 8
	style.content_margin_right = 8
	style.content_margin_top = 5
	style.content_margin_bottom = 5
	return style

func _button(parent: Node, title: String, callback: Callable) -> Button:
	var button := Button.new()
	button.text = title
	button.pressed.connect(callback)
	parent.add_child(button)
	return button

func _label(parent: Node, text: String) -> Label:
	var label := Label.new()
	label.text = text
	parent.add_child(label)
	return label

func _line_field(parent: Node, key: String, title: String) -> LineEdit:
	_label(parent, title)
	var field := LineEdit.new()
	field.name = key.to_pascal_case()
	field.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	field.text_changed.connect(func(_value: String): _mark_form_dirty())
	parent.add_child(field)
	fields[key] = field
	return field

func _build_ui() -> void:
	var background := ColorRect.new()
	background.color = Color(BROWN["bg"])
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	background.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(background)
	var margin := MarginContainer.new()
	margin.name = "EditorMargin"
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for side: String in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 8)
	add_child(margin)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 6)
	margin.add_child(column)
	var toolbar := HBoxContainer.new()
	toolbar.name = "EditorToolbar"
	column.add_child(toolbar)
	_button(toolbar, "Back", request_back)
	_label(toolbar, "World Conquest — Map Editor")
	_button(toolbar, "Load Japan", func(): _confirm_discard(func(): open_scenario(DEFAULT_MAP, DEFAULT_POLYGONS)))
	_button(toolbar, "Open configuration", func(): _confirm_discard(func(): open_dialog.popup_centered_ratio(0.65)))
	_button(toolbar, "Add country tag…", _open_add_country)
	_button(toolbar, "Save copy as…", _choose_save)
	play_button = _button(toolbar, "Play saved configuration", play_saved)
	play_button.tooltip_text = "Saves current edits to the private configuration before launching it."
	undo_button = _button(toolbar, "Undo", undo)
	redo_button = _button(toolbar, "Redo", redo)
	_button(toolbar, "Editor scope", _show_scope)
	var name_row := HBoxContainer.new()
	column.add_child(name_row)
	_label(name_row, "Configuration name")
	config_name = LineEdit.new()
	config_name.text = "My Japan configuration"
	config_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	config_name.text_changed.connect(func(_value: String): _set_dirty(true))
	name_row.add_child(config_name)
	_label(name_row, "Click: inspect   •   Drag: pan   •   Wheel: zoom")
	var pane := HSplitContainer.new()
	pane.name = "EditorSplit"
	pane.size_flags_vertical = Control.SIZE_EXPAND_FILL
	pane.split_offset = 355
	column.add_child(pane)
	var panel := PanelContainer.new()
	panel.custom_minimum_size.x = 350
	pane.add_child(panel)
	var sidebar := VBoxContainer.new()
	sidebar.name = "ProvinceInspector"
	panel.add_child(sidebar)
	search = LineEdit.new()
	search.placeholder_text = "Find province by name or ID"
	_search_timer = Timer.new()
	_search_timer.one_shot = true
	_search_timer.wait_time = 0.1
	_search_timer.timeout.connect(_refresh_list)
	add_child(_search_timer)
	search.text_changed.connect(func(_text: String): _search_timer.start())
	sidebar.add_child(search)
	province_list = ItemList.new()
	province_list.name = "ProvinceList"
	province_list.custom_minimum_size.y = 105
	province_list.item_selected.connect(func(index: int): select_province(list_ids[index]))
	sidebar.add_child(province_list)
	selection_label = _label(sidebar, "Select a province on the map or in the list")
	selection_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var tabs := TabContainer.new()
	tabs.name = "InspectorTabs"
	tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sidebar.add_child(tabs)
	var location := _scroll_tab(tabs, "Location")
	_line_field(location, "name", "Displayed province name")
	for key: String in ["owner", "controller"]:
		_label(location, "Owner tag" if key == "owner" else "Controller tag")
		var choice := OptionButton.new()
		choice.name = key.to_pascal_case()
		choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		choice.fit_to_longest_item = false
		choice.item_selected.connect(func(_index: int): _mark_form_dirty())
		location.add_child(choice)
		fields[key] = choice
	_line_field(location, "resource", "Primary resource")
	_line_field(location, "terrain", "Terrain")
	_line_field(location, "vegetation", "Vegetation")
	_line_field(location, "climate", "Climate")
	_line_field(location, "weather", "Starting weather")
	_population_field(location,"road_upgrade","Road upgrade (0 base,1 post,2 highway)",2)
	for key: String in ["habitable", "impassable"]:
		var check := CheckBox.new()
		check.text = "Inhabited / supports population" if key == "habitable" else "Impassable"
		check.toggled.connect(func(_value: bool): _mark_form_dirty())
		location.add_child(check)
		fields[key] = check
	_label(location, "Development levels")
	for key: String in ["Agriculture", "Commerce", "Infrastructure"]:
		var row := HBoxContainer.new()
		location.add_child(row)
		var label := _label(row, key)
		label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var spin := SpinBox.new()
		spin.min_value = 0
		spin.max_value = 100000
		spin.step = 1
		spin.custom_minimum_size.x = 100
		spin.value_changed.connect(func(_value: float): _mark_form_dirty())
		row.add_child(spin)
		development_fields[key] = spin
	var people := _scroll_tab(tabs, "Population")
	population_total = _label(people,"Population: 0")
	population_total.name = "PopulationTotal"
	_population_field(people,"urban","Urban population",1000000000)
	_population_field(people,"rural","Rural population",1000000000)
	_population_field(people,"elite_percent","Elite share (%)",1.5,.1)
	_population_field(people,"nomad_percent","Nomad share (%)",100,.1)
	_label(people,"Counters use authored population, or the same starting defaults as the campaign. Elite/Nomad shares partition the population; they do not add people. Neutral provinces use 100% Nomads.").autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var society := _scroll_tab(tabs, "Culture / Religion")
	var help := _label(society, "One entry per line: Name = percentage\nEach inhabited province distribution must total 100%.")
	help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for group: String in ["cultures", "religions"]:
		_label(society, "Culture percentages" if group == "cultures" else "Religion percentages")
		var text := TextEdit.new()
		text.name = group.to_pascal_case()
		text.custom_minimum_size.y = 130
		text.size_flags_vertical = Control.SIZE_EXPAND_FILL
		text.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
		text.text_changed.connect(_mark_form_dirty)
		society.add_child(text)
		demographic_fields[group] = text
	var memberships := _scroll_tab(tabs, "Area / Market")
	_label(memberships, "Area (within the same Region)")
	area_choice = OptionButton.new()
	area_choice.fit_to_longest_item = false
	area_choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	area_choice.item_selected.connect(func(_index: int): _mark_membership_dirty())
	memberships.add_child(area_choice)
	_label(memberships, "Market membership")
	market_choice = OptionButton.new()
	market_choice.fit_to_longest_item = false
	market_choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	market_choice.item_selected.connect(func(_index: int): _mark_membership_dirty())
	memberships.add_child(market_choice)
	membership_info = _label(memberships, "Select a land province with an Area catalogue.")
	membership_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	market_centre = CheckBox.new()
	market_centre.text = "Market centre (moves the existing centre)"
	market_centre.toggled.connect(func(_value: bool): _mark_membership_dirty())
	memberships.add_child(market_centre)
	membership_apply = _button(memberships, "Apply Area / Market", _apply_membership_form)
	var membership_help := _label(memberships, "Areas stay within one Region, contain at most 5 geographically adjacent provinces, and retain a temporary exception below 3.\n\nAutomatic restores the historical catchment. Unassigned removes Market membership. Each Market keeps one distinct habitable centre.")
	membership_help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	apply_button = _button(sidebar, "Apply details to inspected province", _apply_form)
	var neutral_button := _button(sidebar, "Make inspected province Neutral", _make_neutral)
	neutral_button.tooltip_text = "Changes owner and controller in the working configuration. Undo restores the previous data."
	var map_panel := VBoxContainer.new()
	map_panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	pane.add_child(map_panel)
	var map_toolbar := HBoxContainer.new()
	map_panel.add_child(map_toolbar)
	_label(map_toolbar, "Map mode")
	var modes := OptionButton.new()
	for mode: String in preload("res://map/map_modes.gd").EDITOR:
		modes.add_item(mode)
	modes.item_selected.connect(func(index: int): map_view.set_map_mode(modes.get_item_text(index)))
	map_toolbar.add_child(modes)
	var names := CheckBox.new()
	names.text = "Province names"
	names.toggled.connect(func(value: bool): map_view.set_display_options({"show_province_names": value}))
	map_toolbar.add_child(names)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	map_toolbar.add_child(spacer)
	_button(map_toolbar, "−", func(): map_view.zoom_out())
	_button(map_toolbar, "+", func(): map_view.zoom_in())
	_button(map_toolbar, "Fit map", func(): map_view.fit_map())
	map_view = MAP_SCENE.instantiate()
	map_view.name = "EditorMap"
	map_view.allow_scenery_warnings = true
	map_view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	map_view.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	map_view.custom_minimum_size = Vector2(400, 300)
	map_panel.add_child(map_view)
	map_view.province_selected.connect(select_province)
	scenery_notice = _label(column, "")
	scenery_notice.name = "SceneryCacheStatus"
	scenery_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	scenery_notice.hide()
	status_label = _label(column, "Open an existing scenario or a private configuration.")
	status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	open_dialog = FileDialog.new()
	open_dialog.name = "OpenConfiguration"
	open_dialog.access = FileDialog.ACCESS_FILESYSTEM
	open_dialog.file_mode = FileDialog.FILE_MODE_OPEN_FILE
	open_dialog.add_filter("*.json", "World Conquest configuration")
	open_dialog.file_selected.connect(open_configuration)
	add_child(open_dialog)
	save_dialog = FileDialog.new()
	save_dialog.name = "SavePrivateConfiguration"
	save_dialog.access = FileDialog.ACCESS_FILESYSTEM
	save_dialog.file_mode = FileDialog.FILE_MODE_SAVE_FILE
	save_dialog.add_filter("*.json", "World Conquest configuration")
	save_dialog.file_selected.connect(func(path: String): save_configuration_to(path, config_name.text))
	add_child(save_dialog)
	message_dialog = AcceptDialog.new()
	message_dialog.name = "EditorMessage"
	message_dialog.get_label().autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	message_dialog.get_label().custom_minimum_size.x = 590
	add_child(message_dialog)
	discard_dialog = ConfirmationDialog.new()
	discard_dialog.dialog_text = "Discard unapplied or unsaved editor changes?"
	discard_dialog.confirmed.connect(func(): _discard_action.call())
	add_child(discard_dialog)
	tag_dialog = ConfirmationDialog.new()
	tag_dialog.title = "Add new country tag"
	tag_dialog.ok_button_text = "Create tag and assign capital"
	tag_dialog.dialog_hide_on_ok = false
	tag_dialog.get_label().hide()
	var tag_panel := PanelContainer.new()
	tag_panel.add_theme_stylebox_override("panel", _box(BROWN["bg"]))
	tag_dialog.add_child(tag_panel)
	var tag_box := VBoxContainer.new()
	tag_box.custom_minimum_size.x = 440
	tag_panel.add_child(tag_box)
	for pair: Array in [["tag", "Tag ID (4 uppercase letters or digits)"], ["name", "Country name"], ["color", "Color (#RRGGBB)"], ["capital", "Capital province ID"], ["primary_culture", "Primary culture"], ["primary_religion", "Primary religion"]]:
		_label(tag_box, pair[1])
		var entry := LineEdit.new()
		tag_box.add_child(entry)
		tag_fields[pair[0]] = entry
	var tag_help := _label(tag_box, "Assigns the capital and a core to the new country.\nCustom flags use the original UNKN asset.\nChoose inhabited passable land that is not already another national capital.")
	tag_help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tag_help.custom_minimum_size.x = 440
	tag_error_label = _label(tag_box, "")
	tag_error_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tag_error_label.custom_minimum_size.x = 440
	tag_error_label.add_theme_color_override("font_color", Color("#9a2525"))
	tag_dialog.confirmed.connect(_create_country_from_dialog)
	add_child(tag_dialog)

func _scroll_tab(parent: Node, title: String) -> VBoxContainer:
	var scroll := ScrollContainer.new()
	scroll.name = title.replace("/", " ")
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	parent.add_child(scroll)
	if parent is TabContainer:
		parent.set_tab_title(parent.get_tab_count() - 1, title)
	var box := VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 4)
	scroll.add_child(box)
	return box

func _read_dictionary(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parser := JSON.new()
	if parser.parse(FileAccess.get_file_as_string(path)) != OK or not parser.data is Dictionary:
		return {}
	return parser.data

func open_scenario(map_path: String, geometry_path: String = "") -> bool:
	map_path = ProjectSettings.localize_path(map_path)
	var candidate := _read_dictionary(map_path)
	if candidate.is_empty() or not candidate.get("provinces") is Dictionary:
		return _fail("The selected file is not a normalized World Conquest scenario.")
	var config: Dictionary = candidate.get("configuration", {})
	var polygon_source := geometry_path
	if polygon_source.is_empty():
		polygon_source = str(config.get("polygons_path", candidate.get("polygons_path", map_path.get_base_dir().path_join("polygons.json"))))
	polygon_source = ProjectSettings.localize_path(polygon_source)
	if not FileAccess.file_exists(polygon_source):
		return _fail("The original polygon file referenced by this configuration is unavailable: " + polygon_source)
	if not map_view.load_scenario(map_path, polygon_source):
		return _fail("Could not load the original map geometry.")
	document = candidate
	_scenery_file_issues.clear()
	_scenery_authored = map_view.data.scenery_check.authored_document() if SceneryCache.applies(candidate) else {}
	_area_graph.clear()
	var catalogs := _read_dictionary("res://editor/reference_catalogs.json")
	Metadata.ensure_catalogs(document, catalogs.get("maps", {}).get(str(document.get("id", "")), {}))
	map_view.data.provinces = document["provinces"].duplicate(true)
	source_map_path = ProjectSettings.localize_path(str(config.get("source_map", map_path)))
	polygons_path = polygon_source
	triangles_path = ProjectSettings.localize_path(str(candidate.get("render_triangles_path", config.get("render_triangles_path", source_map_path.get_base_dir().path_join("render_triangles.json")))))
	configuration_path = map_path if not config.is_empty() else ""
	config_name.text = str(config.get("name", "My " + str(candidate.get("name", candidate.get("id", "world"))) + " configuration"))
	selected_id = ""
	_form_dirty = false
	_membership_dirty = false
	undo_stack.clear()
	redo_stack.clear()
	_populate_countries()
	_reset_inspector()
	_index_province_labels()
	_refresh_list()
	_set_dirty(false)
	status_label.text = "%s • %d provinces • original polygons preserved" % [map_path, document["provinces"].size()]
	_validate_scenery()
	_update_actions()
	return true

func open_configuration(path: String) -> bool:
	return open_scenario(path)

func _populate_countries() -> void:
	country_tags.clear()
	for tag: Variant in document.get("countries", {}):
		country_tags.append(str(tag))
	if not country_tags.has("Neutral"):
		country_tags.append("Neutral")
	country_tags.sort()
	for key: String in ["owner", "controller"]:
		var choice: OptionButton = fields[key]
		choice.clear()
		for tag: String in country_tags:
			var country: Dictionary = document.get("countries", {}).get(tag, {})
			choice.add_item(tag + " — " + str(country.get("name", "Neutral")))

func _index_province_labels() -> void:
	_province_labels.clear()
	_searchable_labels.clear()
	var ids: Array = document.get("provinces", {}).keys()
	ids.sort()
	for id: String in ids:
		var label := _province_label(id)
		_province_labels[id] = label
		_searchable_labels[id] = label.to_lower()

func _province_label(id: String) -> String:
	return str(document["provinces"][id].get("name", id)) + " [" + id + "]"

func _refresh_list() -> void:
	if province_list == null:
		return
	_search_timer.stop()
	_list_revision += 1
	var revision := _list_revision
	province_list.clear()
	list_ids.clear()
	var needle := search.text.to_lower()
	var batch_count := 0
	for id: String in _province_labels:
		if needle.is_empty() or _searchable_labels[id].contains(needle):
			province_list.add_item(_province_labels[id])
			list_ids.append(id)
			batch_count += 1
			if batch_count == 256:
				batch_count = 0
				await get_tree().process_frame
				if revision != _list_revision or is_queued_for_deletion():
					return
	if list_ids.has(selected_id):
		province_list.select(list_ids.find(selected_id))

func select_province(id: String) -> void:
	if not document.get("provinces", {}).has(id):
		return
	if _form_dirty and selected_id != id and not _apply_form():
		if list_ids.has(selected_id):
			province_list.select(list_ids.find(selected_id))
		return
	if _membership_dirty and selected_id != id and not _apply_membership_form():
		if list_ids.has(selected_id):
			province_list.select(list_ids.find(selected_id))
		return
	selected_id = id
	map_view.set_selected_province(id)
	var province: Dictionary = document["provinces"][id]
	selection_label.text = "%s • %s\n(%0.2f, %0.2f) • %s / %s" % [id, "Water" if province.get("water", false) else "Land", float(province.get("x", 0)), float(province.get("y", 0)), str(province.get("region", "")), str(province.get("area", ""))]
	_updating = true
	for key: String in ["name", "resource", "terrain", "vegetation", "climate", "weather"]:
		fields[key].text = str(province.get(key,"Automatic" if key in ["climate","weather"] else ""))
	for key: String in ["owner", "controller"]:
		var tag := str(province.get(key, province.get("owner", "Neutral")))
		fields[key].select(maxi(0, country_tags.find(tag)))
	for key: String in ["habitable", "impassable"]:
		fields[key].button_pressed = bool(province.get(key, false))
	for key: String in development_fields:
		development_fields[key].value = float(province.get("development", {}).get(key, 0))
	var initial := starting_population(province)
	for key: String in ["urban","rural"]: population_fields[key].value = initial[key]
	population_fields.road_upgrade.value = province.get("road_upgrade",0)
	var profile: Dictionary = province.get("demographics",{}).get("social_profile",{})
	population_fields.elite_percent.value = 100.0*float(profile.get("elite_share",.015))
	population_fields.nomad_percent.value = 100.0*float(profile.get("nomad_share",0))
	_update_population_total()
	for group: String in demographic_fields:
		demographic_fields[group].text = _format_distribution(province.get("demographics", {}).get(group, {}))
	_updating = false
	_form_dirty = false
	_refresh_membership_ui()
	if list_ids.has(id):
		province_list.select(list_ids.find(id))
	_update_actions()

func _reset_inspector() -> void:
	_updating = true
	selection_label.text = "Select a province on the map or in the list"
	for key: String in ["name", "resource", "terrain", "vegetation", "climate", "weather"]:
		fields[key].text = ""
	for key: String in ["habitable", "impassable"]:
		fields[key].button_pressed = false
	for key: String in development_fields:
		development_fields[key].value = 0
	for key: String in demographic_fields:
		demographic_fields[key].text = ""
	_updating = false
	for counter: SpinBox in population_fields.values(): counter.value = 0
	_update_population_total()
	_form_dirty = false
	_membership_dirty = false
	_refresh_membership_ui()

func _format_distribution(value: Dictionary) -> String:
	var lines := PackedStringArray()
	for key: Variant in value:
		lines.append("%s = %s" % [str(key), str(value[key])])
	return "\n".join(lines)

func _parse_distribution(text: String, label: String) -> Dictionary:
	var result: Dictionary = {}
	for line: String in text.split("\n"):
		line = line.strip_edges()
		if line.is_empty():
			continue
		var equals := line.rfind("=")
		if equals < 1:
			return {"error": label + ": use Name = percentage on each line."}
		var name := line.substr(0, equals).strip_edges()
		var number := line.substr(equals + 1).strip_edges().replace(",", ".")
		if name.is_empty() or not number.is_valid_float() or not is_finite(float(number)) or float(number) <= 0.0 or float(number) > 100.0:
			return {"error": label + ": names must be nonempty and percentages must be above 0 and at most 100."}
		if result.has(name):
			return {"error": label + ": duplicate entry " + name}
		result[name] = float(number)
	return {"value": result}

func _apply_form() -> bool:
	if selected_id.is_empty():
		return false
	var changes: Dictionary = {}
	for key: String in ["name", "resource", "terrain", "vegetation", "climate", "weather"]:
		changes[key] = fields[key].text.strip_edges()
		if key in ["climate","weather"] and changes[key] in ["Automatic",""]: changes[key]=null
	for key: String in ["owner", "controller"]:
		changes[key] = country_tags[fields[key].selected]
	for key: String in ["habitable", "impassable"]:
		changes[key] = fields[key].button_pressed
	changes["development"] = {}
	for key: String in development_fields:
		changes["development"][key] = int(development_fields[key].value)
	var original: Dictionary = document.provinces[selected_id]
	var initial := starting_population(original)
	for key: String in ["urban","rural"]:
		if original.has(key) or int(population_fields[key].value)!=int(initial[key]): changes[key]=int(population_fields[key].value)
	changes["road_upgrade"]=int(population_fields.road_upgrade.value)
	changes["demographics"] = document["provinces"][selected_id].get("demographics", {}).duplicate(true)
	changes.demographics["social_profile"] = {"elite_share":population_fields.elite_percent.value/100.0,"nomad_share":population_fields.nomad_percent.value/100.0}
	for group: String in demographic_fields:
		var parsed := _parse_distribution(demographic_fields[group].text, group.capitalize())
		if parsed.has("error"):
			return _fail(str(parsed["error"]))
		changes["demographics"][group] = parsed["value"]
	var errors := apply_changes(selected_id, changes)
	if not errors.is_empty():
		return _fail("\n".join(errors))
	_form_dirty = false
	return true

func apply_changes(id: String, changes: Dictionary) -> Array[String]:
	var errors: Array[String] = []
	if not document.get("provinces", {}).has(id):
		return ["Unknown province ID."]
	var before: Dictionary = document["provinces"][id].duplicate(true)
	var after := before.duplicate(true)
	for key: Variant in changes:
		if str(key) in ["name", "owner", "controller", "resource", "terrain", "vegetation", "habitable", "impassable", "development", "demographics", "urban", "rural", "road_upgrade", "climate", "weather"]:
			if key in ["climate","weather"] and changes[key]==null: after.erase(key)
			else: after[key] = changes[key]
	if str(after.get("name", "")).strip_edges().is_empty():
		errors.append("Displayed province name cannot be empty.")
	for key: String in ["owner", "controller"]:
		if not country_tags.has(str(after.get(key, ""))):
			errors.append("Unknown " + key + " tag.")
	if str(after.get("resource", "none")) != "none" and not natural_goods.has(after.get("resource")):
		errors.append("Primary resource must be a natural good from the existing catalog, or none.")
	for key: String in ["terrain", "vegetation"]:
		if str(after.get(key, "")).strip_edges().is_empty():
			errors.append(key.capitalize() + " cannot be empty.")
	for hub: Dictionary in document.get("market_centres", {}).values():
		if hub.get("province") == id and (after.get("impassable", false) or not after.get("habitable", false)):
			errors.append("Move the Market centre before making this province uninhabitable.")
	if after.get("impassable", false):
		for country: Dictionary in document.get("countries", {}).values():
			if str(country.get("capital", country.get("capital_province", ""))) == id:
				errors.append("Move this national capital before making it impassable.")
	if bool(after.get("water", false)) and bool(after.get("habitable", false)):
		errors.append("Water locations cannot be inhabited.")
	for key: String in ["Agriculture", "Commerce", "Infrastructure"]:
		var value: Variant = after.get("development", {}).get(key, 0)
		if not value is int and not value is float:
			errors.append(key + " must be a nonnegative integer.")
		elif not is_finite(float(value)) or float(value) < 0 or float(value) != floor(float(value)):
			errors.append(key + " must be a nonnegative integer.")
	for group: String in ["cultures", "religions"]:
		var distribution: Variant = after.get("demographics", {}).get(group, {})
		if not distribution is Dictionary:
			errors.append(group.capitalize() + " must be a percentage distribution.")
			continue
		var total := 0.0
		for name: Variant in distribution:
			var value: Variant = distribution[name]
			if str(name).strip_edges().is_empty() or not (value is int or value is float) or not is_finite(float(value)) or float(value) <= 0 or float(value) > 100:
				errors.append("Invalid " + group + " entry.")
			else:
				total += float(value)
		if (bool(after.get("habitable", false)) or not distribution.is_empty()) and absf(total - 100.0) > 0.01:
			errors.append(group.capitalize() + " must total 100%; current total: " + str(total))
	for key: String in ["urban","rural"]:
		if not after.has(key): continue
		var count: Variant = after[key]
		if not (count is int or count is float) or not is_finite(float(count)) or float(count)<0 or float(count)!=floor(float(count)):
			errors.append(key+" must be a nonnegative integer.")
		elif float(count)>1000000000: errors.append(key+" exceeds the editor limit.")
	if after.get("impassable",false) or after.get("water",false) or not after.get("habitable",false):
		if float(after.get("urban",0))+float(after.get("rural",0))>0: errors.append("Uninhabitable provinces cannot contain population.")
	var road: Variant = after.get("road_upgrade",0)
	if not (road is int or road is float) or float(road)!=floor(float(road)) or float(road)<0 or float(road)>2: errors.append("Road grade must be 0,1 or2.")
	var profile: Dictionary = after.get("demographics",{}).get("social_profile",{})
	for key: String in ["elite_share","nomad_share"]:
		var share := float(profile.get(key,0))
		if not is_finite(share) or share<0 or share>(.015 if key=="elite_share" else 1.0): errors.append("Invalid "+key)
	var environment := _read_dictionary("res://data/content/world_systems.json")
	if after.has("climate") and not environment.get("climates",{}).has(after.climate): errors.append("Unknown climate.")
	if after.has("weather") and not environment.get("weather_names",[]).has(after.weather): errors.append("Unknown starting weather.")
	if not errors.is_empty():
		return errors
	if before == after:
		return []
	undo_stack.append({"id": id, "before": before, "after": after.duplicate(true)})
	if undo_stack.size() > 100:
		undo_stack.pop_front()
	redo_stack.clear()
	document["provinces"][id] = after
	_sync_province(id)
	_set_dirty(true)
	status_label.text = "Applied changes to " + id + ". Save a private configuration to play them."
	province_changed.emit(id)
	return []

func _sync_province(id: String) -> void:
	_validate_scenery()
	map_view.data.provinces[id] = document["provinces"][id].duplicate(true)
	map_view.refresh_after_metadata_edit()
	var label := _province_label(id)
	if _province_labels.get(id, "") != label:
		_province_labels[id] = label
		_searchable_labels[id] = label.to_lower()
		_refresh_list()
	if selected_id == id:
		select_province(id)

func _make_neutral() -> void:
	if selected_id.is_empty():
		return
	var errors := apply_changes(selected_id, {"owner": "Neutral", "controller": "Neutral"})
	if not errors.is_empty():
		_fail("\n".join(errors))

func undo() -> void:
	if undo_stack.is_empty():
		return
	var edit: Dictionary = undo_stack.pop_back()
	redo_stack.append(edit)
	if edit.get("kind", "") == "metadata":
		_restore_metadata(edit["before"])
		_set_dirty(true)
		return
	document["provinces"][edit["id"]] = edit["before"].duplicate(true)
	_sync_province(edit["id"])
	_set_dirty(true)

func redo() -> void:
	if redo_stack.is_empty():
		return
	var edit: Dictionary = redo_stack.pop_back()
	undo_stack.append(edit)
	if edit.get("kind", "") == "metadata":
		_restore_metadata(edit["after"])
		_set_dirty(true)
		return
	document["provinces"][edit["id"]] = edit["after"].duplicate(true)
	_sync_province(edit["id"])
	_set_dirty(true)

func _slug(value: String) -> String:
	var result := ""
	for character: String in value.to_lower():
		result += character if character.is_valid_identifier() or character.is_valid_int() else "_"
	return result.strip_edges().left(70) if not result.is_empty() else "my_configuration"

func _choose_save() -> void:
	if document.is_empty():
		return
	if _form_dirty and not _apply_form():
		return
	if _membership_dirty and not _apply_membership_form():
		return
	var folder := ProjectSettings.globalize_path(PRIVATE_ROOT.path_join(_slug(config_name.text)))
	DirAccess.make_dir_recursive_absolute(folder)
	save_dialog.current_dir = folder
	save_dialog.current_file = "map.json"
	save_dialog.popup_centered_ratio(0.65)

func get_configuration() -> Dictionary:
	var result := document.duplicate(true)
	result["render_triangles_path"] = triangles_path
	result["configuration"] = {"schema": 1, "name": config_name.text.strip_edges(), "source_map": source_map_path,
		"polygons_path": polygons_path, "render_triangles_path": triangles_path,
		"saved_at": Time.get_datetime_string_from_system()}
	if SceneryCache.applies(document):
		result.configuration["scenery_cache"] = {"schema": 1, "ready": scenery_issues.is_empty(),
			"issues": scenery_issues.duplicate(), "manifest_sha256": FileAccess.get_sha256(SceneryCache.MANIFEST)}
	return result

func save_configuration_to(path: String, name: String = "") -> bool:
	if document.is_empty():
		return _fail("Open a scenario before saving a configuration.")
	if _form_dirty and not _apply_form():
		return false
	if _membership_dirty and not _apply_membership_form():
		return false
	var catalog_errors: Array[String] = Metadata.validate_markets(document)
	if not catalog_errors.is_empty():
		return _fail("\n".join(catalog_errors))
	var absolute := ProjectSettings.globalize_path(path).simplify_path()
	var project_directory := ProjectSettings.globalize_path("res://").simplify_path().trim_suffix("/").to_lower()
	var private_directory := ProjectSettings.globalize_path(PRIVATE_ROOT).simplify_path().to_lower()
	var lowered := absolute.to_lower()
	if lowered.begins_with(project_directory + "/") and not lowered.begins_with(private_directory + "/"):
		return _fail("Source project files are protected. Choose editor/configurations or a private folder outside the project.")
	for protected: String in [source_map_path, polygons_path, triangles_path]:
		if not protected.is_empty() and lowered == ProjectSettings.globalize_path(protected).simplify_path().to_lower():
			return _fail("Original scenario and geometry files are protected. Save a private configuration copy.")
	if not name.strip_edges().is_empty():
		config_name.text = name.strip_edges()
	if config_name.text.strip_edges().is_empty():
		return _fail("Give this configuration a name.")
	var folder_error := DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	if folder_error != OK:
		return _fail("Could not create the private configuration folder: " + error_string(folder_error))
	_validate_scenery(true)
	var temporary := absolute + ".tmp"
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return _fail("Could not write configuration: " + error_string(FileAccess.get_open_error()))
	file.store_string(JSON.stringify(get_configuration(), "\t", false))
	file.close()
	var rename_error := DirAccess.rename_absolute(temporary, absolute)
	if rename_error != OK:
		return _fail("Could not finish saving configuration: " + error_string(rename_error))
	configuration_path = ProjectSettings.localize_path(absolute)
	_set_dirty(false)
	status_label.text = "Saved private configuration: " + absolute
	configuration_saved.emit(absolute)
	return true

func play_saved() -> void:
	if document.is_empty():
		return
	if dirty or configuration_path.is_empty():
		var path := configuration_path if not configuration_path.is_empty() else PRIVATE_ROOT.path_join(_slug(config_name.text)).path_join("map.json")
		if not save_configuration_to(path, config_name.text):
			return
	_validate_scenery(true)
	if not scenery_issues.is_empty():
		_fail("Scenery must be rebuilt before playing this configuration.\n" + "\n".join(scenery_issues))
		return
	launch_configuration_requested.emit(configuration_path, polygons_path)

func _set_dirty(value: bool) -> void:
	if _updating:
		return
	dirty = value
	_update_actions()

func _mark_form_dirty() -> void:
	if not _updating and not selected_id.is_empty():
		_form_dirty = true
		_set_dirty(true)

func _update_actions() -> void:
	if undo_button == null:
		return
	undo_button.disabled = undo_stack.is_empty()
	redo_button.disabled = redo_stack.is_empty()
	play_button.disabled = document.is_empty() or not scenery_issues.is_empty()
	apply_button.disabled = selected_id.is_empty()

func _confirm_discard(action: Callable) -> void:
	if not dirty:
		action.call()
		return
	_discard_action = action
	discard_dialog.popup_centered()

func request_back() -> void:
	_confirm_discard(func(): back_requested.emit())

func _fail(message: String) -> bool:
	last_error = message
	if status_label != null:
		status_label.text = message
	return false

func _show_scope() -> void:
	message_dialog.title = "Godot editor — supported tools"
	message_dialog.dialog_text = "Available: province picking/search, displayed names, owner/controller, resources, terrain, vegetation, development and demographics; new country tags with capital/core; adjacent Area assignments, automatic/explicit/unassigned Markets and moving Market centres; Undo/Redo, private configuration copies and launch.\n\nOriginal polygons and backgrounds are preserved. Drawing borders and splitting/merging provinces remain in the original Python editor."
	message_dialog.popup_centered(Vector2i(640, 280))

func _metadata_snapshot() -> Dictionary:
	var result: Dictionary = {}
	for key: String in ["countries", "areas", "market_centres", "market_assignments"]:
		result[key] = document.get(key, {}).duplicate(true)
	var province_fields := {}
	for id: String in document["provinces"]:
		var record: Dictionary = document["provinces"][id]
		var values := {}
		for key: String in METADATA_PROVINCE_FIELDS:
			if record.has(key):
				var value: Variant = record[key]
				values[key] = value.duplicate(true) if value is Dictionary else value
		province_fields[id] = values
	result["provinces"] = province_fields
	return result

func _commit_metadata(before: Dictionary, description: String) -> void:
	var after := _metadata_snapshot()
	for id: String in before["provinces"].keys():
		if before["provinces"][id] == after["provinces"][id]:
			before["provinces"].erase(id)
			after["provinces"].erase(id)
	for key: String in before.keys():
		if before[key] == after[key]:
			before.erase(key)
			after.erase(key)
	undo_stack.append({"kind": "metadata", "before": before, "after": after})
	if undo_stack.size() > 100:
		undo_stack.pop_front()
	redo_stack.clear()
	_form_dirty = false
	_membership_dirty = false
	_sync_metadata()
	_set_dirty(true)
	status_label.text = description + " Save a private configuration to play these changes."

func _restore_metadata(snapshot: Dictionary) -> void:
	for key: String in snapshot:
		if key != "provinces":
			document[key] = snapshot[key].duplicate(true)
	for id: String in snapshot.get("provinces", {}):
		var record: Dictionary = document["provinces"][id]
		var values: Dictionary = snapshot["provinces"][id]
		for key: String in METADATA_PROVINCE_FIELDS:
			if values.has(key):
				var value: Variant = values[key]
				record[key] = value.duplicate(true) if value is Dictionary else value
			else:
				record.erase(key)
	_form_dirty = false
	_membership_dirty = false
	_sync_metadata()

func _sync_metadata() -> void:
	_validate_scenery()
	_updating = true
	map_view.data.provinces = document["provinces"].duplicate(true)
	map_view.data.countries = document["countries"].duplicate(true)
	map_view.data.flag_cache.clear()
	_populate_countries()
	_updating = false
	map_view.refresh_after_metadata_edit()
	if document["provinces"].has(selected_id):
		select_province(selected_id)
	else:
		_reset_inspector()

func add_country(tag: String, name: String, color: String, capital: String, culture: String = "Unknown", religion: String = "Unknown") -> Array[String]:
	if document.is_empty():
		return ["Open a scenario first."]
	if _form_dirty and not _apply_form():
		return [last_error]
	if _membership_dirty and not _apply_membership_form():
		return [last_error]
	var before := _metadata_snapshot()
	var errors: Array[String] = Metadata.add_country(document, tag, name, color, capital, culture, religion)
	if errors.is_empty():
		_commit_metadata(before, "Created " + tag + " and assigned its capital/core.")
	return errors

func set_memberships(provinces: Array, target_area: String, market: String = "automatic", centre: bool = false) -> Array[String]:
	if document.is_empty():
		return ["Open a scenario first."]
	var before := _metadata_snapshot()
	if _area_graph.is_empty():
		_area_graph = Metadata._area_graph(document)
	var errors: Array[String] = Metadata.set_memberships(document, provinces, target_area, market, centre, _area_graph)
	if errors.is_empty():
		_commit_metadata(before, "Updated Area / Market membership.")
	return errors

func _refresh_membership_ui() -> void:
	if area_choice == null or _membership_dirty:
		return
	var previous_update := _updating
	_updating = true
	area_choice.clear()
	market_choice.clear()
	area_ids.clear()
	market_ids = ["automatic", "unassigned"]
	market_choice.add_item("Automatic")
	market_choice.add_item("Unassigned")
	var province: Dictionary = document.get("provinces", {}).get(selected_id, {})
	var valid: bool = not province.is_empty() and not province.get("water", false)
	area_choice.disabled = not valid
	market_choice.disabled = not valid
	market_centre.disabled = not valid
	membership_apply.disabled = not valid
	market_centre.button_pressed = false
	if not valid:
		membership_info.text = "Select a land province with an Area catalogue."
		_updating = previous_update
		return
	var keys: Array = document.get("areas", {}).keys()
	keys.sort()
	for key: String in keys:
		var area: Dictionary = document["areas"][key]
		if str(area.get("region", "")) == str(province.get("region", "")):
			area_ids.append(key)
			area_choice.add_item("%s [%s] (%d/5)" % [str(area.get("name", key)), key, area.get("provinces", []).size()])
	if area_ids.has(str(province.get("area_id", ""))):
		area_choice.select(area_ids.find(str(province["area_id"])))
	else:
		area_choice.select(-1)
	keys = document.get("market_centres", {}).keys()
	keys.sort()
	for key: String in keys:
		var hub: Dictionary = document["market_centres"][key]
		market_ids.append(key)
		market_choice.add_item(str(hub.get("name", key)) + " [" + key + "]")
		if hub.get("province") == selected_id:
			market_centre.button_pressed = true
	var override: Variant = document.get("market_assignments", {}).get(selected_id, "automatic")
	var choice := "unassigned" if override == null else str(override)
	market_choice.select(maxi(0, market_ids.find(choice)))
	var effective := str(province.get("market", ""))
	var hub: Dictionary = document.get("market_centres", {}).get(effective, {})
	membership_info.text = "Region: %s\nEffective Market: %s\nCentre: %s" % [str(province.get("region", "")), str(hub.get("name", "Unassigned")), str(hub.get("province", "—"))]
	membership_apply.disabled = area_ids.is_empty()
	_updating = previous_update

func _mark_membership_dirty() -> void:
	if not _updating and not selected_id.is_empty():
		_membership_dirty = true
		_set_dirty(true)

func _apply_membership_form() -> bool:
	if selected_id.is_empty() or area_choice.selected < 0 or area_choice.selected >= area_ids.size():
		return _fail("Choose a land province with an existing Area.")
	var errors := set_memberships([selected_id], area_ids[area_choice.selected], market_ids[market_choice.selected], market_centre.button_pressed)
	if not errors.is_empty():
		return _fail("\n".join(errors))
	_membership_dirty = false
	return true

func _dominant(values: Dictionary) -> String:
	var keys: Array = values.keys()
	keys.sort()
	var best := "Unknown"
	var amount := -1.0
	for key: String in keys:
		if float(values[key]) > amount:
			best = key
			amount = float(values[key])
	return best

func _open_add_country() -> void:
	if document.is_empty():
		_fail("Open a scenario first.")
		return
	var province: Dictionary = document["provinces"].get(selected_id, {})
	var demographics: Dictionary = province.get("demographics", {})
	var defaults := {"tag": "", "name": "", "color": "#8a7454", "capital": selected_id,
		"primary_culture": _dominant(demographics.get("cultures", {})), "primary_religion": _dominant(demographics.get("religions", {}))}
	for key: String in tag_fields:
		tag_fields[key].text = defaults[key]
	tag_error_label.text = ""
	tag_dialog.popup_centered(Vector2i(490, 530))

func _create_country_from_dialog() -> void:
	var errors := add_country(tag_fields["tag"].text.strip_edges(), tag_fields["name"].text.strip_edges(), tag_fields["color"].text.strip_edges(), tag_fields["capital"].text.strip_edges(), tag_fields["primary_culture"].text.strip_edges(), tag_fields["primary_religion"].text.strip_edges())
	if errors.is_empty():
		tag_dialog.hide()
	else:
		tag_error_label.text = "\n".join(errors)

func _population_field(parent: Control, key: String, caption: String, maximum: float, increment := 1.0) -> void:
	var row := HBoxContainer.new()
	parent.add_child(row)
	var label := _label(row,caption)
	label.size_flags_horizontal = SIZE_EXPAND_FILL
	var counter := SpinBox.new()
	counter.name = key.to_pascal_case()
	counter.max_value = maximum
	counter.step = increment
	counter.custom_minimum_size.x = 135
	row.add_child(counter)
	population_fields[key] = counter
	counter.value_changed.connect(func(_value: float): _mark_form_dirty(); _update_population_total())

func starting_population(province: Dictionary) -> Dictionary:
	var inhabited: bool = province.get("habitable",false) and not province.get("water",false) and not province.get("impassable",false)
	var old: Dictionary = province.get("trade_type_1",{})
	var development: Dictionary = province.get("development",{})
	return {"urban":province.get("urban",old.get("urban",int(_economy_rules.get("initial_urban",2000))+int(development.get("Commerce",0))*1000 if inhabited else 0)),
		"rural":province.get("rural",old.get("rural",int(_economy_rules.get("initial_rural",20000))+int(development.get("Agriculture",0))*1000 if inhabited else 0))}

func _update_population_total() -> void:
	if not is_instance_valid(population_total): return
	population_total.text = "Population: %d (Urban %d / Rural %d)" % [population_fields.urban.value+population_fields.rural.value,population_fields.urban.value,population_fields.rural.value]

func _validate_scenery(recheck_files: bool = false) -> void:
	scenery_issues.clear()
	if not SceneryCache.applies(document):
		if scenery_notice != null: scenery_notice.hide()
		return
	if recheck_files:
		_scenery_file_issues = map_view.data.scenery_check.validate_files()
	scenery_issues.append_array(_scenery_file_issues)
	scenery_issues.append_array(SceneryCache.configuration_issues(document, _scenery_authored))
	if scenery_notice != null:
		scenery_notice.show()
		scenery_notice.text = "Scenery caches: ready" if scenery_issues.is_empty() else "Scenery rebuild required - " + scenery_issues[0]
		scenery_notice.tooltip_text = "Checks run after edits, undo/redo, save and before play. Gameplay-only edits reuse scenery." if scenery_issues.is_empty() else "\n".join(scenery_issues)
		scenery_notice.add_theme_color_override("font_color", Color("#365743") if scenery_issues.is_empty() else Color("#8b3027"))
	if play_button != null: play_button.disabled = not scenery_issues.is_empty()
