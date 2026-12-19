extends "res://map/frontier_stampbook.gd"
## Offline generator for the 9 x 4 regional fort atlas. Run headless:
## --script res://map/frontier_fort_art.gd [-- --preview]
## Stylised regional materials, not reconstructions of specific monuments.
## The surveyed approach terminates at (0, .79 * radius) in every plan.

const SIZE := 160
const ROWS := 9
const LEVELS := 4
const HARD := ["a3763d","ada892","b96642","877343","ad864b","8a7160","c7bcac","8e603c","656b6a"]
const CROWN := ["edcb80","dfd8b8","f1a655","d8b971","eac478","dce4e2","f4f4ee","c49b6a","bdc1b6"]
const SOIL := ["b39655","b3a078","bd8550","96834d","b69756","a3a99a","c5cecb","928458","9a9267"]
const PLAN := [
	"M-7 43L-32 31L-42 9L-34 -21L-10 -40L20 -37L39 -12L36 18L18 35L7 43",
	"M-7 39H-32V-34H32V39H7",
	"M-7 41H-17V32H-34V-11H-39V-21H-31V-35H31V-21H39V-11H34V32H17V41H7",
	"M-7 41L-24 34L-36 11L-42 -12L-16 -32L12 -42L34 -24L41 -4L26 10L32 29L7 41",
	"M-7 43Q-31 40 -42 15Q-53 -17 -22 -39Q0 -53 23 -39Q53 -15 42 17Q30 41 7 43",
	"M-7 40L-27 31L-39 -11L-12 -39L17 -33L36 -10L34 16L22 38L7 40",
	"M-7 38Q-34 40 -42 11L-39 -17Q-28 -38 3 -44Q25 -43 34 -23L42 11Q28 29 7 38",
	"M-7 42L-35 29L-39 -8L-26 -34L23 -35L39 -16L34 27L7 42",
	"M-7 39L-28 33L-33 10L-42 -6L-25 -37H17L36 -22L32 4L40 17L21 33L7 39"
]
# Roof pins follow bends in the corresponding outer curtain, in build order.
const TOWERS := [
	[[-34,-21],[36,18],[20,-37],[-32,31],[-42,9],[39,-12]],
	[[-32,-34],[32,39],[32,-34],[-32,39],[0,-34],[32,1]],
	[[-31,-35],[34,32],[31,-35],[-34,32],[-39,-17],[39,-17]],
	[[-42,-12],[32,29],[12,-42],[-24,34],[34,-24],[-16,-32]],
	[[-40,16],[22,-39],[-22,-39],[42,17],[0,-45],[-44,-9]],
	[[-12,-39],[34,16],[-27,31],[17,-33],[-39,-11],[36,-10]],
	[[-39,-17],[42,11],[3,-44],[-37,18],[34,-23],[20,30]],
	[[-26,-34],[34,27],[23,-35],[-35,29],[-39,-8],[39,-16]],
	[[-25,-37],[40,17],[36,-22],[-28,33],[-42,-6],[17,-37]]
]

func _initialize() -> void:
	var book := Image.create_empty(SIZE*LEVELS,SIZE*ROWS,false,Image.FORMAT_RGBA8)
	for r in ROWS:
		for stage in LEVELS:
			_dice.seed = 140041+r
			_svg = '<svg width="128" height="128" xmlns="http://www.w3.org/2000/svg"><g transform="translate(64,64)" stroke-linejoin="round" stroke-linecap="round">'
			_defence(r,stage)
			var tile := Image.new()
			if tile.load_svg_from_string(_svg+'</g></svg>',2.5)!=OK:
				push_error("Cannot rasterise regional fort %d, tier %d"%[r,stage])
				quit(1)
				return
			tile.convert(Image.FORMAT_RGBA8)
			tile.resize(SIZE,SIZE,Image.INTERPOLATE_LANCZOS)
			_weather(tile,r)
			book.blit_rect(tile,Rect2i(0,0,SIZE,SIZE),Vector2i(stage,r)*SIZE)
	if "--preview" in OS.get_cmdline_user_args(): book.save_png("res://map/frontier_forts_preview.png")
	book.fix_alpha_edges()
	book.generate_mipmaps()
	var stream := FileAccess.open("res://map/frontier_fort_art.bin",FileAccess.WRITE)
	if not stream:
		quit(1)
		return
	var pixels := book.get_data()
	stream.store_32(pixels.size())
	stream.store_buffer(pixels.compress(FileAccess.COMPRESSION_ZSTD))
	stream.close()
	quit()

func _weather(tile: Image, region: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 971+region
	for y in SIZE:
		for x in SIZE:
			var d := Vector2(x+.5,y+.5).distance_to(Vector2.ONE*SIZE*.5)
			var c := tile.get_pixel(x,y)
			if c.a<=.01: continue
			var grain := rng.randf_range(.906,1.093)+.018*sin(y*.49+x*.25)
			# Preserve a transparent mip apron even on the widest corner guard.
			var alpha := c.a*(1.-smoothstep(SIZE*.455,SIZE*.48,d))
			tile.set_pixel(x,y,Color(c.r*grain,c.g*grain,c.b*grain,alpha))

func _defence(r: int, stage: int) -> void:
	var line: String = PLAN[r]
	var snow := r in [5,6]
	var stone := stage>=2 and r in [1,2,8]
	var wall: String = HARD[r] if stage>0 else "946338"
	var cap: String = CROWN[r] if stage>0 or snow else "e5b97c"
	# Rough understory, grass lip or snow berm. No overhang on the drive.
	for i in 12:
		_disk(sin(i)*2.,cos(i)*2.,57.-1.9*i,"b4ced4" if snow else "5e6f39",.078)
	for i in 25:
		var az := i*2.4
		var point := Vector2.from_angle(az)*_dice.randf_range(45.,51.)
		if point.y>26. and absf(point.x)<16.: continue
		var s := _dice.randf_range(.082,.154)
		_open(point.x,point.y,s,s,float(i*57))
		if r in [4,6]:
			_disk(0,0,31.,"80735a" if r==4 else "82959d",.86)
			_disk(-5,-9,24.,"cbc08c" if r==4 else "edf7fa")
		else:
			_canopy(3 if r==8 else r,false)
			if snow: _disk(-4,-7,29.,"deecef",.74)
		_close()
	if stage>=2 and r in [1,2,7]:
		_line(line,"44472c",19.)
		_line(line,"5c887e" if r!=2 else "987447",16.)
		_line(line,"96b0a1" if r!=2 else "d29967",12.)
	_open(1.5,2.)
	_path(line+"Z","38261b","352b22",9.,.54)
	_close()
	_path(line+"Z",SOIL[r])
	_line(line,INK,7.+.8*stage)
	_line(line,wall,5.5+.68*stage)
	_svg += '<path d="'+line+'" fill="none" stroke="#432e22" stroke-width="5.6" stroke-dasharray="1.1 3.3" opacity=".76"/>'
	_line(line,cap,1.9 if not stone else 3.4)
	if stone: _line(line,_shade(wall,-.37),.92)
	# Courtyard axes and smaller, region-specific additions.
	var yard: String = "M0 39V13L-8 7H-20M-8 7L6 -11" if r in [3,5,7,8] else "M0 39V-13M-24 13H24"
	_line(yard,"714b30",5.,.53)
	_line(yard,"f0ddaf" if not snow else "f3f4db",3.,.85)
	_inside(r,stage)
	var count := stage*2
	for i in count:
		var point: Array = TOWERS[r][i]
		var span := .129+.019*stage
		_open(point[0],point[1],span,span,0. if stone else float(i*13))
		_tower(r,stage)
		_close()
	_gate(r,stage)

func _tower(r: int,stage: int) -> void:
	_box(-42,-39,84,78,"49382c",3.,.77)
	if r==8:
		_slate(0.,0.,1.02)
	elif r in [4,6]:
		_tent("e0c393" if r==4 else "93846f",r==4,stage==3)
	else:
		_roof(ROOF[r],r in [0,3,7],r in [1,2])
		if r==5: _frost()

func _gate(r: int,stage: int) -> void:
	# Entrance spans the 79% survey endpoint, independent of tier.
	var width := 6.+stage*.42
	_box(-width,32.,width*2.,24.,"866747",1.3)
	for j in range(34,56,3):
		_line("M%.1f %dH%.1f"%[-width+.6,j,width-.6],"e2c48e" if r!=8 else "b9c3bc",1.7)
	for side in [-1,1]:
		var x := width*float(side)
		_line("M%.1f 31V56"%x,INK,2.4)
		_line("M%.1f 31V55"%x,CROWN[r],1.2)
		_box(x-2.6,37,5.2,8.,HARD[r],1.5)
	if stage>0:
		_open(0.,40.,.168+.026*stage,.131+.023*stage)
		if r in [4,6]: _roof("946335",true)
		elif r==8: _slate(0.,0.,1.)
		else:
			_roof(ROOF[r],r!=1 and r!=2,stage>=2)
			if r==5: _frost()
		_close()

func _inside(r: int,stage: int) -> void:
	var span := .325+.037*stage
	match r:
		0: # Stepped wooden decks, slanted thatch on the windward side.
			_open(-1.,-7.,span,span,-7.)
			_second_seat(0)
			_close()
			if stage>=1: _shed(0,-18.,13.,.231,.18,21.,true)
			if stage>=2: _shed(0,20.,10.,.261,.186,97.)
			if stage>=3: _shed(3,8.,-27.,.225,.133)
		1: # Tiled north hall and pools along a stone forecourt.
			if stage==0: _shed(1,0.,-13.,span,.25)
			else:
				_open(0.,-7.,.52,.47)
				_second_seat(1)
				_close()
			if stage>=2:
				for x in [-15,15]:
					_box(x-8,16.,16.,12.,"609084",1.3)
					_line("M%d 18v7h9"%(x-6),"94c1af",.9)
			if stage>=3: _shed(1,0.,-26.,.36,.127,0.,true)
		2: # Brick inner sanctuary and twin flanking structures.
			if stage==0: _shed(2,0.,-10.,span,.27)
			else:
				_open(0.,-8.,span*.78,span*.78)
				_seat(2)
				_close()
			if stage>=1:
				for x in [-21,21]: _shed(2,x,-3.,.26,.136,90.,true)
			if stage>=2: _shed(2,0.,19.,.24,.15)
			if stage>=3:
				_line("M-17 16V-24H17V16",INK,3.)
				_line("M-17 16V-24H17V16","eeae6f",1.9)
		3: # A ridge path between narrow thatched halls.
			_shed(3,0.,-11.,span,.286,-28.)
			if stage>=1: _shed(0,-17.,10.,.23,.158,68.)
			if stage>=2: _shed(3,14.,14.,.24,.17,-21.,true)
			if stage>=3: _shed(3,24.,-13.,.18,.16,64.)
		4: # A corral and concentric arc of felt shelters.
			_open(0.,-10.,span*.86,span*.86)
			_tent("f1e4c9",true,stage>=2)
			_close()
			_line("M-20 1Q-25 16 -9 24M9 24Q22 17 20 2","604629",2.)
			for i in stage*2:
				var a := i*PI/3.+.16
				_shed(4,cos(a)*25.,sin(a)*26.-2.,.145,.145,0.,i%2==1)
		5: # Log watch house, a roofed winter cache and working hearth.
			_shed(5,1.,-9.,span*.81,.264,13.)
			if stage>=1: _shed(5,-16.,10.,.228,.154,75.)
			if stage>=2: _shed(6,16.,18.,.18,.17)
			if stage>=3: _shed(5,23.,-2.,.219,.14,90.,true)
			_disk(-2.,14.,4.,"564737",1.,.75)
			_disk(-2.,14.,2.2,"e48226")
		6: # Low snow windbreak enclosing a cluster of hide lodges.
			_open(1.,-8.,span,span)
			_seat(6)
			_close()
			if stage>=1: _shed(6,-16.,11.,.23,.22)
			if stage>=2: _shed(6,16.,16.,.2,.19)
			if stage>=3:
				_line("M-29 12Q-28 -26 0 -29Q28 -26 28 8","5e5147",3.9)
				_line("M-29 12Q-28 -26 0 -29Q28 -26 28 8","dfe8df",2.)
		7: # Twin timber wings, fish racks and central watch house.
			_shed(7,0.,-14.,span,.24,0.,true)
			if stage>=1: _shed(7,19.,6.,.27,.17,90.)
			if stage>=2: _shed(7,-20.,5.,.293,.155,90.)
			if stage>=3:
				_open(-9.,19.,.15,.168)
				_cure(7)
				_close()
		8: # A slate stronghouse above lashed bamboo sheds.
			_slate(0.,-12.,span)
			if stage>=1: _shed(0,-14.,11.,.25,.18,83.,true)
			if stage>=2: _shed(0,19.,6.,.24,.16,84.,true)
			if stage>=3:
				_slate(8.,21.,.19)
				_line("M-24 13L-28 -22H23V12","49474a",4.)
				_line("M-24 13L-28 -22H23V12","bebfac",1.9)
