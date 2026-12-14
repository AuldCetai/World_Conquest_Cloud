extends Node2D
## Retained, overhead hillside worksite. Local uphill is -Y, all draw calls
## share a unit-radius footprint. The parent supplies the survey transform.
const VEINS := {
	"iron":"b05a32", "gold":"f1b728", "silver":"cad8e6", "copper":"49ac8b",
	"salt":"e4e0cf", "gems":"54bbc3",
	"clay":"c7764d", "stone":"c1bba4",
}
const SLATE := Color("555c61")
const THATCH := Color("ac7846")
const WOOD := Color("49301f")
const SUN := Color("e2bc7e")
const SHADE := Color("2119139c")
const LIGHT := Color("ffe28c")
var gate_direction := Vector2(-20,18).normalized()
var _built := 0
var _capacity := 0
var _ore := ""
var _preview := false
var _alpha := 1.0
var _vein: Color

func configure(level: int, capacity: int, deposit: String, preview: bool) -> void:
	var cap := clampi(capacity,0,14)
	var done := clampi(level,0,cap)
	var kind := deposit.to_lower()
	if done==_built and cap==_capacity and _ore==kind and _preview==preview: return
	_built=done
	_capacity=cap
	_ore=kind
	_preview=preview
	_vein=Color(VEINS.get(kind,"be9060"))
	queue_redraw()

func _tone(c: Color) -> Color:
	return Color(c,c.a*_alpha)

# Tiny rock facets, tufts and timber used to generate hundreds of separate
# canvas commands per mine. Keep their original painter's order in a mesh.
# Share the deterministic cliff by deposit within this scenario only. The
# final lane still aligns to each surveyed entrance and must stay unique.
var cliffs := {}
var _batches: Array[ArrayMesh] = []
var _vertices := PackedVector2Array()
var _colors := PackedColorArray()
var _indices := PackedInt32Array()

func _polygon(points: PackedVector2Array, colors: PackedColorArray) -> void:
	var start := _vertices.size()
	if points.size() == 3:
		_indices.append_array([start,start+1,start+2])
	else:
		var triangles := Geometry2D.triangulate_polygon(points)
		if triangles.is_empty(): return
		for i: int in triangles: _indices.append(start+i)
	_vertices.append_array(points)
	_colors.append_array(colors)

func _face(points: PackedVector2Array, color: Color) -> void:
	var colors := PackedColorArray()
	colors.resize(points.size())
	colors.fill(_tone(color))
	_polygon(points,colors)

func _line(a: Vector2,b: Vector2,c: Color,width: float) -> void:
	# Two translucent fringes soften the same strokes at the largest zoom.
	var v := a.direction_to(b).orthogonal()
	var inner := v * maxf(0.05, width * .5 - .45)
	var outer := v * (width * .5 + .45)
	var start := _vertices.size()
	var ink := _tone(c)
	var edge := Color(ink,0.)
	_vertices.append_array([a-outer,b-outer,a-inner,b-inner,a+inner,b+inner,a+outer,b+outer])
	_colors.append_array([edge,edge,ink,ink,ink,ink,edge,edge])
	for i in range(start,start+6,2):
		_indices.append_array([i,i+1,i+2,i+1,i+3,i+2])

func _finish_batch() -> ArrayMesh:
	if _indices.is_empty(): return null
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _vertices
	arrays[Mesh.ARRAY_COLOR] = _colors
	arrays[Mesh.ARRAY_INDEX] = _indices
	var batch := ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	_vertices = PackedVector2Array()
	_colors = PackedColorArray()
	_indices = PackedInt32Array()
	return batch

func _flush() -> void:
	if not _indices.is_empty():
		_batches.append(_finish_batch())
		draw_mesh(_batches[-1], null)

func _track(points: PackedVector2Array, width: float, access := false) -> void:
	_flush()
	var lane := PackedVector2Array([points[0]])
	for i in range(1,points.size()-1):
		var mid := points[i]
		var a := mid.lerp(points[i-1],.38)
		var b := mid.lerp(points[i+1],.38)
		for j in 5: lane.append(a.bezier_interpolate(mid,mid,b,j*.25))
	lane.append(points[-1])
	# Soft shoulders and two faint wheel ruts pick up the incoming access lane.
	for pair in [[Color("513a264a"),width+3.],[Color("876f4cba"),width+1.],[Color("bca375e5"),width-.5]]:
		draw_polyline(lane,_tone(pair[0]),pair[1],true)
	if not access: return
	for side in [-1,1]:
		var rut := PackedVector2Array()
		for i in lane.size():
			var tangent := lane[maxi(i-1,0)].direction_to(lane[mini(i+1,lane.size()-1)])
			rut.append(lane[i]+tangent.orthogonal()*(side*1.72))
		draw_polyline(rut,_tone(Color("765f3e5b")),.72,true)
	var joint := lane[-1]
	draw_circle(joint,4.7,_tone(Color("987b5745")),true,-1.,true)
	draw_circle(joint,3.2,_tone(Color("b99c6bcb")),true,-1.,true)

func _block(p: Vector2, width: float, depth: float, angle: float, c: Color) -> void:
	var x := Vector2.from_angle(angle)*(.5*width)
	var y := x.orthogonal()*(depth/width)
	var a := p-x-y
	var b := p+x-y
	var d := p-x+y
	var e := p+x+y
	_face([a,b,e+Vector2(2,2),d+Vector2(2,2)],SHADE)
	_face([a,b,e,d],c)
	_line(a,b,c.lightened(.42),1.2)
	_line(d,e,c.darkened(.43),1.6)

func _roof(p: Vector2,w: float,angle: float,c: Color) -> void:
	# Hip rafters meet a raised ridge, with narrow gabled ends and tile rows.
	var x := Vector2.from_angle(angle)*(.5*w)
	var y := x.orthogonal()*.64
	var a := p-x-y
	var b := p+x-y
	var d := p-x+y
	var e := p+x+y
	var u := p-x*.58
	var v := p+x*.58
	var shadow := Vector2(3.2,4.1)
	_face([a,b,b+shadow,e+shadow,d+shadow,d],SHADE)
	_face([a,b,v,u],c.lightened(.32))
	_face([d,e,v,u],c.darkened(.12))
	_face([a,u,d],c.lightened(.1))
	_face([b,e,v],c.darkened(.43))
	for i in range(-3,4):
		var mid := p+x*(i*.155)
		_line(mid-y,mid+y,Color("28211e46"),.85)
	var ring := PackedVector2Array([a,b,e,d,a])
	_flush()
	draw_polyline(ring,_tone(Color("30251c")),1.75,true)
	for corner: Vector2 in [a,d,b,e]:
		_line(corner,u if corner==a or corner==d else v,c.lightened(.55),1.4)
	_line(u-x*.18,v+x*.18,Color("2d2723"),3.65)
	_line(u-x*.21-y*.08,v+x*.21-y*.08,c.lightened(.72),1.55)
	_line(a,b,c.lightened(.57),1.1)

func _rubble(p: Vector2,r: float,c: Color) -> void:
	var l := p+Vector2(-1.,.04)*r
	var a := p+Vector2(-.37,-.91)*r
	var b := p+Vector2(.59,-.76)*r
	var t := p+Vector2(.99,.1)*r
	var m := p+Vector2(.28,.92)*r
	var n := p+Vector2(-.64,.62)*r
	var tip := p+Vector2(-.24,-.14)*r
	_face([l,a,b,t,m,n],c)
	_face([l,a,b,tip],c.lightened(.39))
	_face([tip,b,t,m],c.darkened(.26))
	_face([n,tip,m],c.darkened(.42))

func _wash(p: Vector2, extent: Vector2, tint: Color, rng: RandomNumberGenerator) -> void:
	# Gradually expose the actual ground underneath each patch. In particular
	# there is no opaque perimeter, even against a brightly tinted province.
	var rim := Color(tint,0.)
	var core := _tone(tint)
	var first := p + Vector2(extent.x,0)
	var last := first
	for i in range(1,13):
		var next := p+Vector2.from_angle(i*TAU/12.)*extent*rng.randf_range(.8,1.08)
		if i==12: next=first
		_polygon([p,last,next],[core,rim,rim])
		last=next

func _cut(a: Vector2,b: Vector2,depth: float,seed_value: int) -> void:
	# Short, staggered outcrops follow the local slope. Each has a weathered
	# rim, a shadowed face and scree, tapering separately at both ends.
	var rng := RandomNumberGenerator.new()
	rng.seed=seed_value
	var down := a.direction_to(b).orthogonal()
	var tint := Color("92846b").lerp(_vein,.09)
	var top := a
	var foot := a+down
	var cap := a-down
	var prev := Color(tint,0.)
	var dark := Color(tint,0.)
	var count := maxi(5,roundi(a.distance_to(b)/4.))
	for i in range(1,count+1):
		var u := float(i)/count
		var strength := pow(maxf(0.,sin(u*PI)),.6)
		var offset := 2.3*sin(7.*u+seed_value)+rng.randf_range(-1.6,1.2)
		var edge := a.lerp(b,u)+down*offset
		var toe := edge+down*(1.+strength*depth*rng.randf_range(.7,1.14))
		var crest := edge-down*(1.+strength*rng.randf_range(3.,7.))
		var warm := tint.lightened(rng.randf_range(.02,.26))
		var lit := _tone(Color(warm,.88*strength))
		var shaded := _tone(Color(tint.darkened(rng.randf_range(.39,.66)),.92*strength))
		_polygon([cap,crest,edge,top],[Color(prev,0.),Color(lit,0.),lit,prev])
		_polygon([top,edge,toe,foot],[prev,lit,shaded,dark])
		_polygon([foot,toe,toe+down*4.,foot+down*4.],[dark,shaded,Color(shaded,0.),Color(dark,0.)])
		if i%3!=0:
			_line(top,edge,Color("d4cda682"),1.2)
		if i%3==1:
			_line(edge,edge.lerp(toe,.65)+Vector2(1.,.4),Color("342f235d"),1.12)
		if i%4==2:
			_rubble(toe,rng.randf_range(1.6,3.8),Color("998c75bc"))
		top=edge
		foot=toe
		cap=crest
		prev=lit
		dark=shaded

func _fringe(rng: RandomNumberGenerator) -> void:
	for i in 23:
		var theta := rng.randf_range(-.43,3.47)
		var p := Vector2(-cos(theta),-sin(theta))*rng.randf_range(53.,77.)
		if i%3!=0:
			_wash(p,Vector2(11.,9.),Color("69713885"),rng)
			for j in 4:
				var tip := p+Vector2(rng.randf_range(-3.,4.),rng.randf_range(-3.,4.))
				_line(tip,tip+Vector2(rng.randf_range(-2.,1.),-2.6),Color("bdc27e9e") if j%2 else Color("444e29a0"),1.5)
		else:
			_rubble(p,3.6,Color("837e67a2"))
		for j in 5:
			var pebble := p+Vector2(rng.randf_range(-7.,7.),rng.randf_range(-6.,6.))
			var span := rng.randf_range(.8,2.4)
			_line(pebble,pebble+Vector2(span,-.4),Color("493f306d") if j%2 else Color("d2c49b8a"),span)

func _opening(p: Vector2,angle: float) -> void:
	# In local coordinates +Y points downhill, towards the yard.
	# Keep the lintel uphill and leave the threshold open.
	var x := Vector2.from_angle(angle)
	var y := Vector2(-x.y,x.x)
	_face([p-14*x+9*y,p-12*x-5*y,p-6*x-10*y,p+7*x-9*y,p+12*x-4*y,p+14*x+9*y],Color("201712"))
	_face([p-10*x+7*y,p-9*x-4*y,p+8*x-5*y,p+11*x+7*y],Color("0c0d0e"))
	var dark := _tone(Color("120f0ce6"))
	var clear := Color(dark,0.)
	_polygon([p-10*x+7*y,p+10*x+7*y,p+8*x+15*y,p-7*x+16*y],[dark,dark,clear,clear])
	for s: int in [-1,1]:
		var post := p+x*12*s
		_line(post-y*5,post+y*11,WOOD,5.)
		_line(post-y*5,post+y*10,SUN,2.)
		_line(post+y*8,post+y*12+x*5*s,WOOD,2.1)
	_line(p-x*17-y*5,p+x*17-y*5,WOOD,6.)
	_line(p-x*17-y*6,p+x*17-y*6,SUN,2.1)

func _sorting(p: Vector2) -> void:
	_block(p,19.,13.,-.17,WOOD)
	for j in 2:
		for i in 4:
			_rubble(p+Vector2((i-1.5)*4.1,(j-.5)*5.1-i*.61),2.65,_vein.lightened(.09*((i+j)%3)))
	_line(p+Vector2(-9,8),p+Vector2(10,5),SUN,1.55)

func _cliff() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed=49238
	_wash(Vector2(0,-2),Vector2(83,83),Color("89684abb"),rng)
	_wash(Vector2(-12,-19),Vector2(66,62),Color("896c4ece"),rng)
	_wash(Vector2(-26,12),Vector2(54,58),Color("b78d61bf"),rng)
	_wash(Vector2(21,3),Vector2(58,66),Color("b2976cbf"),rng)
	for i in 95:
		var p := Vector2.from_angle(rng.randf_range(0.,TAU))*rng.randf_range(13.,63.)
		_line(p,p+Vector2(rng.randf_range(1.,4.),-.8),Color("59463267") if i%2 else Color("e5c6948c"),1.4)
	_cut(Vector2(-64,-14),Vector2(-30,-45),9.,817)
	_cut(Vector2(-44,-43),Vector2(-9,-54),11.,278)
	_cut(Vector2(-31,-41),Vector2(23,-42),12.,425)
	_cut(Vector2(2,-61),Vector2(34,-47),8.,373)
	_cut(Vector2(28,-37),Vector2(56,-15),9.,215)
	_fringe(rng)

func _ground() -> void:
	var key := _ore if _alpha == 1. else _ore + "_preview"
	if not cliffs.has(key):
		_cliff()
		cliffs[key] = _finish_batch()
	draw_mesh(cliffs[key], null)
	# Finish tangent to the surveyed lane so the two roads meet without a kink.
	var gate := Vector2(-15,72)
	var lane := PackedVector2Array([Vector2(-7,-27),Vector2(-9,-7),Vector2(3,14),Vector2(11,38)])
	for i in range(1,9):
		lane.append(Vector2(11,38).bezier_interpolate(Vector2(10,55),gate-gate_direction*14.,gate,i/8.))
	_track(lane,7.,true)
	if _ore=="stone":
		for row in 3:
			for i in 4-row:
				_block(Vector2(-28+13*i+6*row,-32+8*row),12.,8.,.04,Color("afa690").darkened(row*.12))
	else:
		_opening(Vector2(-7,-30),.03)
	_track([Vector2(-2,9),Vector2(-18,10),Vector2(-32,20)],4.)
	_roof(Vector2(-33,19),27.,-.31,THATCH)
	_sorting(Vector2(19,-4))

func _addition(stage: int) -> void:
	match stage:
		2:
			_track([Vector2(5,17),Vector2(24,22),Vector2(39,18)],4.)
			_roof(Vector2(40,18),24.,.25,SLATE)
		3:
			for i in 5: _rubble(Vector2(-40+4*i,-8+sin(i*2.)*4),5.,_vein)
		4:
			_track([Vector2(8,41),Vector2(-8,37),Vector2(-22,47)],5.)
			_roof(Vector2(-24,48),23.,.37,THATCH)
		5:
			_cut(Vector2(-46,-49),Vector2(-3,-68),8.,502)
			_cut(Vector2(32,-52),Vector2(61,-22),10.,614)
		6:
			if _ore=="stone":
				for i in 3: _block(Vector2(27+i*8,-29-i*4),8.,14.,-.47,_vein)
			else:
				_track([Vector2(32,-30),Vector2(22,-20),Vector2(4,-11),Vector2(-7,-6)],5.)
				_opening(Vector2(35,-33),.75)
		7:
			_sorting(Vector2(44,-7))
			_track([Vector2(43,1),Vector2(40,7)],4.)
		8:
			_track([Vector2(12,40),Vector2(30,47),Vector2(43,42)],6.)
			_roof(Vector2(38,47),27.,-.39,SLATE)
		9:
			for i in 4: _block(Vector2(-61+i*4,5+i),3.7,16.,.23,THATCH)
		10:
			_roof(Vector2(-54,34),24.,.73,SLATE)
		11:
			for i in 5: _rubble(Vector2(-52+4*i,-30+cos(i*2.)*4),6.,_vein)
		12:
			_roof(Vector2(-33,19),33.,-.31,SLATE)
			_block(Vector2(-19,3),10.,9.,-.31,WOOD)
		13:
			_roof(Vector2(66,13),22.,1.24,THATCH)
			for i in 3: _block(Vector2(56+i*4,32-i*2),4.,9.,-.3,WOOD)
		14:
			_roof(Vector2(10,69),26.,-.05,SLATE)
			_sorting(Vector2(-33,0))

func _draw() -> void:
	_batches.clear()
	if _capacity<=0 or (_built==0 and not _preview): return
	draw_set_transform(Vector2.ZERO,0.,Vector2.ONE*.01)
	if _built>0:
		_ground()
		for n in range(2,_built+1): _addition(n)
	_flush()
	if not _preview: return
	if _built<_capacity:
		_alpha=.60
		if _built==0: _ground()
		else: _addition(_built+1)
		_flush()
		_alpha=1.
	draw_arc(Vector2.ZERO,93.,0.,TAU,64,Color("302415aa"),4.6,true)
	for i in 24:
		draw_arc(Vector2.ZERO,93.,TAU*i/24.,TAU*(i+.73)/24.,4,LIGHT,2.4,true)
