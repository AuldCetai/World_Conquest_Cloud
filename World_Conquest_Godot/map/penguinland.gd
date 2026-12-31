extends Node2D
## A cartographic inscription only. No selectable territory or fictitious owner.
const FACE: Font = preload("res://Assets/fonts/Sekuya-Regular.ttf")
const NAME := "PENGUINLAND"
const INK_RECT := Rect2(-3610, 17420, 8610, 1240)

func set_chart(view: Rect2, zoom: float) -> void:
	visible = zoom < .56 and view.intersects(INK_RECT)
	if visible:
		modulate.a = 1.0 - smoothstep(.19, .56, zoom)

func _draw() -> void:
	for i in NAME.length():
		var u := i / 5.0 - 1.0
		var point := Vector2(700. + u * 3940., 18050. + u * u * 310.)
		draw_set_transform(point, atan(.1574 * u), Vector2(3.6,3.6))
		var pos := Vector2(-FACE.get_string_size(NAME[i],HORIZONTAL_ALIGNMENT_LEFT,-1,128).x * .5,46.)
		draw_string(FACE,pos + Vector2(0,2.4),NAME[i],HORIZONTAL_ALIGNMENT_LEFT,-1,128,Color(1.,.98,.88,.34))
		draw_string(FACE,pos,NAME[i],HORIZONTAL_ALIGNMENT_LEFT,-1,128,Color(.085,.20,.27,.32))
	draw_set_transform(Vector2.ZERO)
