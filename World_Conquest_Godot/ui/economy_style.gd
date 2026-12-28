extends RefCounted
## Shared original artwork and theme for the Finance / Trade Routes screens.
## Textures are small, deterministic, cached nine-patches; no frame-time noise.

const INK := Color("#f1e7cb")
const GOLD := Color("#d9ad62")
const POSITIVE := Color("#b4df70")
const NEGATIVE := Color("#e77561")
const MUTED := Color("#aaa998")
const NAVY := Color("#111b22")

static var _cached_theme: Theme
static var _fonts: Dictionary = {}
static var _plates: Dictionary = {}
static var _icons: Dictionary = {}

static func make_theme() -> Theme:
	if _cached_theme != null:
		return _cached_theme
	var theme := Theme.new()
	theme.default_font = _font(false)
	theme.default_font_size = 18
	for type: String in ["Label", "Button", "OptionButton", "MenuButton", "LineEdit", "SpinBox", "CheckBox", "CheckButton", "Tree", "PopupMenu", "RichTextLabel"]:
		for color_type: String in ["font_color", "font_focus_color", "font_hover_color", "font_pressed_color", "font_selected_color", "default_color"]:
			theme.set_color(color_type, type, INK)
		theme.set_color("font_disabled_color", type, Color("#777d78"))
		theme.set_color("font_shadow_color", type, Color(0.0, 0.0, 0.0, 0.75))
		theme.set_constant("shadow_offset_y", type, 1)
	theme.set_color("font_placeholder_color", "LineEdit", MUTED)
	# Shared by Nation Management and its nested pages; content remains scrollable.
	for type: String in ["TabContainer", "TabBar"]:
		for role: String in ["tab_selected", "tab_unselected", "tab_hovered", "tab_disabled", "tab_focus"]:
			theme.set_stylebox(role, type, _plate({"tab_selected":"header", "tab_hovered":"button_hover", "tab_disabled":"disabled", "tab_focus":"button_pressed"}.get(role,"button")))
		for role: String in ["font_selected_color", "font_unselected_color", "font_hovered_color", "font_focus_color"]:
			theme.set_color(role, type, Color.WHITE)
		theme.set_color("font_disabled_color", type, MUTED)
		theme.set_font_size("font_size", type, 14)
	theme.set_stylebox("panel", "TabContainer", _plate("section"))
	theme.set_color("caret_color", "LineEdit", GOLD)
	theme.set_color("selection_color", "LineEdit", Color("#6b5734"))
	for type: String in ["Button", "OptionButton", "MenuButton"]:
		theme.set_stylebox("normal", type, _plate("button"))
		theme.set_stylebox("hover", type, _plate("button_hover"))
		theme.set_stylebox("pressed", type, _plate("button_pressed"))
		theme.set_stylebox("disabled", type, _plate("disabled"))
		theme.set_stylebox("focus", type, _focus())
		theme.set_constant("h_separation", type, 12)
		theme.set_color("icon_normal_color", type, Color.WHITE)
		theme.set_color("icon_hover_color", type, Color.WHITE)
	theme.set_type_variation("EconomyGoldButton", "Button")
	theme.set_stylebox("normal", "EconomyGoldButton", _plate("gold"))
	theme.set_stylebox("hover", "EconomyGoldButton", _plate("gold_hover"))
	theme.set_stylebox("pressed", "EconomyGoldButton", _plate("gold_pressed"))
	for color_type: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
		theme.set_color(color_type, "EconomyGoldButton", Color.WHITE)
	theme.set_color("font_shadow_color", "EconomyGoldButton", Color(1.0, 0.88, 0.56, 0.3))
	for color_type: String in ["icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_focus_color"]:
		theme.set_color(color_type, "EconomyGoldButton", Color("#25291d"))
	theme.set_stylebox("panel", "PanelContainer", _plate("section"))
	theme.set_stylebox("panel", "Panel", _plate("section"))
	theme.set_stylebox("panel", "PopupPanel", _plate("frame"))
	theme.set_stylebox("panel", "PopupMenu", _plate("frame"))
	theme.set_stylebox("hover", "PopupMenu", _plate("alternate"))
	theme.set_constant("v_separation", "PopupMenu", 12)
	theme.set_icon("arrow", "OptionButton", _arrow("down", 18))
	theme.set_icon("updown", "SpinBox", _arrow("updown", 18))
	theme.set_stylebox("normal", "LineEdit", _plate("field"))
	theme.set_stylebox("read_only", "LineEdit", _plate("field"))
	theme.set_stylebox("focus", "LineEdit", _focus())
	theme.set_stylebox("normal", "TextEdit", _plate("field"))
	theme.set_stylebox("focus", "TextEdit", _focus())
	theme.set_color("font_color", "TextEdit", INK)
	theme.set_color("caret_color", "TextEdit", GOLD)
	theme.set_color("default_color", "RichTextLabel", INK)
	theme.set_font("normal_font", "RichTextLabel", _font(false))
	theme.set_font("bold_font", "RichTextLabel", _font(true))
	theme.set_font_size("normal_font_size", "RichTextLabel", 18)
	for type: String in ["HSlider", "VSlider"]:
		theme.set_stylebox("slider", type, _rail(Color("#080f13"), Color("#77745e"), 4))
		theme.set_stylebox("grabber_area", type, _rail(Color("#cca552"), Color("#f0d48b"), 4))
		theme.set_stylebox("grabber_area_highlight", type, _rail(Color("#dfb966"), Color("#ffe7a7"), 4))
		theme.set_icon("grabber", type, _knob(false))
		theme.set_icon("grabber_highlight", type, _knob(true))
		theme.set_icon("grabber_disabled", type, _knob(false))
		theme.set_constant("center_grabber", type, 1)
	for type: String in ["HScrollBar", "VScrollBar"]:
		theme.set_stylebox("scroll", type, _rail(Color("#080e12"), Color("#8b713f"), 7))
		theme.set_stylebox("scroll_focus", type, _focus())
		theme.set_stylebox("grabber", type, _rail(Color("#cba356"), Color("#f6d88c"), 7))
		theme.set_stylebox("grabber_highlight", type, _rail(Color("#e0ba6c"), Color("#ffe7a7"), 7))
		theme.set_stylebox("grabber_pressed", type, _rail(Color("#a98543"), Color("#e7c77f"), 7))
		var vertical := type == "VScrollBar"
		for suffix: String in ["", "_highlight", "_pressed"]:
			theme.set_icon("increment" + suffix, type, _arrow("down" if vertical else "right", 16))
			theme.set_icon("decrement" + suffix, type, _arrow("up" if vertical else "left", 16))
	theme.set_stylebox("panel", "Tree", _plate("field"))
	theme.set_stylebox("focus", "Tree", _focus())
	theme.set_stylebox("selected", "Tree", _plate("alternate"))
	theme.set_stylebox("selected_focus", "Tree", _plate("alternate"))
	theme.set_stylebox("title_button_normal", "Tree", _plate("header"))
	theme.set_stylebox("title_button_hover", "Tree", _plate("button_hover"))
	theme.set_stylebox("title_button_pressed", "Tree", _plate("button_pressed"))
	theme.set_constant("v_separation", "Tree", 8)
	theme.set_constant("h_separation", "Tree", 12)
	theme.set_constant("item_margin", "Tree", 12)
	theme.set_color("guide_color", "Tree", Color(0.35, 0.37, 0.34, 0.3))
	theme.set_color("title_button_color", "Tree", INK)
	theme.set_color("drop_position_color", "Tree", GOLD)
	theme.set_icon("select_arrow", "Tree", _arrow("down", 14))
	theme.set_constant("separation", "VBoxContainer", 10)
	theme.set_constant("separation", "HBoxContainer", 12)
	theme.set_color("font_color", "TooltipLabel", Color.WHITE)
	theme.set_stylebox("panel", "TooltipPanel", _rail(Color("#17212b"), Color("#b4b1a8"), 8))
	for kind: String in ["Button", "MenuButton", "OptionButton", "CheckBox", "CheckButton", "PopupMenu", "EconomyGoldButton"]:
		for state_name: String in ["font_color", "font_focus_color", "font_hover_color", "font_pressed_color"]:
			theme.set_color(state_name, kind, Color.WHITE)
	var widgets = preload("res://ui/imperial_controls.gd")
	widgets.details(theme)
	widgets.lists(theme)
	widgets.window(theme)
	for kind in ["TabBar", "TabContainer"]:
		theme.set_stylebox("tab_selected",kind,_plate("gold"))
		theme.set_color("font_selected_color",kind,Color("#1a180f"))
		theme.set_color("font_hovered_color",kind,Color("#fff0bf"))
		theme.set_constant("h_separation",kind,6)
		theme.set_font("font_selected",kind,_font(true))
	for kind in ["Button","OptionButton","MenuButton"]:
		theme.set_stylebox("hover_pressed",kind,_plate("button_pressed"))
		theme.set_color("font_hover_pressed_color",kind,INK)
		theme.set_color("font_disabled_color",kind,Color("#a1a39a"))
	for role in ["font_color","font_hover_color","font_focus_color","font_pressed_color","font_hover_pressed_color"]:
		theme.set_color(role,"EconomyGoldButton",Color("#201810"))
	theme.set_stylebox("hover_pressed","EconomyGoldButton",_plate("gold_pressed"))
	_cached_theme = theme
	return theme

static func panel(kind: String = "section") -> PanelContainer:
	var result := PanelContainer.new()
	result.theme = make_theme()
	result.add_theme_stylebox_override("panel", _plate(kind))
	return result

static func label(value: String, pixel_size: int = 18, color: Color = INK, bold: bool = false) -> Label:
	var result := Label.new()
	result.text = value
	result.mouse_filter = Control.MOUSE_FILTER_IGNORE
	result.add_theme_font_override("font", _font(bold))
	result.add_theme_font_size_override("font_size", pixel_size)
	result.add_theme_color_override("font_color", color)
	result.add_theme_color_override("font_shadow_color", Color(0.0, 0.0, 0.0, 0.75))
	result.add_theme_constant_override("shadow_offset_y", 1)
	return result

static func button(value: String, emphasized: bool = false, symbol: String = "") -> Button:
	var result := Button.new()
	result.theme = make_theme()
	result.text = value
	result.custom_minimum_size.y = 42
	result.add_theme_font_override("font", _font(true))
	result.add_theme_font_size_override("font_size", 19)
	if emphasized:
		result.theme_type_variation = "EconomyGoldButton"
	if not symbol.is_empty():
		result.icon = _icon_texture(symbol, 30)
	return result

static func icon(symbol: String, size_px: int = 26) -> Control:
	var result := TextureRect.new()
	result.texture = _icon_texture(symbol, size_px)
	result.custom_minimum_size = Vector2.ONE * size_px
	result.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	result.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	result.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return result

static func _font(bold: bool) -> Font:
	if not _fonts.has(bold):
		var font := SystemFont.new()
		font.font_names = PackedStringArray(["Georgia", "DejaVu Serif", "Times New Roman"])
		font.font_weight = 700 if bold else 400
		_fonts[bold] = font
	return _fonts[bold]

static func _plate(kind: String) -> StyleBoxTexture:
	if _plates.has(kind):
		return _plates[kind]
	var top := Color("#202c32")
	var bottom := Color("#10181d")
	var border := Color("#887044")
	var padding := 12
	match kind:
		"frame":
			top = Color("#15232c"); bottom = Color("#0b141a"); border = GOLD; padding = 18
		"section":
			top = Color("#20292b"); bottom = Color("#11191e"); border = Color("#656861")
		"card":
			top = Color("#222b2e"); bottom = Color("#131c20"); border = Color("#a58a56")
		"header":
			top = Color("#2b363b"); bottom = Color("#111c22"); border = GOLD; padding = 10
		"field":
			top = Color("#10181b"); bottom = Color("#090f13"); border = Color("#b28b4b"); padding = 6
		"alternate":
			top = Color("#30383c"); bottom = Color("#252d32"); border = Color("#48504f"); padding = 6
		"button":
			top = Color("#2a3a43"); bottom = Color("#12232c"); border = GOLD; padding = 12
		"button_hover":
			top = Color("#3d5059"); bottom = Color("#21343d"); border = Color("#ffe2a0"); padding = 12
		"button_pressed":
			top = Color("#14232a"); bottom = Color("#1b2b32"); border = Color("#b28c4e"); padding = 12
		"gold":
			top = Color("#d8b366"); bottom = Color("#ad8542"); border = Color("#f8dc91"); padding = 12
		"gold_hover":
			top = Color("#efd18a"); bottom = Color("#c59b50"); border = Color("#ffebb0"); padding = 12
		"gold_pressed":
			top = Color("#a37b38"); bottom = Color("#c69c53"); border = Color("#d9b66d"); padding = 12
		"disabled":
			top = Color("#222a2e"); bottom = Color("#131b20"); border = Color("#5c5b4e")
	var resolution := 64
	var image := Image.create(resolution, resolution, false, Image.FORMAT_RGBA8)
	for y in range(resolution):
		for x in range(resolution):
			var edge := float(mini(mini(x, y), mini(resolution - 1 - x, resolution - 1 - y)))
			var corner := mini(mini(x + y, resolution - 1 - x + y), mini(x + resolution - 1 - y, 2 * (resolution - 1) - x - y))
			edge = minf(edge, (float(corner) - 6.0) * 0.70710678)
			if edge < 0.0:
				image.set_pixel(x, y, Color.TRANSPARENT)
				continue
			var value := top.lerp(bottom, float(y) / (resolution - 1))
			var grain := (float((x * 37 + y * 17 + (x * y) % 19) % 23) / 22.0 - 0.5) * 0.018
			value += Color(grain, grain, grain, 0.0)
			if edge < 1.0:
				value = Color("#080e12")
			elif edge < 2.0:
				value = border.lightened(0.22) if y < resolution / 2 else border.darkened(0.18)
			elif edge < 3.0:
				value = border.darkened(0.43)
			elif edge < 4.0:
				value = Color(0.55, 0.58, 0.55, 0.18).blend(value)
			image.set_pixel(x, y, value)
	var box := StyleBoxTexture.new()
	box.texture = ImageTexture.create_from_image(image)
	for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
		box.set_texture_margin(side, 10.0)
		box.set_content_margin(side, padding)
	_plates[kind] = box
	return box

static func _focus() -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = Color.TRANSPARENT
	box.border_color = Color(0.98, 0.82, 0.47, 0.7)
	box.set_border_width_all(1)
	box.set_corner_radius_all(3)
	return box

static func _rail(fill: Color, rim: Color, width: int) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = fill
	box.border_color = rim
	box.set_border_width_all(1)
	box.set_corner_radius_all(8)
	box.set_content_margin_all(width)
	return box

static func _knob(highlighted: bool) -> Texture2D:
	var key := "knob_hot" if highlighted else "knob"
	if _icons.has(key): return _icons[key]
	var image := Image.create(28, 28, false, Image.FORMAT_RGBA8)
	for y in range(28):
		for x in range(28):
			var distance := Vector2(x - 13.5, y - 13.5).length()
			var color := Color.TRANSPARENT
			if distance <= 12.5:
				color = Color("#4e371c")
				if distance < 11.5: color = Color("#f3d996")
				if distance < 10.0: color = Color("#f0cd78").lerp(Color("#a47732"), float(y) / 27.0)
				if highlighted: color = color.lightened(0.12)
				color.a *= clampf(12.5 - distance, 0.0, 1.0)
			image.set_pixel(x, y, color)
	_icons[key] = ImageTexture.create_from_image(image)
	return _icons[key]

static func _arrow(direction: String, pixels: int) -> Texture2D:
	var key := "arrow_" + direction + str(pixels)
	if _icons.has(key): return _icons[key]
	var path := "M4 10 L9 4 L14 10 L12 12 L9 8 L6 12 Z"
	var rotation: int = {"up": 0, "down": 180, "left": -90, "right": 90}.get(direction, 0)
	var body := '<path d="%s" transform="rotate(%d 9 9)"/>' % [path, rotation]
	var height := pixels
	if direction == "updown":
		height = pixels * 2
		body = '<path d="M4 12 L9 6 L14 12 L12 14 L9 10 L6 14 Z M4 24 L9 30 L14 24 L12 22 L9 26 L6 22 Z"/>'
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 18 %d"><g fill="#d9ad62" stroke="#674822" stroke-width="0.6">%s</g></svg>' % [pixels, height, 36 if direction == "updown" else 18, body]
	return _svg_texture(key, svg)

static func _svg_texture(key: String, svg: String) -> Texture2D:
	var image := Image.new()
	if image.load_svg_from_string(svg) != OK:
		return null
	_icons[key] = ImageTexture.create_from_image(image)
	return _icons[key]

static func _icon_texture(symbol: String, pixels: int) -> Texture2D:
	if symbol == "coins": symbol = "income"
	if symbol == "castle": symbol = "market"
	var key := symbol + str(pixels)
	if _icons.has(key): return _icons[key]
	var body := ""
	match symbol:
		"income", "tax":
			for stack in [[12, 31, 3], [34, 17, 5]]:
				for level in range(stack[2]):
					var y: int = stack[1] + level * 6
					body += '<path d="M%d %d v5 c0 6 20 6 20 0 v-5Z"/><ellipse cx="%d" cy="%d" rx="10" ry="4"/>' % [stack[0], y, stack[0] + 10, y]
		"army":
			body = '<path d="M9 9 L32 26 L54 49 L49 54 L27 31 Z M55 9 L32 26 L10 49 L15 54 L37 31 Z"/><path d="M7 43 L21 57 M43 57 L57 43" fill="none" stroke="#f4d786" stroke-width="4"/><path d="M10 55 L6 59 M54 55 L58 59" fill="none" stroke="#d7ac5d" stroke-width="5"/>'
		"scale":
			body = '<path d="M29 15 h6 v37 h10 l4 5 H15 l4-5 h10Z"/><path d="M10 19 Q32 8 54 19 M32 7 V17" fill="none" stroke="#e9c779" stroke-width="3"/><circle cx="32" cy="8" r="3"/><path d="M13 18 L5 40 H22 Z M51 18 L42 40 H59 Z" fill="none" stroke="#dbb45e" stroke-width="2"/><path d="M4 40 Q13 52 23 40Z M41 40 Q51 52 60 40Z"/>'
		"culture":
			body = '<path d="M5 15 Q18 9 31 16 V53 Q18 46 5 51Z M33 16 Q46 9 59 15 V51 Q46 46 33 53Z"/><path d="M32 17 V54 M10 19 Q20 16 26 20 M10 25 Q20 22 26 26 M38 20 Q47 16 54 19 M38 26 Q47 22 54 25" fill="none" stroke="#8d662f" stroke-width="1.3"/>'
		"development":
			body = '<path d="M21 7 H43 V21 H21Z M9 24 H30 V38 H9Z M34 24 H55 V38 H34Z M3 41 H20 V55 H3Z M24 41 H41 V55 H24Z M45 41 H62 V55 H45Z"/>'
		"diplomacy":
			body = '<path d="M3 19 L12 14 L24 21 L32 17 L42 21 L52 15 L61 22 L53 38 L46 40 L37 52 L29 50 L16 39 L10 40Z"/><path d="M14 24 L26 32 L34 25 L49 39 M20 37 L30 46 M26 34 L38 44 M32 31 L44 39" fill="none" stroke="#795627" stroke-width="2"/>'
		"ship":
			body = '<path d="M6 45 L58 45 L48 57 H17Z M30 8 H33 V44 H30Z M35 13 Q51 15 50 38 H35Z M27 17 Q18 22 15 38 H27Z M7 39 L15 43 L11 48Z"/><path d="M4 59 Q17 63 29 59 Q41 63 60 59" fill="none" stroke="#e5bf70" stroke-width="2"/>'
		"market":
			body = '<path d="M7 29 H20 V55 H7Z M23 16 H41 V55 H23Z M44 29 H57 V55 H44Z M22 16 L32 4 L42 16Z M6 29 L13 19 L21 29Z M43 29 L50 19 L58 29Z"/><path d="M11 35 H16 V41 H11Z M28 22 H35 V31 H28Z M47 35 H53 V41 H47Z M28 44 Q32 38 36 44 V55 H28Z" fill="#3b3526" stroke="none"/>'
		"crate":
			body = '<path d="M7 18 L31 8 L57 18 L32 29Z M7 18 L32 29 V57 L7 45Z M32 29 L57 18 V45 L32 57Z"/><path d="M18 14 L43 24 V51 M43 13 L19 24 V50 M12 24 V43 M38 30 V51 M50 24 V43" fill="none" stroke="#76532a" stroke-width="2"/>'
		_:
			body = '<path d="M32 5 L58 32 L32 59 L6 32Z"/><path d="M32 17 L47 32 L32 47 L17 32Z" fill="none" stroke="#fff0b4" stroke-width="2"/>'
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 64 64"><defs><linearGradient id="gold" x1="0" y1="0" x2="0.4" y2="1"><stop offset="0" stop-color="#ffdf8d"/><stop offset="0.5" stop-color="#d7ae5e"/><stop offset="1" stop-color="#a57732"/></linearGradient></defs><g fill="url(#gold)" stroke="#604621" stroke-width="1.2" stroke-linejoin="round">%s</g></svg>' % [pixels, pixels, body]
	return _svg_texture(key, svg)
