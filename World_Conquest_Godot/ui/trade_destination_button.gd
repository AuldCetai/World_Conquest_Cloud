extends Button
## Build the coloured forecast only when Godot opens this destination's tooltip.
const View = preload("res://ui/trade_route_view.gd")
const Style = preload("res://ui/economy_style.gd")
var forecast: Dictionary = {}

func _init() -> void:
	custom_minimum_size.y = 42
	theme = Style.make_theme()
	add_theme_font_override("font", Style._font(true))
	add_theme_font_size_override("font_size", 19)

func _make_custom_tooltip(_for_text: String) -> Object:
	return preload("res://ui/tooltip_numbers.gd").panel(View.potential_control(forecast))
