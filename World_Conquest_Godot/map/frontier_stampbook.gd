extends SceneTree
## Offline source for the frontier atlas. Run headless with --script
## res://map/frontier_stampbook.gd, optionally followed by -- --preview.
## Everything is painted here in plan view. 128 px landmarks and 64 px small plots.
const SIDE := 128
const N := 8
const INK := "322722"
const BRASS := "f3c878"
const ROOF := ["ba7a3e","a8472e","d87335","a97941","f6e2bf","c09368","b4a084","7e6142"]
const THATCH := ["dfa960","718480","c7894b","dfa75d","b9976e","967353","776055","ac9058"]
var _svg := ""
var _dice := RandomNumberGenerator.new()

func _initialize() -> void:
	_dice.seed = 14000203
	var book := Image.create_empty(SIDE*N,SIDE*N,false,Image.FORMAT_RGBA8)
	for row in N:
		for col in N:
			_svg = '<svg width="128" height="128" xmlns="http://www.w3.org/2000/svg"><g transform="translate(64,64)" stroke-linejoin="round" stroke-linecap="round">'
			match row:
				0,1,6: _district_prints(col,row)
				2: _seat(col)
				3: _stockade(col)
				4,5: _canopy(col,row==5)
				7:
					if col in [2,3,5,6]: _second_seat({2:0,3:1,5:3,6:7}[col])
					else: _trade(col)
			var tile := Image.new()
			if tile.load_svg_from_string(_svg+'</g></svg>',2.)!=OK:
				push_error("Frontier atlas: SVG failed at %d,%d"%[col,row])
				quit(1)
				return
			tile.convert(Image.FORMAT_RGBA8)
			tile.resize(SIDE,SIDE,Image.INTERPOLATE_LANCZOS)
			if row!=7 or col!=1: _grain(tile,row*N+col)
			book.blit_rect(tile,Rect2i(0,0,SIDE,SIDE),Vector2i(col,row)*SIDE)
	if "--preview" in OS.get_cmdline_user_args(): book.save_png("res://map/frontier_preview.png")
	book.fix_alpha_edges()
	book.generate_mipmaps()
	var stream := FileAccess.open("res://map/frontier_stampbook.bin",FileAccess.WRITE)
	if not stream:
		quit(1)
		return
	stream.store_buffer(book.get_data())
	stream.close()
	quit()

# Fibre flecks and small colour shifts break up large tile faces close in.
func _grain(tile: Image, slot: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = slot*1447
	for y in SIDE:
		for x in SIDE:
			var c := tile.get_pixel(x,y)
			if c.a<=.01: continue
			var paper := (.018*sin(x*.34+y*.21)+.018*cos(y*.36-x*.29))
			var light := 1.+rng.randf_range(-.105,.105)+paper
			var opacity := c.a
			if slot==56:
				var patch := .08*sin(x*.49+y*.2)+.09*sin(x*.22-y*.34)+.05*cos(y*.81)
				opacity *= clampf(.85+patch+rng.randf_range(-.18,.18),.45,1.)
			tile.set_pixel(x,y,Color(c.r*light,c.g*light,c.b*light,opacity))

func _open(x: float=0.,y: float=0.,w: float=1.,h: float=1.,rot: float=0.) -> void:
	_svg += '<g transform="translate(%.2f,%.2f) rotate(%.2f) scale(%.2f,%.2f)">'%[x,y,rot,w,h]
func _close() -> void:
	_svg += '</g>'
func _shade(c: String,t: float) -> String:
	return Color(c).lerp(Color.WHITE if t>0. else Color.BLACK,absf(t)).to_html(false)
func _mark(fill: String,stroke: String,width: float,a: float) -> String:
	var f := "none" if fill.is_empty() else "#"+fill
	return ' fill="%s" opacity="%.2f" stroke="#%s" stroke-width="%.2f"/>'%[f,a,stroke,width]
func _path(d: String,fill: String="",stroke: String=INK,width: float=0.,a: float=1.) -> void:
	_svg += '<path d="'+d+'"'+_mark(fill,stroke,width,a)
func _disk(x: float,y: float,r: float,c: String,a: float=1.,edge: float=0.) -> void:
	_svg += '<circle cx="%.2f" cy="%.2f" r="%.2f"'%[x,y,r]+_mark(c,INK,edge,a)
func _box(x: float,y: float,w: float,h: float,c: String,edge: float=0.,a: float=1.) -> void:
	_svg += '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f"'%[x,y,w,h]+_mark(c,INK,edge,a)
func _line(d: String,c: String,w: float=2.,a: float=1.) -> void:
	_path(d,"",c,w,a)

func _roof(c: String,reed: bool=false,finial: bool=false) -> void:
	_box(-42,-23,95,65,"151816",0.,.31)
	_box(-43,-28,91,62,INK,3.)
	_box(-45,-30,90,60,_shade(c,-.28),3.)
	_path("M-45 30L-25 0H25L45 30Z",c)
	_path("M-45 -30L-25 0H25L45 -30Z",_shade(c,.29))
	_path("M-45 -30L-25 0L-45 30Z",_shade(c,.05))
	for x in range(-39,40,3 if reed else 5):
		var k := minf(25.,float(abs(x)))
		var y := (1.-maxf(0.,(absf(x)-k)/20.))*27.
		_line("M%d %.2f v%.2f"%[x,-y,y*2.],INK,1.3,_dice.randf_range(.15,.55))
		_line("M%d %.2f v%.2f"%[x-1,-y,y*2.],"fff4ad",.86,.42)
	for side in [-1,1]:
		_line("M%d -30L%d 0L%d 30"%[44*side,25*side,44*side],_shade(c,.55),2.6)
		_line("M-45 %dH45"%[29*side],_shade(c,-.15),1.85)
	_line("M-30 1H30",INK,6.)
	_line("M-30 -1H30",BRASS if finial else _shade(c,.45),4.)
	if finial:
		for side in [-1,1]:
			for h in [-1,1]: _disk(45.*side,30.*h,3.8,BRASS,1.,1.)
			_disk(30.*side,-1,4.7,"f6df92",1.,1.4)
	if reed:
		for x in range(-40,41,3):
			_line("M%d 26v%.2f"%[x,_dice.randf_range(3.,7.)],c,1.5)

func _tent(c: String,ger: bool,royal: bool=false) -> void:
	_disk(6,7,44,INK,.39)
	_box(-11,34,22,17,"8e4934",2.)
	_disk(0,0,43,c,1.,3.)
	for i in 16:
		_open(0,0,1,1,float(i)*22.5)
		var value := cos(float(i)*PI/8.+.8)*.21
		_path("M0 0L-8.3 -41.7Q0 -43.7 8.3 -41.7Z",_shade(c,value))
		_line("M0 -41V-7",INK,1.2,.43)
		_close()
	if ger:
		_disk(0,0,38,"",.6,2.)
		_disk(0,0,11,"73311e",1.,2.)
		_disk(0,0,6,"272727")
		_line("M-7 0H7M0 -7V7",BRASS)
		if royal:
			for i in 8:
				_open(0,0,1.,1.,45.*i)
				_path("M-6 -26L0 -36L6 -26L0 -16Z","923029",INK,1.5)
				_disk(0,-26,2.4,BRASS)
				_close()
	else:
		_path("M-4 0L-10 41L6 42Z","69432e")
		_disk(0,0,6,INK)
		_line("M-4 8L5 -12M-8 -8L9 6M-12 0H10","cab085",2.4)

func _home(col: int,variant: int) -> void:
	var c: String = THATCH[col] if variant>0 else ROOF[col]
	if col in [4,5,6]:
		_open(0,0,.89,.89)
		_tent(c,col==4)
		_close()
		return
	if col in [0,3]:
		_box(-38,-40,76,80,"996636",3.)
		for y in range(-37,40,5): _line("M-38 %dH38"%y,"deb270",1.3)
		_box(-11,39,22,6,"70472c",1.5)
		if col==3: _open(0,0,.84,1.24)
		else: _open(0,0,1.,.89)
	else: _open(0,0,1.,1.)
	_roof(c,col in [0,3,7],col in [1,2])
	_close()

func _seat(col: int) -> void:
	# Common halls, a palace compound, stepped brick sanctuary, winter camp.
	if col==4:
		_tent(ROOF[col],true,true)
		return
	if col in [5,6]:
		_open(-6,0,.84,.84)
		_tent(ROOF[col],false)
		_close()
		_open(30,18,.4,.4,14.)
		_tent(THATCH[col],false)
		_close()
		_box(-40,29,25,11,"614736",2.)
		_line("M-38 32H-17M-38 36H-17",BRASS,1.6)
		return
	if col==2:
		_box(-38,-34,84,81,INK,0.,.45)
		_box(-42,-42,84,84,"a5583a",3.)
		_box(-12,33,24,17,"b77443",2.)
		for y in range(36,52,4): _line("M-12 %dH12"%y,"f1c274",1.8)
		for s in [1.,.77,.5,.28]:
			_open(0,0,s,s)
			_box(-35,-35,70,70,"88321b",2.)
			_path("M-35 35V-35H35Z","d3602e")
			_line("M-32 31V-32H33",BRASS,2.)
			for x in [-31,31]:
				for y in [-31,31]: _disk(x,y,6.,"ecaf62",1.,2.)
			_close()
		_disk(0,0,5.,BRASS)
		return
	var c: String = ROOF[col]
	if col==3 or col==7:
		_box(-42,-33,84,66,"906838",2.)
		for y in range(-31,34,4): _line("M-42 %dH42"%y,"deb270",1.)
		_open(-14,-3,.96,.78,90.)
		_roof(c,true,col==3)
		_close()
		for y in [-22,22]:
			_open(26,y,.54,.52)
			_roof(THATCH[col],true)
			_close()
		return
	_box(-38,-39,76,81,"a78758",3.)
	for x in [-1,1]:
		_open(34*x,8,.60,.37,90.)
		_roof(THATCH[col],col!=1)
		_close()
	_open(0,-18,1.,.76)
	_roof(c,col in [0,3],true)
	_close()
	_open(0,-18,.70,.46)
	_roof(_shade(c,.16),false,true)
	_close()
	_open(0,32,.48,.36)
	_roof(c,false,true)
	_close()
	_line("M0 2V20","e6cd98",5.)
	for x in [-16,16]: _disk(x,14,5.,"6e833c",1.,1.5)

func _stockade(col: int) -> void:
	if col in [4,5,6]:
		for i in 36:
			_open(0,0,1.,1.,i*10.)
			if i!=18:
				_line("M-5 -43H5",INK,9.)
				_line("M-5 -43H5","986a48",5.)
				_line("M0 -46V-42","e4b682",1.9)
			if i%9==0 and i!=18:
				_open(0,-43,.22,.29)
				_roof("8c5a36")
				_close()
			_close()
		_line("M-7 39V48M7 39V48",INK,4.)
		return
	var masonry := col in [1,2]
	var c := "baa87c" if masonry else "916940"
	for i in 4:
		_open(0,0,1,1,90.*i)
		var wall := "M-43 -42H-9M9 -42H43" if i==2 else "M-43 -42H43"
		_line(wall,INK,10.)
		_line(wall,c,6.)
		for x in range(-36,37,5):
			if i!=2 or abs(x)>9: _line("M%d -45v5"%x,"efd59a",1.5)
		_open(-42,-42,.24,.31)
		_roof(ROOF[col] if masonry else "78462c",false,true)
		_close()
		_close()
	_line("M-9 36V49M9 36V49",INK,4.)

func _canopy(col: int,variant: bool) -> void:
	var tops := ["7eaa46","769b48","8c9837","608d43","919047","477444","89906a","547e38"]
	var gold := ["99b652","95aa41","86b65b","bd8d39","c3ae63","98a954","a99165","c58735"]
	var c: String = gold[col] if variant else tops[col]
	_disk(7,8,35,"152416",.24)
	_disk(4,4,29,"152416",.25)
	if col==0 or (col==2 and variant):
		for i in 12:
			_open(0,0,1.,_dice.randf_range(.66,1.05),30.*i+_dice.randf_range(-6.,6.))
			var leaf := _shade(c,_dice.randf_range(-.47,.16))
			_path("M0 0Q-16 -23 7 -47Q15 -11 0 0Z",leaf,"233922",1.3)
			_line("M0 0Q-2 -26 7 -45",_shade(c,.45),1.4)
			for k in range(6,35,4):
				_line("M%d %dL%d %d"%[int(k/6.),k*-1,int(k/6.)-6,-k-5],_shade(leaf,.49),1.,.52)
			_close()
		_disk(-2,-3,4.2,"d9d574")
	elif col==5 or (col==7 and not variant):
		for branch in 4:
			var size := 1.-.19*branch
			for i in 12:
				_open(0,0,size,size*_dice.randf_range(.76,1.13),i*30.+branch*14.)
				var twig := _shade(c,-.38+branch*.18+_dice.randf_range(-.13,.14))
				_path("M-3 0L-9 -21L-6 -19L-5 -31L-3 -28L0 -47L5 -25L8 -29L6 -16L9 -20L4 0Z",twig,"142b1e",1.)
				_line("M0 -6V-35",_shade(twig,.38),1.6,.6)
				_close()
		_disk(-3,-3,4.,_shade(c,.42))
	else:
		var leaves := 23 if col in [4,6] else 44
		for i in leaves:
			var angle := i*2.4
			var at := Vector2.from_angle(angle)*sqrt(1.-float(i)/leaves)*34.
			var size := _dice.randf_range(6.,13.)
			var leaf := _shade(c,clampf((-at.x-at.y)/174.+float(i)/leaves*.22-.15,-.6,.34))
			_disk(at.x+3,at.y+4,size,"1b2915",.65)
			_disk(at.x,at.y,size,leaf)
			for j in 4:
				_disk(at.x-4+_dice.randf_range(-4.,5.),at.y-4+_dice.randf_range(-4.,5.),size*.28,_shade(leaf,.48),.43)

func _field(col: int) -> void:
	if col==1:
		for x in [-23,21]:
			for y in [-19,18]:
				_open(x,y,.9,.98,x*.08+y*.11)
				_box(-21,-17,42,34,"a5b74c" if x*y>0 else "7d9c67",2.4)
				for k in range(-14,17,5): _line("M-19 %dH19"%k,"d8db85",1.2)
				_close()
		_line("M-2 -37V37","a4c7a6",3.)
	elif col<4:
		for i in 4:
			_open(0,-29+i*19,1,1,-2*i)
			var c := ["91a953","7c9a62","c7a651","8eaa4f"]
			_path("M-44 4Q-35 -19 0 -12Q28 -3 43 -13L37 8Q28 15 -14 10L-42 12Z",c[(i+col)%4],"62542b",2.5)
			_line("M-40 8Q-28 -9 0 0Q28 9 40 1","d1d886",2.2)
			_line("M-35 2Q-22 -8 2 -4Q31 3 39 -5","374e2f",2.,.56)
			_close()
	elif col==4:
		_line("M-43 2L-32 -29L4 -39L35 -18L40 18L13 34M-43 2L-26 30L-11 34",INK,5.)
		_line("M-43 2L-32 -29L4 -39L35 -18L40 18L13 34M-43 2L-26 30L-11 34","c89c69",2.)
		for i in 5:
			_open(_dice.randf_range(-17.,17.),i*11.-24.,.39,.39,_dice.randf_range(-35.,35.))
			_beast()
			_close()
	else:
		for i in range(-1,2):
			_open(i*28.,i*-4.,.96,.98,i*4.)
			_box(-9,-32,18,70,INK,0.,.4)
			_line("M0 -37V36",INK,6.)
			_line("M0 -36V36","a6834d",2.)
			for y in range(-27,28,8):
				_box(-11,y,22,6,"e8b477" if col==5 else "c3c0a3",1.)
			_close()

func _beast() -> void:
	_path("M-30 -8Q-29 -19 -3 -12L25 -6L35 -8L42 1L31 7L21 6Q3 16 -18 13Q-34 10 -30 -8Z","a25e31",INK,4.)
	_line("M-27 0L-46 -4M16 -6L28 -4",INK,4.)
	_line("M-21 -8L8 -6","e3b677",3.)

# Small plots share four cells within a 128 px print. Large landmarks,
# conifers, stockades and all wind-driven foliage retain the full resolution.
func _district_prints(col: int, row: int) -> void:
	for quadrant in 4:
		var x := -32. if quadrant%2==0 else 32.
		var y := -32. if quadrant<2 else 32.
		_open(x,y,.49,.49)
		if row==0: _dwelling(col,quadrant)
		elif row==1: _workshop(col,quadrant)
		else:
			if quadrant==0:
				if col in [5,6]: _cure(col)
				else: _field(col)
			elif quadrant==1: _garden_patch(col)
			elif quadrant==2: _slipway(col)
			else: _formosa(col)
		_close()

func _deck(col: int) -> void:
	var timber := "8e6239" if col<4 else "77614d"
	_box(-42,-32,88,75,INK,0.,.36)
	_box(-45,-36,87,74,timber,2.4)
	for k in range(-32,39,7): _line("M-43 %dH41"%k,"d8ad71",2.,.66)
	for x in [-44,41]:
		for y in [-35,36]: _disk(x,y,3.8,BRASS,1.,2.)
	_box(10,38,19,10,"936532",2.)
	_line("M10 42H29","efc582",1.3)

func _frost() -> void:
	_line("M-37 -23L-9 -24M4 -24L27 -24M-28 1H11","c2d7dd",6.,.94)
	_line("M-35 -24H-17M12 -25H32M-24 -1H9","edf6f2",3.,.91)

func _shed(col: int,x: float,y: float,w: float,h: float,angle: float=0.,light: bool=false) -> void:
	_open(x,y,w,h,angle)
	var color: String = THATCH[col] if light else ROOF[col]
	if col==4: _tent(color,true)
	elif col==6: _tent(color,false)
	else:
		_roof(color,col in [0,3,7],col in [1,2])
		if col==5: _frost()
	_close()

func _dwelling(col: int,kind: int) -> void:
	if kind<2:
		_home(col,kind)
		if col==5: _line("M-22 -17L-8 -25L10 -27","eeeedd",5.2,.83)
		return
	var longhouse := kind==2
	match col:
		0: # Broad rafts with narrow side porches, staggered rooms on piles.
			_deck(col)
			if longhouse:
				_shed(col,-8.,-10.,.93,.7)
				_shed(col,23.,15.,.41,.4,90.,true)
			else:
				_shed(col,-17.,3.,.77,.68,90.,true)
				_shed(col,20.,-14.,.52,.46,87.)
		1: # Low wings around a screened tile court.
			_box(-40,-31,80,68,"bc985e",2.)
			_shed(col,0.,-23.,.98,.49)
			_shed(col,-29.,14.,.49,.4,90.,true)
			if longhouse: _shed(col,29.,14.,.49,.4,90.,true)
			else: _disk(20.,18.,11.,"537f6d",1.,1.8)
			_line("M-20 34H-6M6 34H23","633d2c",4.)
		2:
			if longhouse:
				_shed(col,0.,-13.,1.,.64)
				_shed(col,0.,20.,.75,.41,0.,true)
			else:
				_open(-14,-4,.79,.79)
				_seat(2)
				_close()
				_shed(col,32.,4.,.58,.36,90.)
		3:
			_deck(col)
			_shed(col,-12.,0.,.92,.94,90.,longhouse)
			if longhouse: _shed(col,30.,17.,.49,.44,90.)
			else: _disk(29.,-13.,11.,"d19432",1.,2.)
		4,5,6:
			_open(-12.,-7.,.84,.84)
			_tent(ROOF[col],col==4,longhouse and col==4)
			_close()
			if longhouse:
				_open(27.,20.,.46,.46)
				_tent(THATCH[col],col==4)
				_close()
			else:
				_box(26.,-17.,15.,49.,"9f8760",2.)
				_line("M27 -22V36M40 -22V36","d4c196",3.)
				_disk(32.,-7.,5.,"513d2e",1.,1.)
				_disk(32.,9.,5.,"523520",1.,1.)
		7:
			_shed(col,0.,-9.,1.04,.81,4.,longhouse)
			if longhouse: _shed(col,-21.,18.,.53,.39,90.)
			else:
				for x in [-28,0,28]: _box(x-9.,25.,19.,8.,"987952",2.)

func _workshop(col: int,kind: int) -> void:
	var north := col in [4,5,6]
	var dry := col in [0,3,7]
	if dry: _deck(col)
	if kind==0: # Smith's yard or hearth
		_shed(col,-16.,-8.,.78 if north else .73,.83,90. if dry else 0.)
		var cx := 24.
		var cy := 12. if dry else -7.
		_disk(cx,cy,19.,"756452" if north else "a96840",1.,3.)
		_disk(cx,cy,13.,INK)
		_disk(cx,cy,9.,"dd5122")
		_disk(cx-2.,cy-3.,5.,"ffde86")
		for i in 3: _line("M-28 %dH5"%(26+6*i),"443933",4.)
	elif kind==1: # Raised stores, baskets or winter caches
		if north:
			_cure(col)
			_shed(col,-12.,-13.,.6,.59,0.,true)
		else:
			for i in 2:
				_shed(col,-19.+34.*i,-8.,.79,.52,90.,i==1)
			for i in 4:
				_disk(-28.+19.*i,30.,8.,"dca556",1.,1.8)
				_disk(-30.+19.*i,27.,4.,"edd581")
	elif kind==2: # Covered exchange yard
		if north: _shed(col,0.,-18.,.62,.51)
		else: _shed(col,0.,-18.,.93,.56,0.,true)
		for j in 3:
			var x := -30+j*29
			var shade: String = ["9e4723","456979","cc7430","9d5e36","8d3221","4d5d55","614132","7e4634"][col]
			_box(x-11,6,24,28,shade,2.)
			for k in 2: _line("M%d 9V32"%(x-5+k*10),BRASS,4.)
	else: # A local school or meeting yard
		if north:
			_shed(col,-7.,-4.,.92,.91)
			_shed(col,28.,26.,.44,.45,0.,true)
		else:
			_shed(col,0.,-2.,.99,.91)
			_shed(col,0.,-5.,.66,.44,0.,true)
			for x in [-17,17]: _disk(x,34,8.,"53723e",1.,2.)

func _cure(col: int) -> void:
	for x in [-26,13]:
		_open(x,0.,.83,.87,float(col-5)*7.)
		_box(-11,-38,30,78,INK,0.,.35)
		for k in range(-37,38,10): _line("M-16 %dH16"%k,"cdaa73" if col==4 else "b4bec0",6.)
		_line("M-12 -40V40M12 -40V40","593821",4.)
		_close()

func _garden_patch(col: int) -> void:
	if col in [4,5,6,7]:
		if col==4:
			_open(3.,-4.,1.,1.,16.)
			_field(4)
			_close()
		else: _cure(col)
		return
	_open(0.,2.,.89,.94,-14.)
	_field(col)
	_close()
	_open(24.,-13.,.56,.55)
	_canopy(col,col==2)
	_close()

func _slipway(col: int) -> void:
	# Shore workers keep their boats on trestles within the town lot.
	var c: String = THATCH[col]
	for y in [-15,15]:
		_open(0.,y,1.,1.,5. if y<0 else -5.)
		_line("M-27 -13V13M21 -13V13","624727",4.)
		_path("M-49 0Q-12 -24 49 0Q-7 24 -49 0Z",c,INK,2.7)
		_line("M-39 0H41",INK,2.9)
		for x in range(-23,25,11): _line("M%d -6V6"%x,"efd091",2.)
		if col in [0,2]: _line("M-22 -14H26","dbb673",2.)
		_close()

func _slate(x: float,y: float,span: float) -> void:
	_open(x,y,span,span)
	_box(-42,-28,90,64,INK,2.,.49)
	_box(-44,-32,88,62,"494c4b",3.)
	for i in 6:
		for j in 5:
			var slab := "788384" if i<3 else "535758"
			_box(-43.+j*17.3,-31+i*10.,17.2,9.5,_shade(slab,_dice.randf_range(-.11,.16)),.9)
	_line("M-43 -2H43","bdb1a1",3.)
	_line("M-40 -30H40","cac5b4",2.)
	for i in range(-38,42,13): _disk(i,-1.,2.6,"cbb58e",1.,.8)
	_close()

# The fourth print of every field slot is reserved for Formosan village
# architecture. Roof stones and laced bamboo use separate roof silhouettes.
func _formosa(kind: int) -> void:
	match kind:
		0: _slate(0.,0.,1.04)
		1,2:
			_deck(0)
			_open(-6,-9,.82,.84,90. if kind==2 else 1.)
			_roof("bb9652",true)
			_close()
			for i in 4: _line("M19 %dH43"%(14+i*5),"dcc688",2.5)
		3:
			_slate(-7.,-6.,.94)
			_shed(3,23.,22.,.51,.45,90.)
		4:
			_slate(-9.,-13.,.84)
			_disk(22,21,17,"655648",1.,2.)
			_disk(22,21,11,"a24320")
			_disk(21,18,6,"e8b447")
			_line("M-36 17H-3M-35 26H-11","725030",5.)
		5:
			_deck(3)
			for x in [-18,18]: _shed(0,x,-2.,.67,.43,90.,true)
		6:
			_slate(0.,-19.,.9)
			for x in [-29,-10,9,28]:
				_disk(x,21,9.,"a87936",1.,2.)
				_disk(x-2.,18.,5.,"d9c46f")
		7:
			_box(-41,-33,81,69,"b59056",3.)
			_slate(0.,-13.,1.02)
			_line("M-27 21H8M-30 27H1","5b452d",3.)
			_open(30,22,.34,.34)
			_canopy(3,false)
			_close()

func _second_seat(col: int) -> void:
	match col:
		0:
			_deck(col)
			_shed(col,-8.,-10.,.96,.68)
			_shed(col,-22.,17.,.55,.37,4.,true)
			_shed(col,21.,12.,.51,.44,89.)
			_line("M-16 34L14 33","e4ae53",3.1)
		1:
			_box(-39,-38,78,78,"b1935d",2.)
			_box(-24,-5,48,33,"5d9285",1.6)
			_line("M0 -3V39","bc9162",5.)
			_shed(col,0.,-22.,1.01,.57)
			for x in [-32,32]: _shed(col,x,10.,.56,.28,90.,true)
			_shed(col,0.,31.,.34,.25)
		3:
			_deck(col)
			_shed(col,0.,-9.,1.02,.91)
			_shed(col,0.,-7.,.66,.46,0.,true)
			_shed(col,25.,23.,.39,.46,90.,true)
		7: _formosa(7)

func _trade(col: int) -> void:
	match col:
		0: # soft common ground, also used stretched for lanes
			for i in 20: _disk(sin(i)*3.,cos(i*2.)*3.,56.-2.*i,"c2a062",.08)
		1: # diffuse chimney puff
			for i in 20: _disk(0,0,47.-2.*i,"fff9eb",.086)
		4: _beast()
		7:
			_disk(6,6,34,INK,.36)
			_disk(0,0,30,"863e24",1.,3.)
			_disk(-4,-3,21,"eab765",1.,3.)
			_disk(-8,-8,11,"fdedaa")
