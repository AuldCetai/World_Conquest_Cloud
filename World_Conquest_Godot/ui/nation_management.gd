extends TabContainer
## Lazy pages reuse existing controls without spawning separate top-level menus.
const SECTIONS := ["Country", "Society", "Finance", "Military", "Technology", "Diplomacy", "Estates"]
var app: Control
var target := ""
var bodies: Dictionary = {}
var built: Dictionary = {}
var country_tab := 0
var household_tab := 0

func configure(host: Control, tag: String) -> void:
	app = host
	target = tag
	name = "NationManagementTabs"
	custom_minimum_size = Vector2(700, 420)
	add_theme_font_size_override("font_size", 14)
	for role: String in ["tab_selected", "tab_unselected", "tab_hovered", "tab_disabled"]:
		var box := get_theme_stylebox(role, "TabContainer").duplicate() as StyleBox
		box.content_margin_left = 10
		box.content_margin_right = 10
		add_theme_stylebox_override(role, box)
	for section: String in SECTIONS:
		var scroll := ScrollContainer.new()
		scroll.name = section
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
		add_child(scroll)
		var body := VBoxContainer.new()
		body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(body)
		bodies[section] = body
		if section == "Technology" and host.map_catalog.get("id","") in ["japan_1400","world_1400","north_america"]:
			body.size_flags_vertical = Control.SIZE_EXPAND_FILL
			host.resized.connect(_size_technology)
			tab_changed.connect(func(_index: int): _size_technology())
	tab_changed.connect(func(index: int):
		if SECTIONS[index]=="Diplomacy":
			app._close_battle();app._close_peace();app._diplomacy_was_at_war=app._at_war_with(target)
		populate(SECTIONS[index]))

func _size_technology() -> void:
	if current_tab==SECTIONS.find("Country") and app.map_catalog.get("id","")=="japan_1400":
		var space: Vector2 = app.get_window().get_visible_rect().size - Vector2(90,148)
		custom_minimum_size = space.clamp(Vector2(720,440),Vector2(1120,707))
		return
	if current_tab==SECTIONS.find("Diplomacy") and app.map_catalog.get("id","")=="japan_1400":
		var room: Vector2 = app.get_window().get_visible_rect().size - Vector2(90,148)
		custom_minimum_size = room.clamp(Vector2(710,410),Vector2(855,565))
		return
	if current_tab != SECTIONS.find("Technology"):
		custom_minimum_size = Vector2(700,420)
		return
	var room: Vector2 = app.get_window().get_visible_rect().size - Vector2(84,140)
	custom_minimum_size = room.clamp(Vector2(930,520),Vector2(1440,940))

func show_section(section: String, tag: String = "") -> void:
	if not tag.is_empty() and tag != target:
		target = tag
		invalidate("Diplomacy")
	elif section == "Diplomacy" and built.has("Diplomacy"):
		invalidate("Diplomacy")
	current_tab = SECTIONS.find(section)
	# On first opening Country the tab is already selected, so no change signal fires.
	if app.map_catalog.get("id","") in ["japan_1400","world_1400","north_america"]: _size_technology()
	populate(section)

func invalidate(section: String) -> void:
	built.erase(section)
	for child: Node in bodies[section].get_children():
		if section == "Country":
			country_tab = child.current_tab
			household_tab = child.household_tabs.current_tab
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
			panel.household_tabs.current_tab = household_tab
		"Society": app._open_society(body)
		"Finance": app._open_finance(body)
		"Military": app._open_military(body)
		"Technology": app._open_technology(body)
		"Diplomacy": app._diplomacy(target, body)
		"Estates": app._open_estates(body)

