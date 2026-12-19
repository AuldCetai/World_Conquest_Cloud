extends RefCounted
## Overhead port miniatures. The caller fits each unit to a reserved plot,
## appends these facets to its existing batch, then discards this brush.
const TIMBERS := {
	"isles":"#c89e61", "hills":"#ae7949", "formosa":"#bc9e70",
	"viet":"#98704e", "cham":"#c1794c", "amur":"#98846b",
	"taiga":"#9d876f", "arctic":"#9ba098"
}
var style: String
var wood: Color
var seed_id: int

func _init(district: Dictionary) -> void:
	style = district.get("local_style","isles")
	if style == "taiga" and float(district.get("latitude",0.)) >= 59.:
		style = "arctic"
	wood = Color(TIMBERS.get(style,"#b58b5e"))
	seed_id = str(district.get("id","")).hash()

func _panel(q, a: Vector2, b: Vector2, c: Vector2, d: Vector2, tint: Color) -> void:
	q._face(PackedVector2Array([a,b,c,d]),tint)

func _piece(q, a: Vector2, b: Vector2, c: Vector2, tint: Color) -> void:
	q._face(PackedVector2Array([a,b,c]),tint)

func _staff(q, a: Vector2, b: Vector2, width: float, tint: Color) -> void:
	var n := (b-a).normalized().orthogonal()*width*.5
	_panel(q,a-n,a+n,b+n,b-n,tint)

func store(q, center: Vector2, footprint: Vector2, accent: bool) -> void:
	# Use the same shadows and smaller roof limits than the base warehouse.
	q._rect(center.x+.09,center.y+.09,footprint.x+.12,footprint.y+.12,Color("#24202289"))
	var saved: Transform2D = q._frame
	q._frame = saved * Transform2D(0.,footprint,0.,center)
	var seed := posmod(seed_id+roundi(center.x*17.),5)
	var shade := Color("#392c21")
	var lash := Color("#f1cf8c")
	var aged := wood.lightened(.025*seed)
	q._rect(0,0,1.,1.,shade)
	q._rect(0,0,.94,.88,aged)
	# Moored platforms on piles. Bright cut ends read at oblique shore angles.
	for side: int in [-1,1]:
		for i: int in [-1,1]:
			q._rect(i*.43,side*.4,.116,.16,shade)
			q._rect(i*.43,side*.4,.067,.088,lash)
	match style:
		"viet","cham":
			var cham := style == "cham"
			var tile := Color("#b54e2b") if cham else Color("#385769")
			if accent or seed == 2:
				tile = Color("#d88d4c") if cham else Color("#994831")
			# Deep eaves, hip panels and a short raised ridge. Cham storehouses
			# have a smaller inset tile stage, the delta roofs have turned tips.
			for side: int in [-1,1]:
				var c := tile.lightened(.23) if side == -1 else tile.darkened(.24)
				_panel(q,Vector2(-.45,side*.36),Vector2(.45,side*.36),Vector2(.27,0),Vector2(-.27,0),c)
				_piece(q,Vector2(side*.45,-.36),Vector2(side*.45,.36),Vector2(side*.27,0),tile)
				q._rect(0,side*.33,.79,.055,Color("#d49c57") if cham else Color("#97afa6"))
				if not cham:
					for s: int in [-1,1]:
						_staff(q,Vector2(.26*side,0),Vector2(.46*side,.36*s),.033,lash)
			if cham:
				q._rect(0,0,.57,.45,shade)
				q._rect(0,-.076,.52,.19,Color("#df8544"))
				q._rect(0,.086,.52,.15,Color("#a13e25"))
			q._rect(0,0,.61,.077,lash)
			for i: int in [-1,1]:
				q._rect(i*.30,0,.073,.15,Color("#f9d175"))
		"amur","taiga","arctic":
			if style == "arctic":
				# A sewn cover over a timber frame with smoke vent and windbreak.
				var mid := Vector2(-.08,0)
				for i in 8:
					var a := Vector2.from_angle(PI*.25*i)*.42
					var b := Vector2.from_angle(PI*.25*(i+1))*.42
					_piece(q,mid,mid+a,mid+b,Color("#d2b798").darkened((i%3)*.10))
				q._rect(-.08,0,.13,.14,shade)
				q._rect(.375,0,.08,.54,Color("#6b5647"))
			else:
				var bark := Color("#ad8d58") if style == "amur" else Color("#768175")
				# Split cedar and bark shingles. Projecting logs and a drying rack.
				q._rect(-.07,0,.74,.77,shade)
				q._rect(-.07,-.19,.7,.33,bark.lightened(.18))
				q._rect(-.07,.15,.7,.32,bark.darkened(.20))
				for i in 4:
					q._rect(-.345+i*.18,0,.033,.69,Color("#47382e88"))
				q._rect(-.07,0,.8,.084,lash)
				q._rect(.36,0,.08,.72,shade)
				for i in 3:
					q._rect(.36,-.21+i*.215,.20,.09,Color("#e79d67") if style=="amur" else Color("#cdd0be"))
		_:
			# Raised woven stores. Sawn ends in the highlands, a red tied
			# ridge on Formosa and palm-leaf screens at the island landing.
			var ridge := Color("#af4831") if style=="formosa" else Color("#6a402b")
			var pitch := .32 if style=="hills" else .23 if style=="formosa" else .17
			var straw := aged.lightened(.17) if not accent else Color("#da8b48")
			for s: int in [-1,1]:
				_panel(q,Vector2(-.44,s*.34),Vector2(.44,s*.34),Vector2(pitch,0),Vector2(-pitch,0),
					straw if s<0 else aged.darkened(.14))
				_piece(q,Vector2(.44*s,-.34),Vector2(.44*s,.34),Vector2(pitch*s,0),aged.darkened(.36))
				for i in 2:
					q._rect(0,s*(.13+i*.11),pitch*2+.16+i*.11,.03,Color("#68432790"))
			q._rect(0,0,.77,.09,ridge)
			if style == "formosa":
				for i in 3:
					q._rect(-.22+.22*i,0,.055,.48,shade)
					q._rect(-.22+.22*i,0,.029,.37,lash)
			elif style=="hills":
				for i: int in [-1,1]:
					for s: int in [-1,1]:
						_staff(q,Vector2(.32*i,0),Vector2(.46*i,.11*s),.046,lash)
			else:
				q._rect(0,.395,.52,.17,Color("#24675d") if seed%2 else Color("#ac4326"))
				q._rect(0,.41,.53,.04,lash)
	q._frame = saved

func boat(q, sail: bool) -> void:
	var island := style in ["isles","hills","formosa"]
	var north := style in ["amur","taiga","arctic"]
	var dugout := island or north
	var beam := .166 if island else .196 if north else .259
	var stern := .062 if dugout else .18
	var rim := Color("#693c24")
	var body := Color("#d0a669")
	if style == "formosa":
		rim = Color("#963527")
		body = Color("#f8eaca")
	elif north:
		rim = Color("#443831")
		body = Color("#cab49a") if style=="arctic" else Color("#997451")
	elif style == "cham":
		rim = Color("#873425")
		body = Color("#e8ae63")
	var hull := PackedVector2Array([Vector2(-stern,-.74),Vector2(stern,-.74),Vector2(beam,-.32),
		Vector2(beam,.29),Vector2(beam*.67,.59),Vector2(0,.825),Vector2(-beam*.67,.59),
		Vector2(-beam,.29),Vector2(-beam,-.32)])
	q._hull(Transform2D(0.,Vector2(1.23,1.08),0.,Vector2(.05,.04))*hull,Color("#0c323bb7"))
	q._hull(hull,rim)
	q._hull(Transform2D(0.,Vector2(.72,.86),0.,Vector2.ZERO)*hull,body)
	for i in 4:
		q._rect(0,-.35+.221*i,beam*1.52,.07,Color("#613b25"))
	if style == "isles" or style == "hills":
		# Two booms and short floats are inside the original sail-yard beam.
		for i: int in [-1,1]:
			if i==-1 and style=="hills": continue
			for s: int in [-1,1]:
				q._rect(.19*i,.23*s,.36,.065,Color("#e4bf79"))
			q._rect(.35*i,0,.062,.82,Color("#eed29a"))
	elif style=="formosa":
		for s: int in [-1,1]:
			_piece(q,Vector2(-.095,.44*s),Vector2(.095,.44*s),Vector2(0,.68*s),Color("#963527"))
	elif north:
		# Skin craft and northern dugouts carry paddles, baskets and folded nets.
		_staff(q,Vector2(.16,-.52),Vector2(-.23,.54),.055,Color("#e5c597"))
		q._rect(0,-.25,.25,.32,Color("#734935"))
		q._rect(0,-.24,.19,.18,Color("#bc663e") if style=="amur" else Color("#cfc2ac"))
		return
	else:
		q._rect(0,-.38,.35,.4,Color("#6b442d"))
		for i in 3:
			q._rect(0,-.5+.12*i,.31,.095,Color("#ecd194"))
	if not sail: return
	q._rect(0,0,.045,1.18,Color("#754835"))
	if island or style=="cham":
		_piece(q,Vector2(-.37,.07),Vector2(.32,-.36),Vector2(.24,.27),Color("#f3d9a1"))
		_staff(q,Vector2(-.37,.07),Vector2(.32,-.36),.065,Color("#bd5932"))
	else:
		_panel(q,Vector2(-.36,-.22),Vector2(.36,-.33),Vector2(.29,.19),Vector2(-.3,.21),Color("#cf8d48"))
		for i in 3:
			_staff(q,Vector2(-.32,-.17+i*.15),Vector2(.32,-.26+i*.17),.04,Color("#f2dfb6"))

