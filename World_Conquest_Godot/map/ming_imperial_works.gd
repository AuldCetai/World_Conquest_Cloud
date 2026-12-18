extends RefCounted
## Local engineering vignettes. The surveyed bank is y=0, inland is positive.
## Static detail is recorded on the parent canvas once per culling window.
## Only wakes, cargo, lamps and walkers are resubmitted by the animation layer.
const TITLES := {
	"yard": "Timber slips on the Yangtze turn out patrol craft and grain barges.",
	"gate": "Three successive courtyards guard Nanjing's southern approach.",
	"grain": "Grain is unloaded here. The Qingjiangpu locks open in 1415.",
	"wharf": "Yangtze wharves transfer cargo between river junks and canal boats.",
	"depot": "The northern stores receive local shipments along the Wei waterway.",
	"tide": "Stone-filled baskets break the incoming tide along the Qiantang.",
	"weir": "A dividing dike feeds the Chengdu plain. A spillway releases excess water.",
	"lock": "A winding cut and sluices connect the Xiang and the Li watersheds."
}
const SHADOW := Color("#281e19a6")
const WOOD := Color("#70452b")
const EDGE := Color("#e6bc7e")
const TILE := Color("#52616a")
const BRASS := Color("#d79a45")
const RED := Color("#99391f")
const POOL := Color("#286574")
const FOAM := Color("#c4edd6ad")
var sites := {}
var districts := {}
var local_sites: Array[Dictionary] = []
var locks_open := false

func configure(data) -> void:
	for s: Dictionary in data._read_json("res://data/regions/ming/imperial_sites.json").sites:
		s.pos = Vector2(s.origin[0],s.origin[1])
		sites[s.title] = s
		if not districts.has(s.province): districts[s.province] = []
		districts[s.province].append(s)

func update_year(year: int) -> bool:
	var changed := locks_open != (year>=1415)
	locks_open = year>=1415
	return changed

func description(s: Dictionary) -> String:
	if locks_open:
		if s.kind=="grain": return "Twin locks at Qingjiangpu let loaded boats enter the Huai without unloading."
		if s.kind=="depot": return "The reopened grain route carries southern rice towards Tongzhou."
	return TITLES[s.kind]

func draw_sites(c: Node2D, frame: Rect2, lod: int) -> void:
	local_sites.clear()
	if lod<1: return
	for s: Dictionary in sites.values():
		if not frame.has_point(s.pos): continue
		if lod>=2: local_sites.append(s)
		if s.has("path"):
			var start := Vector2(s.path[0][0],s.path[0][1])
			var finish := Vector2(s.path[1][0],s.path[1][1])
			c.draw_line(start,finish,Color("#846941cc"),.36)
			c.draw_line(start,finish,Color("#dfbc82"),.23)
		c.draw_set_transform(s.pos,s.angle,Vector2.ONE*s.scale)
		match s.kind:
			"gate": _gate(c)
			"yard": _shipyard(c)
			"tide": _sea_wall(c)
			"lock","weir": _canals(c,s.kind=="weir")
			_: _cargo(c,s.kind)
		c.draw_set_transform(Vector2.ZERO)

func _line(c: Node2D,x: float,y: float,u: float,v: float,w: float,ink: Color) -> void:
	c.draw_line(Vector2(x,y),Vector2(u,v),ink,w,true)

func _box(c: Node2D,x: float,y: float,w: float,h: float,col: Color) -> void:
	c.draw_rect(Rect2(x-w*.5,y-h*.5,w,h),col)

func _roof(c: Node2D,x: float,y: float,w: float,h: float,ink: Color) -> void:
	_box(c,x+.11,y+.18,w+.13,h+.15,SHADOW)
	_box(c,x,y,w+.12,h+.12,Color("#392c21"))
	_box(c,x,y,w,h,ink.darkened(.24))
	var a := w*.5
	var b := h*.5
	var l := minf(a*.65,b*.86)
	c.draw_colored_polygon(PackedVector2Array([Vector2(x-a,y-b),Vector2(x+a,y-b),
		Vector2(x+a-l,y),Vector2(x-a+l,y)]),ink.lightened(.20))
	c.draw_colored_polygon(PackedVector2Array([Vector2(x-a,y+b),Vector2(x+a,y+b),
		Vector2(x+a-l,y),Vector2(x-a+l,y)]),ink)
	for side in [-1,1]:
		for end in [-1,1]:
			_line(c,x+side*(a-l),y,x+side*(a+.06),y+end*(b+.06),.067,ink.lightened(.56))
	_line(c,x-a+l-.12,y,x+a-l+.12,y,.12,ink.lightened(.6))
	for i in range(-2,3):
		_line(c,x+(a-l)*i*.38,y+.06,x+(a-l)*i*.38,y+b,.045,Color("#26140952"))

func _gate(c: Node2D) -> void:
	_box(c,.08,.14,4.03,5.63,SHADOW)
	_box(c,0.,0.,3.92,5.56,Color("#84715b"))
	_box(c,0.,0.,3.17,5.3,Color("#cba772"))
	_box(c,0.,0.,1.04,5.85,Color("#dfc393"))
	for side in [-1,1]:
		_line(c,1.79*side,-2.8,1.79*side,2.8,.29,Color("#c4b391"))
		for j in 17:
			_box(c,1.98*side,j*.328-2.65,.21,.21,Color("#edd9b7"))
	for j in 4:
		var y := 1.65*j-2.47
		_box(c,0.,y,3.98,.49,Color("#514941"))
		_box(c,0.,y-.08,3.90,.32,Color("#b8aa8e"))
		_roof(c,0.,y,2.55 if j==0 else 1.87,.88 if j==0 else .69,BRASS if j==0 else TILE)
		for side in [-1,1]:
			_roof(c,1.65*side,y,.64,.65,RED)

func _paving(c: Node2D, width: float, height: float) -> void:
	_box(c,0.,height*.51+.22,width+.23,height,Color("#55402a82"))
	_box(c,0.,height*.51,width,height,Color("#b69b6b"))
	_box(c,0.,height*.51,width-.4,height-.26,Color("#d0b886"))
	for i in 15:
		_line(c,-width*.47,.27+.058*height*i,width*.47,.27+.058*height*i,.05,Color("#855c3940"))

func _channel(c: Node2D, path: PackedVector2Array, width: float) -> void:
	# Subdivide the bend before stroking. Wide antialiased polylines in
	# Compatibility mode blur right across the canal at maximum zoom.
	for pass_id in 3:
		if path.size()==2: break
		var smooth := PackedVector2Array([path[0]])
		for i in range(1,path.size()):
			smooth.append(path[i-1].lerp(path[i],.22))
			smooth.append(path[i-1].lerp(path[i],.78))
		smooth.append(path[-1])
		path = smooth
	c.draw_polyline(path,Color("#69583480"),width+.65)
	c.draw_polyline(path,Color("#746542"),width+.39)
	c.draw_polyline(path,Color("#d4bb80"),width+.24)
	c.draw_polyline(path,Color("#548883"),width)
	c.draw_polyline(path,Color("#34717a"),width*.82)
	c.draw_polyline(path,Color("#2b6874"),width*.56)
	for i in range(1,path.size()):
		var tangent := path[i-1].direction_to(path[i])
		var side := tangent.orthogonal()
		var count := maxi(1,ceili(path[i-1].distance_to(path[i])/.34))
		for j in count:
			var p := path[i-1].lerp(path[i],(j+.5)/count)
			var k := 2.71*i+4.05*j
			var rip := p+side*(width*.39*sin(k))
			c.draw_line(rip-.115*tangent,rip+.115*tangent,Color("#d1ede141"),.043,true)
			for edge in [-1,1]:
				var stone: Vector2 = p+side*(.5*width+.055)*edge
				c.draw_line(stone-.067*tangent,stone+.067*tangent,Color("#72563697"),.084,true)

func _willow(c: Node2D, x: float,y: float,r: float) -> void:
	var center := Vector2(x,y)
	c.draw_circle(center+Vector2(.11,.18),r*1.11,Color("#30261766"))
	c.draw_circle(center,r,Color("#35452b"))
	for i in 7:
		var at := center+Vector2.from_angle(i*2.4)*r*.52
		c.draw_circle(at,r*.43,Color("#56683b") if i%2 else Color("#667940"))
		c.draw_circle(at-Vector2(.04,.055),r*.24,Color("#acb457a4"))

func _mouth(c: Node2D,x: float,width: float,reach: float) -> void:
	# Terrain uses feathered banks. Extend the water beyond the apron and
	# taper it into the animated channel without covering its centre line.
	var u := width*.47
	var color := Color("#33717a")
	var end := Color(color,0.)
	var points := PackedVector2Array([Vector2(x-u,.03),Vector2(x+u,.03),
		Vector2(x+u*1.03,-reach*.55),Vector2(x+u*1.20,-reach),
		Vector2(x-u*1.20,-reach),Vector2(x-u*1.03,-reach*.55)])
	c.draw_polygon(points,PackedColorArray([color,color,color,end,end,color]))
	for side in [-1,1]:
		var edge: float = x+side*u
		_line(c,edge,-.12,edge+side*.08,-reach*.54,.06,Color("#ceead477"))

func _shipyard(c: Node2D) -> void:
	_paving(c,11.3,6.65)
	for i in 3:
		var x := -3.4+3.4*i
		_channel(c,PackedVector2Array([Vector2(x,-.3),Vector2(x,4.68)]),2.28)
		_mouth(c,x,2.28,1.87)
		for side in [-1,1]:
			_box(c,x+side*1.28,2.38,.29,4.78,WOOD)
			for j in 8:
				_box(c,x+side*1.27,j*.57+.22,.31,.22,EDGE)
		if i<2:
			var hull := PackedVector2Array([Vector2(x,.35),Vector2(x-.75,1.45),Vector2(x-.76,3.34),
				Vector2(x-.51,4.14),Vector2(x+.51,4.14),Vector2(x+.76,3.34),Vector2(x+.75,1.45)])
			c.draw_colored_polygon(hull,WOOD)
			_line(c,x,.45,x,4.25,.16,EDGE)
			for j in 8:
				var span := minf(.78,.32+.33*mini(j,7-j))
				_line(c,x-span,.96+j*.41,x+span,.96+j*.41,.18,EDGE)
			if i==0: _roof(c,x,3.2,1.17,.82,RED)
		_roof(c,x,5.84,3.,1.23,TILE if i!=1 else BRASS)
	for j in 5: _line(c,4.99,.92+.38*j,5.56,.92+.38*j,.28,WOOD)

func _sea_wall(c: Node2D) -> void:
	_line(c,-6.,1.4,6.,1.4,1.6,Color("#857b4c91"))
	_line(c,-6.,.73,6.,.73,1.45,Color("#453b2f"))
	for row in 3:
		for i in 17:
			var x := (.23 if row==1 else 0.)-5.77+i*.705
			var y := .23+.46*row
			_box(c,x,y,.64,.404,Color("#b1a184") if (i+row)%3 else Color("#867e69"))
			_line(c,x-.3,y-.14,x+.3,y-.14,.052,Color("#decda2"))
			_line(c,x,y-.22,x,y+.22,.065,WOOD)
	_line(c,-5.96,1.28,5.96,1.28,.19,EDGE)
	for j in 6:
		var x := -5.+j*2.
		_line(c,x,.75,x+.5,2.28,.28,Color("#5a5037"))
		_line(c,x-.04,.75,x+.46,2.28,.13,Color("#debe85"))
	_roof(c,-3.22,2.73,1.7,1.37,RED)
	_roof(c,3.17,2.55,1.62,1.25,TILE)
	_line(c,-2.36,2.67,2.3,2.58,.22,Color("#dcb77c"))
	for j in 7: _willow(c,j*1.6-4.7,3.76+.34*sin(j*3.4),.33+.086*sin(j*5.7))

func _lock_gate(c: Node2D,x: float,y: float,w: float) -> void:
	_box(c,x,y,w+.38,.43,Color("#423526"))
	_box(c,x,y-.07,w+.22,.14,EDGE)
	for side in [-1,1]:
		_box(c,x+side*w*.53,y,.52,.76,Color("#775f47"))
		_box(c,x+side*w*.53,y-.07,.42,.55,Color("#e0cda0"))

func _canals(c: Node2D, weir: bool) -> void:
	if weir:
		# A second stream around the gravel nose ends in a terraced fan.
		for j in 3:
			for i in 4:
				var x := 1.57+i*1.12-.33*j
				var y := 4.12+j*1.04
				_box(c,x,y,1.16,1.07,Color("#766e39"))
				_box(c,x,y,1.04,.94,Color("#aaa455") if (i+j)%3 else Color("#8d954b"))
				for k in 6:
					_line(c,x-.43,y-.38+.142*k,x+.43,y-.38+.142*k,.064,Color("#ede47564"))
		_channel(c,PackedVector2Array([Vector2(-4.65,-.10),Vector2(-3.17,1.34),Vector2(-1.,2.34),Vector2(1.43,2.26),Vector2(3.75,1.1),Vector2(4.68,-.15)]),1.24)
		_mouth(c,-4.65,1.2,.63)
		_mouth(c,4.68,1.2,.72)
		_channel(c,PackedVector2Array([Vector2(-1.,2.24),Vector2(-1.37,4.38),Vector2(-1.,5.44),Vector2(.31,6.68)]),.72)
		for j in 3:
			var left: float = [-1.23,-.8,.22][j]
			_line(c,left,4.62+j*1.03,5.4-j*.32,4.62+j*1.03,.16,POOL)
		for i in 16:
			var k := i/16.
			c.draw_circle(Vector2(-4.65+k*4.4,k*1.19),.19+.11*k,Color("#655436"))
			c.draw_circle(Vector2(-4.65+k*4.4,k*1.19-.08),.14+.09*k,Color("#d3b075") if i%2 else Color("#ada07c"))
		_lock_gate(c,-1.27,3.68,1.16)
		for j in 6: _willow(c,-5.24+sin(j*3.8)*.29,3.34+j*.52,.31+.06*sin(j))
		_line(c,-3.5,5.71,-1.82,3.69,.2,EDGE)
		_roof(c,-3.54,4.32,2.26,1.46,RED)
		_roof(c,-3.38,5.81,1.74,.93,TILE)
	else:
		var branch := PackedVector2Array([Vector2(-4.6,-.33),Vector2(-4.31,1.67),Vector2(-3.08,4.19),
			Vector2(-1.3,5.72),Vector2(.88,5.91),Vector2(2.42,5.48),Vector2(4.35,3.65),Vector2(4.35,-.32)])
		_channel(c,branch,1.8)
		_channel(c,PackedVector2Array([Vector2(-.9,5.74),Vector2(1.,3.82),Vector2(1.,-.3)]),.87)
		_mouth(c,-4.58,1.8,.93)
		_mouth(c,4.35,1.8,.86)
		_mouth(c,1.,.87,.72)
		_lock_gate(c,4.35,1.11,2.1)
		_lock_gate(c,4.35,3.37,2.1)
		_lock_gate(c,1.,1.58,1.25)
		for j in 4: _willow(c,2.19+.23*sin(j*2.2),.98+j*.68,.31)
		_line(c,-2.14,3.41,-1.35,6.98,.49,WOOD)
		_line(c,-2.14,3.41,-1.35,6.98,.33,EDGE)
		for i in 12:
			var b := Vector2(-2.14,3.41).lerp(Vector2(-1.35,6.98),.23+i*.061)
			_line(c,b.x-.23,b.y+.052,b.x+.23,b.y-.052,.055,WOOD)
		_roof(c,-1.43,2.93,2.1,1.36,TILE)
		_roof(c,-1.98,1.42,1.66,1.02,BRASS)

func _cargo(c: Node2D, kind: String) -> void:
	_paving(c,10.7,6.63)
	var locks := kind=="grain" and locks_open
	var wharf := kind=="wharf"
	for side in [-1,1]:
		var x: float = 3.49*side
		_roof(c,x,5.49,3.17,1.48,TILE)
		for j in 3:
			if kind=="depot":
				for i in 2:
					var p := Vector2(x+i*1.33-.66,1.24+j*1.31)
					c.draw_circle(p+Vector2(.11,.14),.68,SHADOW)
					c.draw_circle(p,.59,WOOD)
					c.draw_circle(p,.51,BRASS)
					c.draw_circle(p-Vector2(.09,.08),.29,EDGE)
					c.draw_circle(p,.13,WOOD)
			else:
				_roof(c,x,1.09+j*1.36,2.75,1.03,TILE if j!=2 else RED)
		for j in 4:
			_box(c,side*1.78,1.2+j*.76,.49,.5,WOOD)
			_box(c,side*1.78,1.14+j*.76,.39,.33,EDGE)
	if locks or wharf:
		_channel(c,PackedVector2Array([Vector2(0,-.39),Vector2(0,5.1)]),2.24)
		_mouth(c,0.,2.24,1.39 if locks else 1.87)
		if locks:
			for j in [1.01,4.33]: _lock_gate(c,0.,j,2.44)
		else:
			for i in 6: _line(c,-1.3,1.+.65*i,-.41,1.+.65*i,.27,WOOD)
	else:
		for i in 7: _line(c,-1.44,.15+.17*i,1.44,.15+.17*i,.135,WOOD)
	_roof(c,0.,5.87,2.9,1.3,BRASS)

func moving(c: Node2D, time: float, data) -> void:
	for s: Dictionary in local_sites:
		c.draw_set_transform(s.pos,s.angle,Vector2.ONE*s.scale)
		var t: float = time+s.pos.y
		var active: bool = int(data.visibility.get(s.province,0))==2 and data.owner(s.province)==data.controller(s.province)
		match s.kind:
			"yard","wharf","grain","depot","gate":
				if active:
					var locks: bool = s.kind=="grain" and locks_open
					var x := 3.4 if s.kind=="yard" else 0.
					if locks or s.kind in ["yard","wharf"]:
						var y := 2.45+.71*sin(t*.71)
						var hull := PackedVector2Array([Vector2(x,y-1.),Vector2(x+.45,y-.58),Vector2(x+.45,y+.6),Vector2(x+.27,y+.92),Vector2(x-.27,y+.92),Vector2(x-.45,y+.6),Vector2(x-.45,y-.58)])
						c.draw_colored_polygon(hull,Color("#452515"))
						_box(c,x,y,.7,1.36,EDGE)
						for j in 4: _box(c,x,y-.58+j*.16,.67,.05,WOOD)
						_box(c,x,y+.37,.66,.51,RED)
						_line(c,x-.26,y-.48,x+.26,y-.48,.16,WOOD)
						_line(c,x-.42,y-.75,x+.42,y-.75,.074,FOAM)
					else:
						for j in 3:
							var y := fposmod(t*1.26+j*.46,5.4)
							if s.kind=="gate": y-=2.7
							elif y<1.32: continue
							if s.kind=="gate" and absf(wrapf(y+.825,-.825,.825))<.38:continue
							c.draw_circle(Vector2(.1,y+.14),.21,SHADOW)
							c.draw_circle(Vector2(.0,y),.16,RED if j==0 else WOOD)
							c.draw_circle(Vector2(-.04,y-.05),.104,EDGE)
			"weir","lock":
				var axis := -1.27 if s.kind=="weir" else 4.35
				for i in 13:
					var f := fposmod(t*.64+i*.077,1.)
					var x := axis+.28*sin(i*7.5+f*.42)
					var y := 3.87+f*.7 if s.kind=="weir" else 1.48+f*1.5
					_line(c,x,y,x-.01,y+.18,.076,Color(FOAM, .8*sin(f*PI)))
			"tide":
				for i in 34:
					var f := fposmod(t*.29+i*.018,1.)
					var x := -5.8+i*.35
					var y := f*.62-.41+.09*sin(i*2.+t*3.)
					_line(c,x,y,x+.35,y+.065*cos(i+t),.164,Color(FOAM,.93*sin(f*PI)))
		c.draw_set_transform(Vector2.ZERO)
