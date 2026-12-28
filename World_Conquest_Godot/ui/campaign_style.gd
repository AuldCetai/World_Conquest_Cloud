extends RefCounted
## Main campaign shell only. The economy windows retain their independent theme.

const Economy = preload("res://ui/economy_style.gd")
const INK := Color("#f1e7cb")
const GOLD := Color("#d9ad62")
const PAPER_INK := Color("#292316")
const PAPER_MUTED := Color("#635841")
const NAVY := Color("#0d1b24")

static var _theme: Theme
static var _parchment: Theme
static var _frames: Dictionary = {}
static var _paper_boxes: Dictionary = {}
static var _manpower_texture: Texture2D

static func make_theme() -> Theme:
	if _theme != null:
		return _theme
	# Deep duplication is intentional: changing the main shell must not mutate
	# shared Finance/Trade StyleBoxes or font colours.
	var result := Economy.make_theme().duplicate(true) as Theme
	result.default_font_size = 17
	for type: String in ["Label", "Button", "MenuButton", "OptionButton", "CheckBox", "CheckButton", "LineEdit", "SpinBox", "Tree", "PopupMenu", "TabContainer", "TabBar"]:
		result.set_font_size("font_size", type, 17)
	result.set_font_size("normal_font_size", "RichTextLabel", 17)
	result.set_font_size("bold_font_size", "RichTextLabel", 17)
	result.set_constant("separation", "HBoxContainer", 8)
	result.set_constant("separation", "VBoxContainer", 7)
	for type: String in ["Button", "MenuButton", "OptionButton"]:
		for state: String in ["normal", "hover", "pressed", "disabled"]:
			var box: StyleBox
			if state == "pressed":
				box = Economy.make_theme().get_stylebox("normal", "EconomyGoldButton").duplicate() as StyleBox
			else:
				box = Economy.make_theme().get_stylebox(state, type).duplicate() as StyleBox
			box.set_content_margin(SIDE_LEFT, 10.0)
			box.set_content_margin(SIDE_RIGHT, 10.0)
			box.set_content_margin(SIDE_TOP, 6.0)
			box.set_content_margin(SIDE_BOTTOM, 6.0)
			result.set_stylebox(state, type, box)
		result.set_stylebox("hover_pressed",type,result.get_stylebox("pressed",type))
		result.set_color("font_hover_pressed_color",type, Color("#17170f"))
		result.set_color("font_pressed_color", type, Color("#17170f"))
		result.set_color("font_hover_color", type, Color.WHITE)
		result.set_constant("h_separation", type, 8)
	for type: String in ["TabContainer", "TabBar"]:
		var selected := Economy.make_theme().get_stylebox("normal", "EconomyGoldButton").duplicate() as StyleBox
		var normal := Economy.make_theme().get_stylebox("normal", "Button").duplicate() as StyleBox
		var hovered := Economy.make_theme().get_stylebox("hover", "Button").duplicate() as StyleBox
		for box: StyleBox in [selected, normal, hovered]:
			box.set_content_margin(SIDE_LEFT, 25.0)
			box.set_content_margin(SIDE_RIGHT, 25.0)
			box.set_content_margin(SIDE_TOP, 8.0)
			box.set_content_margin(SIDE_BOTTOM, 8.0)
		result.set_stylebox("tab_selected", type, selected)
		result.set_stylebox("tab_unselected", type, normal)
		result.set_stylebox("tab_hovered", type, hovered)
		result.set_stylebox("tab_focus", type, result.get_stylebox("focus", "Button"))
		for state: String in ["font_selected_color", "font_unselected_color", "font_hovered_color", "font_focus_color"]:
			result.set_color(state, type, INK)
		result.set_color("font_disabled_color", type, Color("#79796b"))
		result.set_color("font_outline_color", type, Color("#151b1c"))
		result.set_constant("outline_size", type, 0)
		result.set_color("font_selected_color", type, Color("#211b10"))
		result.set_constant("side_margin", type, 4)
	result.set_stylebox("panel", "TabContainer", _frame_box("map"))
	result.set_stylebox("panel", "PanelContainer", _frame_box("strip"))
	result.set_stylebox("panel", "Panel", _frame_box("strip"))
	_theme = result
	return result

static func frame(kind: String) -> PanelContainer:
	var result := PanelContainer.new()
	result.theme = make_theme()
	result.add_theme_stylebox_override("panel", _frame_box(kind).duplicate() as StyleBox)
	return result

static func dialog_theme(light_theme: Theme = null) -> Theme:
	var result := (parchment_theme() if light_theme == null else light_theme).duplicate(true) as Theme
	var panel := _paper_box(true).duplicate() as StyleBox if light_theme == null else light_theme.get_stylebox("panel", "PanelContainer").duplicate() as StyleBox
	for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]: panel.set_content_margin(side, 12.0)
	result.set_stylebox("panel", "AcceptDialog", panel)
	var border := StyleBoxFlat.new()
	border.bg_color = NAVY if light_theme == null else Color("#cec5b6")
	border.border_color = GOLD if light_theme == null else Color("#78634c")
	border.set_border_width_all(2)
	border.set_corner_radius_all(3)
	border.set_expand_margin(SIDE_TOP, 30.0)
	for side in [SIDE_LEFT, SIDE_RIGHT, SIDE_BOTTOM]: border.set_expand_margin(side, 4.0)
	border.set_content_margin(SIDE_TOP, 30.0)
	for side in [SIDE_LEFT, SIDE_RIGHT, SIDE_BOTTOM]: border.set_content_margin(side, 6.0)
	result.set_stylebox("embedded_border", "Window", border)
	result.set_stylebox("embedded_unfocused_border", "Window", border)
	result.set_color("title_color", "Window", INK if light_theme == null else PAPER_INK)
	result.set_font("title_font", "Window", result.default_font)
	result.set_font_size("title_font_size", "Window", 18)
	return result

static func parchment_theme() -> Theme:
	if _parchment != null:
		return _parchment
	var result := make_theme().duplicate(true) as Theme
	for type: String in ["Label", "RichTextLabel", "Tree", "LineEdit", "TextEdit", "SpinBox", "CheckBox", "CheckButton"]:
		result.set_color("font_color", type, PAPER_INK)
		result.set_color("font_focus_color", type, PAPER_INK)
		result.set_color("font_hover_color", type, PAPER_INK)
		result.set_color("font_shadow_color", type, Color.TRANSPARENT)
		result.set_color("font_disabled_color", type, PAPER_MUTED)
	result.set_color("default_color", "RichTextLabel", PAPER_INK)
	result.set_color("font_placeholder_color", "LineEdit", PAPER_MUTED)
	result.set_color("caret_color", "LineEdit", PAPER_INK)
	result.set_color("caret_color", "TextEdit", PAPER_INK)
	result.set_color("selection_color", "LineEdit", Color("#b69b63"))
	result.set_stylebox("panel", "TabContainer", _paper_box(true))
	result.set_stylebox("panel", "PanelContainer", _paper_box(false))
	result.set_stylebox("panel", "Panel", _paper_box(false))
	result.set_stylebox("normal", "LineEdit", _paper_box(false))
	result.set_stylebox("read_only", "LineEdit", _paper_box(false))
	result.set_stylebox("normal", "TextEdit", _paper_box(false))
	result.set_stylebox("panel", "Tree", _paper_box(false))
	result.set_color("guide_color", "Tree", Color("#a38d63"))
	result.set_color("font_selected_color", "Tree", INK)
	var divider := StyleBoxLine.new()
	divider.color = Color("#9c8b65")
	divider.thickness = 1
	result.set_stylebox("separator", "HSeparator", divider)
	var vertical := divider.duplicate() as StyleBoxLine
	vertical.vertical = true
	result.set_stylebox("separator", "VSeparator", vertical)
	for kind: String in ["Button", "MenuButton", "OptionButton", "CheckBox", "CheckButton", "PopupMenu", "EconomyGoldButton"]:
		for state_name: String in ["font_color", "font_focus_color", "font_hover_color", "font_pressed_color"]:
			result.set_color(state_name, kind, Color.WHITE)
	result.set_color("font_color", "TooltipLabel", Color.WHITE)
	preload("res://ui/imperial_controls.gd").lists(result,true)
	for kind in ["Button","MenuButton","OptionButton"]:
		result.set_color("font_pressed_color",kind,Color("#1b160d"))
	for role in ["font_color","font_hover_color","font_focus_color","font_pressed_color"]:
		result.set_color(role,"EconomyGoldButton",Color("#211b10"))
	_parchment = result
	return result

static func icon(symbol: String, size_px: int = 26) -> Control:
	if symbol == "manpower":
		if _manpower_texture == null:
			var image := Image.new()
			var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><defs><linearGradient id="gold" x1="0" y1="0" x2="0.3" y2="1"><stop offset="0" stop-color="#ffe1a0"/><stop offset="0.5" stop-color="#dbb05f"/><stop offset="1" stop-color="#a57732"/></linearGradient></defs><g fill="url(#gold)" stroke="#694820" stroke-width="1.2" stroke-linejoin="round"><circle cx="13" cy="22" r="6"/><circle cx="51" cy="22" r="6"/><path d="M3 52 V38 Q3 30 13 30 Q23 30 23 38 V52Z M41 52 V38 Q41 30 51 30 Q61 30 61 38 V52Z"/><circle cx="32" cy="14" r="7"/><path d="M19 54 V35 Q19 25 32 25 Q45 25 45 35 V54Z"/></g><path d="M26 35 V51 M38 35 V51 M9 38 V49 M55 38 V49" fill="none" stroke="#f1d081" stroke-width="1.5" opacity="0.7"/></svg>'
			if image.load_svg_from_string(svg) == OK:
				_manpower_texture = ImageTexture.create_from_image(image)
		var result := TextureRect.new()
		result.texture = _manpower_texture
		result.custom_minimum_size = Vector2.ONE * size_px
		result.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		result.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		result.mouse_filter = Control.MOUSE_FILTER_IGNORE
		return result
	return Economy.icon(symbol, size_px)

static func _frame_box(kind: String) -> StyleBox:
	if _frames.has(kind):
		return _frames[kind]
	var result := Economy.make_theme().get_stylebox("panel", "PopupPanel").duplicate() as StyleBox
	var horizontal := 11.0
	var vertical := 6.0
	if kind == "map":
		horizontal = 3.0
		vertical = 3.0
	elif kind == "status":
		horizontal = 12.0
		vertical = 7.0
	result.set_content_margin(SIDE_LEFT, horizontal)
	result.set_content_margin(SIDE_RIGHT, horizontal)
	result.set_content_margin(SIDE_TOP, vertical)
	result.set_content_margin(SIDE_BOTTOM, vertical)
	_frames[kind] = result
	return result

static func _paper_box(bordered: bool) -> StyleBoxTexture:
	if _paper_boxes.has(bordered):
		return _paper_boxes[bordered]
	var resolution := 64
	var image := Image.create(resolution, resolution, false, Image.FORMAT_RGBA8)
	for y in range(resolution):
		for x in range(resolution):
			var grain := (float((x * 37 + y * 17 + x * y % 19) % 23) / 22.0 - 0.5) * 0.025
			var color := Color("#e9dfc6").lerp(Color("#d7c8a9"), float(y) / (resolution - 1))
			color += Color(grain, grain * 0.9, grain * 0.7, 0.0)
			if bordered:
				var edge := mini(mini(x, y), mini(resolution - 1 - x, resolution - 1 - y))
				if edge == 0: color = Color("#182127")
				elif edge == 1: color = GOLD
				elif edge == 2: color = Color("#7b6037")
				elif edge == 3: color = Color("#fff0cd")
			image.set_pixel(x, y, color)
	var box := StyleBoxTexture.new()
	box.texture = ImageTexture.create_from_image(image)
	for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
		box.set_texture_margin(side, 7.0)
		box.set_content_margin(side, 9.0 if bordered else 4.0)
	_paper_boxes[bordered] = box
	return box

static func white_tooltip(control: Control) -> void:
	control.modulate = Color.WHITE
	control.add_theme_color_override("font_color", Color.WHITE)
	control.add_theme_color_override("default_color", Color.WHITE)
	for child: Node in control.get_children():
		if child is Control: white_tooltip(child)
