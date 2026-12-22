extends RefCounted
## Observer-filtered army standards. All dimensions are in screen pixels.
const EDGE := Color("#d3ae68")
const IVORY := Color("#fff3d4")
const INK := Color("#090f15")
const GILT := Color("#ffde87")
const DAYS_SIZE := 14
var face := SystemFont.new()

func _init() -> void:
	face.font_names = PackedStringArray(["Segoe UI","Arial"])
	face.font_weight = 700
	face.hinting = TextServer.HINTING_LIGHT

func dimensions(caption: String, eta: String, pixels: int) -> Vector2:
	caption=preload("res://ui/localization.gd").text(caption)
	eta=preload("res://ui/localization.gd").text(eta)
	var width := ceilf(face.get_string_size(caption,HORIZONTAL_ALIGNMENT_LEFT,-1,pixels).x)
	var extra := 0. if eta.is_empty() else ceilf(face.get_string_size(eta,HORIZONTAL_ALIGNMENT_LEFT,-1,DAYS_SIZE).x)+26.
	return Vector2(maxf(width,27.) + 47. + (pixels-15)*3.,extra)

func _plate(canvas: Control, rect: Rect2, lacquer: Color, edge: Color, selected: bool) -> void:
	var a := rect.position
	var b := rect.end
	var corners := PackedVector2Array([a+Vector2(4,0),Vector2(b.x-5,a.y),Vector2(b.x,a.y+5),
		b-Vector2(0,5),b-Vector2(5,0),Vector2(a.x+4,b.y),Vector2(a.x,b.y-4),a+Vector2(0,4)])
	var high := lacquer.lightened(.11)
	var low := lacquer.darkened(.50)
	canvas.draw_polygon(corners,PackedColorArray([high,high,lacquer,low,low,low,low,lacquer]))
	corners.append(corners[0])
	canvas.draw_polyline(corners,INK,5.5 if selected else 3.6,true)
	canvas.draw_polyline(corners,GILT if selected else edge,2.4 if selected else 1.15,true)
	canvas.draw_line(a+Vector2(5,2),Vector2(b.x-5,a.y+2),Color(1,.95,.72,.24))
	if selected:
		canvas.draw_line(a+Vector2(5,-.5),Vector2(b.x-5,a.y-.5),IVORY,1.)
		for x in [a.x,b.x]:
			var center := Vector2(x,rect.get_center().y)
			canvas.draw_colored_polygon(PackedVector2Array([center+Vector2(-4,0),center+Vector2(0,-6),center+Vector2(4,0),center+Vector2(0,6)]),GILT)
			canvas.draw_circle(center,1.65,INK)

func _text(canvas: Control,text: String,rect: Rect2,pixels: int,colour: Color) -> void:
	text=preload("res://ui/localization.gd").text(text)
	var y := rect.position.y+(rect.size.y+face.get_ascent(pixels)-face.get_descent(pixels))*.5
	canvas.draw_string(face,Vector2(rect.position.x,roundf(y)),text,HORIZONTAL_ALIGNMENT_CENTER,rect.size.x,pixels,colour)

func _standard(canvas: Control, owner: String, cloth: Rect2, trim: Color) -> void:
	var flag: Texture2D = canvas.data.flag(owner)
	canvas.draw_rect(cloth.grow(1.),INK)
	if flag == null:
		canvas.draw_rect(cloth,canvas.data.country_color(owner))
	else:
		var source := Rect2(Vector2.ZERO,flag.get_size())
		# Omit the tiny lettering at the foot of the old Japanese flags.
		if source.size==Vector2(240,160) and owner.begins_with("J"):
			source = Rect2(26.,5.,188.,128.)
		canvas.draw_texture_rect_region(flag,cloth,source)
	var top := cloth.position-Vector2(1.,.5)
	canvas.draw_line(top,top+Vector2(cloth.size.x+2.,0),trim,1.)
	canvas.draw_line(top+Vector2(0,cloth.size.y+1.),cloth.end+Vector2(1.,.5),trim.darkened(.15),1.)

func paint(canvas: Control, record: Dictionary, allegiance: Color) -> void:
	var rect: Rect2 = record.body_rect
	rect.position = rect.position.round()
	var lacquer := Color("#0c443e") if record.own else Color("#163b55") if record.friendly else Color("#791e24") if record.hostile else Color("#182432")
	var trim := GILT if record.selected else allegiance
	_plate(canvas,rect,lacquer,trim,record.selected)
	var cloth := Rect2(rect.position+Vector2(5,4),Vector2(roundf((rect.size.y-8.)*1.5),rect.size.y-8.))
	_standard(canvas,record.owner,cloth,trim)
	var count := Rect2(Vector2(cloth.end.x+4.,rect.position.y),Vector2(rect.end.x-cloth.end.x-9.,rect.size.y))
	if record.detailed: count.size.y -= 5.
	_text(canvas,record.caption,count,record.font_size,IVORY if record.detailed else Color("#ded7c7"))
	if record.detailed:
		var bar := Rect2(Vector2(count.position.x,rect.end.y-7.),Vector2(count.size.x,3.))
		canvas.draw_rect(bar.grow(1.),INK)
		canvas.draw_rect(bar,Color("#4c4844"))
		var morale := clampf(float(record.army.get("morale",1.)),0.,1.)
		var fill := Color("#ff785a").lerp(Color("#ffe682"),morale*2.) if morale<.5 else Color("#ffe682").lerp(Color("#86edb0"),morale*2.-1.)
		bar.size.x = roundf(bar.size.x*morale)
		if bar.size.x>0: canvas.draw_rect(bar,fill)
	var eta: Rect2 = record.eta_rect
	if not eta.has_area(): return
	eta.position = eta.position.round()
	_plate(canvas,eta,Color("#12212b"),trim,false)
	var at := Vector2(eta.position.x+9.,eta.get_center().y)
	if record.travel.get("paused",false):
		for d in [-2.,2.]: canvas.draw_line(at+Vector2(d,-5),at+Vector2(d,5),GILT,2.)
	else:
		var sign_x := -1. if record.travel.get("returning",false) else 1.
		for dx in [-3.,1.]:
			canvas.draw_polyline(PackedVector2Array([at+Vector2(dx*sign_x,-4),at+Vector2((dx+3.)*sign_x,0),at+Vector2(dx*sign_x,4)]),trim,1.75,true)
	_text(canvas,record.eta_text,eta.grow_individual(-13,0,-2,0),DAYS_SIZE,IVORY)
	if not record.route_points.is_empty():
		var extent := eta.size.x-10.
		var first := Vector2(eta.position.x+5.,eta.end.y-3.)
		canvas.draw_line(first,first+Vector2(extent,0),INK,2.)
		canvas.draw_line(first,first+Vector2(extent*record.progress,0),allegiance,2.)
