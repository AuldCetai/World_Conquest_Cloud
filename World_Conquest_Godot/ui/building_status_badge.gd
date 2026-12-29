extends Control
## Retained presentation only; native construction quotes remain authoritative.
const READY := Color(0.12,0.75,0.28,0.27)
const BLOCKED := Color(1.0,0.23,0.20,0.24)
var built := 0
var blocked := false
var complete := false
var counter: Label
var _stamp: Array = []
var _tint := StyleBoxFlat.new()
func _init() -> void:
	name="BuildingStatus"
	mouse_filter=Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	counter=Label.new()
	counter.name="BuiltLevel"
	counter.mouse_filter=Control.MOUSE_FILTER_IGNORE
	counter.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
	counter.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
	counter.add_theme_font_size_override("font_size",12)
	counter.add_theme_color_override("font_color",Color.WHITE)
	var box:=StyleBoxFlat.new()
	box.bg_color=Color("#14251e")
	box.border_color=Color("#e8c67b")
	box.set_border_width_all(1)
	box.set_content_margin_all(2)
	counter.add_theme_stylebox_override("normal",box)
	add_child(counter)
	counter.anchor_left=.5;counter.anchor_right=.5
	counter.offset_top=1;counter.offset_bottom=23
	_tint.set_corner_radius_all(4)
	set_state(0,false,false)
func set_state(level: int, unavailable: bool, at_limit: bool) -> void:
	var stamp: Array=[maxi(0,level),unavailable,at_limit and level>0]
	if stamp==_stamp:return
	_stamp=stamp
	built=maxi(0,level);blocked=unavailable;complete=at_limit and built>0
	counter.visible=built>0
	counter.text=str(built)
	counter.accessibility_name="Completed building levels: "+str(built)
	var width:=maxi(22,8+str(built).length()*8)
	counter.offset_left=25-width;counter.offset_right=25
	_tint.bg_color=READY if complete else BLOCKED
	queue_redraw()
func _draw() -> void:
	if not complete and not blocked:return
	draw_style_box(_tint,Rect2(Vector2.ZERO,size))
