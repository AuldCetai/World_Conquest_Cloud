extends Control
var values: Dictionary
var axes: Array
var labels: Array[String] = []

func configure(data: Dictionary, definitions: Array) -> void:
	values = data; axes = definitions
	labels.clear()
	for axis: Dictionary in axes: labels.append(str(axis.positive))
	for axis: Dictionary in axes: labels.append(str(axis.negative))
	custom_minimum_size = Vector2(640, 330)
	tooltip_text = "Five tiers in each direction. Opposing poles share an axis; laws shift the active position. Neutral is the centre.\nColonizing power per tier: Free Market +8%, Modernization +6%, Free Subjects +4%."
	queue_redraw()

func _draw() -> void:
	if axes.size()!=4 or labels.size()!=8:return
	var center := size / 2
	var radius := minf(size.x*0.29, size.y*0.30)
	var font := ThemeDB.fallback_font
	for tier in range(1,6):
		var points := PackedVector2Array()
		for i in 9: points.append(center+Vector2.from_angle(-PI/2+i*TAU/8)*radius*(0.15+0.85*tier/5.0))
		draw_polyline(points,Color("#a38b67"),1.0,true)
	var data := PackedVector2Array()
	for i in 8:
		var ray := Vector2.from_angle(-PI/2+i*TAU/8)
		draw_line(center,center+ray*radius,Color("#b9a784"),1,true)
		var value := float(values.get(str(axes[i%4].id),0))*(1 if i<4 else -1)
		data.append(center+ray*radius*(0.15+0.85*maxf(0,value)/5.0))
		var position := center+ray*(radius+27)-Vector2(76,12)
		draw_multiline_string(font,position,labels[i],HORIZONTAL_ALIGNMENT_CENTER,152,16,-1,get_theme_color("font_color","Label"))
		if value>0: draw_circle(data[-1],4,Color("#645329"))
	if data.size()==8:
		draw_colored_polygon(data,Color(0.34,0.5,0.4,0.25))
		var border := data.duplicate(); border.append(border[0]); draw_polyline(border,Color("#49725c"),2,true)
	draw_circle(center,3,Color("#5b4b30"))
