extends RefCounted
const INK := Color("#0c1a17")
const GOLD := Color("#f0c675")
const IVORY := Color("#f7efd8")
const MUTED := Color("#afbdae")
static var _serif: SystemFont

static func serif() -> SystemFont:
	if _serif == null:
		_serif = SystemFont.new()
		_serif.font_names = PackedStringArray(["Georgia", "Cambria", "Times New Roman"])
		_serif.font_weight = 650
	return _serif

static func plate(bg: String, edge: String, width: int = 1, pad: int = 0) -> StyleBoxFlat:
	var p := StyleBoxFlat.new()
	p.bg_color = Color(bg)
	p.border_color = Color(edge)
	p.set_border_width_all(width)
	p.set_corner_radius_all(4)
	p.set_content_margin_all(pad)
	return p

static func make() -> Theme:
	var t := Theme.new()
	var face := SystemFont.new()
	face.font_names = PackedStringArray(["Segoe UI","Arial"])
	face.font_weight = 550
	t.default_font = face
	t.default_font_size = 18
	t.set_color("font_color","Label",IVORY)
	for part in ["Button","OptionButton","CheckButton","CheckBox","PopupMenu","TabContainer"]:
		for state in ["font_color","font_focus_color","font_pressed_color","font_selected_color","font_hover_color","font_hover_pressed_color"]:
			t.set_color(state,part,GOLD if state in ["font_hover_color","font_selected_color","font_focus_color"] else IVORY)
		t.set_color("font_disabled_color",part,Color("#8b978c"))
		t.set_stylebox("normal",part,plate("#182c24","#766c48",1,7))
		t.set_stylebox("hover",part,plate("#25392d","#d3b46d",1,7))
		t.set_stylebox("pressed",part,plate("#3b3a23","#f1c672",1,7))
		t.set_stylebox("focus",part,plate("#00000000","#edd080",2,7))
		t.set_stylebox("disabled",part,plate("#13201b","#454b38",1,7))
	t.set_stylebox("panel","PopupMenu",plate("#10211c","#9f8a58",1,6))
	t.set_stylebox("hover","PopupMenu",plate("#37442c","#c5ad70",1,5))
	t.set_stylebox("panel","TooltipPanel",plate("#0a1915","#ac955d",1,8))
	t.set_color("font_color","TooltipLabel",IVORY)
	t.set_font_size("font_size","TooltipLabel",16)
	preload("res://ui/imperial_controls.gd").details(t)
	preload("res://ui/imperial_controls.gd").window(t)
	preload("res://ui/imperial_controls.gd").lists(t)
	return t

static func label(parent: Node, title: String, px: int = 18, ink: Color = IVORY, heading: bool = false) -> Label:
	var l := Label.new()
	l.text = title
	l.add_theme_font_size_override("font_size",px)
	l.add_theme_color_override("font_color",ink)
	if heading: l.add_theme_font_override("font",serif())
	parent.add_child(l)
	return l
