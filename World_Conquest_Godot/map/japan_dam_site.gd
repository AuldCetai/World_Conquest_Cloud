extends Node2D
## Static map artwork. Godot retains the draw list until the project changes.
const VARIANTS := ["779951","719650","93ac59","65945d","9caa50","559174","729851","93ab58"]
const GOLD := Color("ffe28c")
var _plan: Dictionary
var _dam := false
var _rice := 0
var _preview := false

func update_plan(plan: Dictionary, dam: bool, rice: int, previewing: bool) -> void:
	if not _plan.is_empty() and _dam == dam and _rice == rice and _preview == previewing: return
	_plan = plan
	_dam = dam
	_rice = clampi(rice,0,plan.fields.size())
	_preview = previewing
	queue_redraw()

func _points(raw: Array) -> PackedVector2Array:
	var pts := PackedVector2Array()
	for xy: Array in raw:
		pts.append(Vector2(xy[0],xy[1]))
	return pts

func _ring(poly: PackedVector2Array) -> PackedVector2Array:
	var ring := poly.duplicate()
	ring.append(poly[0])
	return ring

func _draw() -> void:
	var wall := _points(_plan.dam)
	var flow := Vector2(_plan.flow[0],_plan.flow[1])
	var pool := _points(_plan.pool)
	if _dam:
		_reservoir(pool)
		for index in _rice:
			_canal(_points(_plan.fields[index].canal),pool)
		for index in _rice:
			_paddy(_points(_plan.fields[index].plot),index)
		_weir(wall[0],wall[1],flow)
	if _preview:
		if not _dam:
			draw_colored_polygon(pool,Color("68e2ff54"))
			draw_polyline(_ring(pool),Color("8ce5f7"),.11,true)
			draw_line(wall[0],wall[1],Color("29231cbb"),.63,true)
			draw_dashed_line(wall[0],wall[1],GOLD,.33,.32)
		if _rice < _plan.fields.size():
			var next: Dictionary = _plan.fields[_rice]
			var parcel := _points(next.plot)
			draw_polyline(_points(next.canal),Color("aeebf7"),.1,true)
			draw_colored_polygon(parcel,Color("ffcc4258"))
			draw_polyline(_ring(parcel),Color("362d1b"),.19,true)
			draw_polyline(_ring(parcel),GOLD,.095,true)

func _reservoir(pool: PackedVector2Array) -> void:
	# The survey stores two banks in opposite order. Leave the river
	# inlet open so bank highlights never run across the water.
	var seam := pool.size() >> 1
	var banks := [pool.slice(0,seam),pool.slice(seam)]
	var water := PackedVector2Array()
	water.resize(pool.size())
	water.fill(Vector2(0,-64))
	for shore: PackedVector2Array in banks:
		draw_polyline(shore,Color("27362e56"),.40,true)
		draw_polyline(shore,Color("796c46"),.32,true)
		draw_polyline(shore,Color("b1a46b"),.21,true)
	draw_colored_polygon(pool,Color("397d89"),water)
	for shore: PackedVector2Array in banks:
		draw_polyline(shore,Color("86c0aa"),.105,true)
		for j in range(1,shore.size()-2,4):
			draw_line(shore[j],shore[j+1],Color("d4e4b7c8"),.052,true)

func _canal(canal: PackedVector2Array, pool: PackedVector2Array) -> void:
	var intake := Geometry2D.is_point_in_polygon(canal[0],pool)
	var direction := canal[0].direction_to(canal[1])
	if intake:
		for i in pool.size():
			var edge = Geometry2D.segment_intersects_segment(canal[0],canal[1],pool[i-1],pool[i])
			if edge != null:
				canal[0] = edge - direction*.1
				break
	draw_polyline(canal,Color("524925"),.29,true)
	draw_polyline(canal,Color("4a8d91"),.19,true)
	draw_polyline(canal,Color("9dd5c4"),.065,true)
	if intake:
		for side: int in [-1,1]:
			var p := canal[0]+direction.orthogonal()*.125*side
			draw_line(p,p+direction*.31,Color("614627"),.095,true)
			draw_line(p,p+direction*.31,Color("e2be86"),.04,true)

func _paddy(plot: PackedVector2Array, index: int) -> void:
	var ring := _ring(plot)
	var axis := Vector2.ZERO
	for i in plot.size():
		var side := ring[i+1]-ring[i]
		if side.length_squared()>axis.length_squared(): axis = side
	var uv := PackedVector2Array()
	for p in plot: uv.append((p-plot[0]).rotated(-axis.angle())+Vector2(0,64))
	draw_colored_polygon(plot,Color(VARIANTS[index%VARIANTS.size()]),uv)
	draw_polyline(ring,Color("524c28"),.149,true)
	draw_polyline(ring,Color("c8b96d"),.074,true)
	draw_line(plot[0].lerp(plot[2],.067),plot[1].lerp(plot[3],.067),Color("bbe6b88c"),.045,true)

func _weir(a: Vector2, b: Vector2, flow: Vector2) -> void:
	var span := a.distance_to(b)
	var axis := a.direction_to(b)
	var mid := (a+b)*.5
	# Timber crest on masonry, with the spillway facing downriver.
	draw_line(a+flow*.14,b+flow*.14,Color("273031be"),.76,true)
	draw_line(a,b,Color("45392e"),.69,true)
	draw_line(a,b,Color("977756"),.50,true)
	var count := maxi(6,roundi(span/.27))
	for i in count:
		var step := a.lerp(b,(i+.5)/count)
		draw_line(step-flow*.21,step+flow*.21,Color("c99d66") if i%3 else Color("ad8656"),span/count*.81)
	draw_line(a-flow*.24,b-flow*.24,Color("ffe1a3"),.075,true)
	draw_line(a+flow*.2,b+flow*.2,Color("695035"),.08,true)
	var gate := minf(.64,span*.19)
	draw_line(mid-axis*gate*.5,mid+axis*gate*.5,Color("233b3b"),.72,true)
	for s: int in [-1,0,1]:
		var start := mid+axis*gate*s*.23
		var end := mid+flow*(.83-absf(s)*.14)+axis*gate*s*.37
		draw_line(start-flow*.25,end,Color("71bec2"),gate*.26,true)
		draw_line(start+flow*.12,end,Color("cfebe0"),.068,true)
		draw_circle(end,.11,Color("e5f9e5cd"),true,-1,true)
	for foot: Vector2 in [a+axis*.14,mid-axis*(gate*.5+.09),mid+axis*(gate*.5+.09),b-axis*.14]:
		draw_line(foot-flow*.38,foot+flow*.42,Color("413f33"),.32,true)
		draw_line(foot-flow*.32,foot+flow*.31,Color("b8ad89"),.23,true)
		draw_line(foot-flow*.28,foot+flow*.17,Color("e0d1a2"),.13,true)
