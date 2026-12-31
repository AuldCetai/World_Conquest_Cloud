extends TabContainer
## Lazy pages reuse existing controls without spawning separate top-level menus.
const SYMBOLS := ["castle","culture","income","army","development","diplomacy","scale"]
const SECTIONS := ["Country", "Society", "Finance", "Military", "Technology", "Diplomacy", "Estates"]
var app: Control
var target := ""
var bodies: Dictionary = {}
var built: Dictionary = {}
var country_tab := 0

func configure(host: Control, tag: String) -> void:
	app = host
	target = tag
	name = "NationManagementTabs"
	theme = preload("res://ui/economy_style.gd").make_theme()
	custom_minimum_size = Vector2(700, 420)
	add_theme_font_size_override("font_size", 14)
	add_theme_color_override("icon_selected_color", Color("#35281c"))
	for role: String in ["tab_selected", "tab_unselected", "tab_hovered", "tab_disabled"]:
		var box := get_theme_stylebox(role, "TabContainer").duplicate() as StyleBox
		box.content_margin_left = 10
		box.content_margin_right = 10
		add_theme_stylebox_override(role, box)
	for section: String in SECTIONS:
		var scroll := ScrollContainer.new()
		scroll.name = section
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
		scroll.follow_focus = true
		add_child(scroll)
		var index := SECTIONS.find(section)
		set_tab_icon(index,preload("res://ui/economy_style.gd")._icon_texture(SYMBOLS[index],18))
		var body := VBoxContainer.new()
		body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(body)
		bodies[section] = body
		if section=="Military":body.size_flags_vertical=Control.SIZE_EXPAND_FILL
		if section == "Technology" and host.map_catalog.get("id","") == "japan_1400":
			body.size_flags_vertical = Control.SIZE_EXPAND_FILL
			host.resized.connect(_size_technology)
			tab_changed.connect(func(_index: int): _size_technology())
	tab_changed.connect(func(index: int):
		if SECTIONS[index]=="Diplomacy":
			app._close_battle();app._close_peace();app._diplomacy_was_at_war=app._at_war_with(target)
		populate(SECTIONS[index]))

func _size_technology() -> void:
	custom_minimum_size = Vector2(700,420)
	if is_instance_valid(app._nation_dialog):
		app._nation_dialog.set_meta("fixed_content_size", Vector2(1120,740))

func show_section(section: String, tag: String = "") -> void:
	if not tag.is_empty() and tag != target:
		target = tag
		invalidate("Diplomacy")
	elif section == "Diplomacy" and built.has("Diplomacy"):
		invalidate("Diplomacy")
	current_tab = SECTIONS.find(section)
	# On first opening Country the tab is already selected, so no change signal fires.
	if app.map_catalog.get("id","")=="japan_1400": _size_technology()
	populate(section)

func invalidate(section: String) -> void:
	built.erase(section)
	for child: Node in bodies[section].get_children():
		if section == "Country":
			country_tab = child.current_tab
		bodies[section].remove_child(child)
		child.queue_free()

func populate(section: String) -> void:
	if built.has(section): return
	app._after_day(self, _populate_ready.bind(section))

func _populate_ready(section: String) -> void:
	if is_queued_for_deletion() or SECTIONS[current_tab] != section: return
	if built.has(section): return
	built[section] = true
	var body: VBoxContainer = bodies[section]
	match section:
		"Country":
			var panel := preload("res://ui/country_panel.gd").new(); body.add_child(panel); panel.configure(app)
			panel.current_tab = country_tab
		"Society": app._open_society(body)
		"Finance": app._open_finance(body)
		"Military": app._open_military(body)
		"Technology": app._open_technology(body)
		"Diplomacy": app._diplomacy(target, body)
		"Estates": app._open_estates(body)

