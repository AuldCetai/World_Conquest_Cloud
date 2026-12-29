extends RefCounted
const GOLD := Color("#d9b768")
const IVORY := Color("#eee0b7")
const JADE := Color("#102826")
const MUTED := Color("#a59d82")
static func plate(bg: Color = JADE, rim: Color = GOLD, width: int = 1) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = bg
	style.border_color = rim
	style.set_border_width_all(width)
	style.set_corner_radius_all(3)
	style.set_content_margin_all(9)
	return style
static func theme_for_court() -> Theme:
	var theme := preload("res://ui/campaign_style.gd").make_theme().duplicate(true) as Theme
	theme.default_font_size = 20
	for type: String in ["Button", "MenuButton", "LineEdit"]:
		for role: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
			theme.set_color(role, type, IVORY)
		theme.set_color("font_disabled_color", type, MUTED)
		theme.set_stylebox("normal", type, plate())
		theme.set_stylebox("hover", type, plate(Color("#24403a")))
		theme.set_stylebox("pressed", type, plate(Color("#334a35"), GOLD, 2))
		theme.set_stylebox("disabled", type, plate(Color("#142520"), Color("#706846")))
		theme.set_font_size("font_size", type, 20)
	theme.set_color("font_color", "Label", IVORY)
	theme.set_color("font_color", "TooltipLabel", Color.WHITE)
	return theme
