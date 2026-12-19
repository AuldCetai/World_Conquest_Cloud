extends "res://map/frontier_stampbook.gd"
## Offline companion atlas. Run headless with --script res://map/frontier_life_plates.gd
## after installing the frontier_stampbook.gd generator. All motifs are original
## overhead studies rather than surveyed architectural reconstructions.

func _initialize() -> void:
	_dice.seed = 140077
	var book := Image.create_empty(SIDE*8,SIDE*4,false,Image.FORMAT_RGBA8)
	for k in 32:
		_svg = '<svg width="128" height="128" xmlns="http://www.w3.org/2000/svg"><g transform="translate(64,64)" stroke-linejoin="round" stroke-linecap="round">'
		if k<8: _court(k)
		elif k<11: _garden(k)
		elif k<16: _habitat(k)
		elif k<24: _animal(k)
		elif k<28: _boat(k)
		else: _flight(k)
		var tile := Image.new()
		if tile.load_svg_from_string(_svg+'</g></svg>',2.)!=OK:
			push_error("Frontier artwork failed at %d"%k)
			quit(1)
			return
		tile.convert(Image.FORMAT_RGBA8)
		tile.resize(SIDE,SIDE,Image.INTERPOLATE_LANCZOS)
		if k!=30: _grain(tile,k)
		book.blit_rect(tile,Rect2i(0,0,SIDE,SIDE),Vector2i(k%8,floori(k*.125))*SIDE)
	if "--preview" in OS.get_cmdline_user_args(): book.save_png("res://map/frontier_life_preview.png")
	book.fix_alpha_edges()
	book.generate_mipmaps()
	var stream := FileAccess.open("res://map/frontier_life_plates.bin",FileAccess.WRITE)
	if not stream:
		quit(1)
		return
	stream.store_buffer(book.get_data())
	stream.close()
	quit()

func _court(k: int) -> void:
	for i in 14:
		var s := 49.-1.9*i
		_disk(sin(1.7*i)*5.,cos(i*2.)*5.,s,"d1e2e4" if k in [5,6] else "c3a169",.04)
	match k:
		0: # Lashed-plank yard, ribs, trestles, roofed timber store.
			for x in [-27,3,28]:
				_open(x,4,.72,.72,90.)
				for y in range(-19,20,6): _line("M-49 %dH46"%y,"865a30",3.)
				_path("M-52 0Q-7 -32 51 0Q-22 33 -52 0Z","7b401f",INK,2.)
				_line("M-45 0H43",BRASS,2.)
				for h in range(-31,32,8):
					var d := 12.-absf(h)*.128
					_line("M%d %.1fV%.1f"%[h,d,-d],"dfab68",1.8)
				_close()
			_open(-13,-31,.65,.38)
			_roof("bd8147",true)
			_close()
			_open(36,-27,.37,.38)
			_canopy(0,false)
			_close()
		1: # Double stone perimeter, ceremonial axis and paired pools.
			_box(-42,-41,88,87,"524431",3.)
			_box(-40,-39,80,78,"999755",3.)
			for i in 4:
				_open(0,0,1.,1.,90.*i)
				_line("M-41 -41H-8M8 -41H41","baae94",6.)
				_line("M-42 -43H-7M7 -43H42","ebe6ca",1.6)
				for x in range(-37,38,5):
					if abs(x)>9: _line("M%d -44V-38"%x,"655d4d",.86)
				_open(0,-41,.25,.19)
				_roof("94391f",false,true)
				_close()
				_close()
			_line("M0 -31V50M-36 0H36","dfc598",7.)
			for x in [-20,20]:
				_box(x-13,12,26,17,"57887d",1.8)
				_line("M%d 14v13h19"%(x-10),"9da98c",1.3)
				_open(x,-11,.38,.28,90.)
				_roof("707769",false,true)
				_close()
			for y in [-22,-4]:
				_open(0,y,.40,.245)
				_roof("c75030",false,true)
				_close()
		2:
			_box(-37,-34,74,68,"bc9359",2.)
			_line("M0 -32V51M-31 16H37","dbc093",6.)
			_open(0,-10,.68,.68)
			_seat(2)
			_close()
			for x in [-32,32]:
				for y in [-24,1,25]:
					_open(x,y,.23,.23)
					_seat(2)
					_close()
		3: _garden(9)
		4,5,6,7:
			for i in 8:
				var a := i*PI*.25+.28
				var x := 36.*cos(a)
				var y := 34.*sin(a)
				if i==2: continue
				_open(x,y,.25,.25,i*45.+80.)
				if k==7 or (i>4 and k==5): _roof("9b643b",true)
				else: _tent("e5c494" if i%2 else "aa8967",k==4)
				_close()
			if k in [6,7]:
				_open(4,-17,.25,.21)
				_field(6)
				_close()
			else:
				_open(0,-19,.3,.3)
				_tent("f6ead3",k==4,true)
				_close()
			_disk(0,0,8.,"7d5431",1.,1.4)
			for i in 7: _disk(6.*cos(i*.9),6.*sin(i*.9),1.85,"a6977e")

func _garden(k: int) -> void:
	if k==8:
		_path("M-48 -32L31 -45L48 -2L27 36L-16 46L-40 23Z","91a953","7b6e3a",2.)
		for j in 3:
			for i in 3:
				_open(-26+i*26,-24+j*24,1.,1.,-7.+i*2.)
				_box(-12,-10.7,24,21,["8c9d4f","63a181","bfaf4a"][(i+j)%3],.9)
				for h in range(-8,9,4): _line("M-10 %dH9"%h,"d5d888",1.2,.82)
				_close()
		_line("M-10 -38L-14 -7L-12 12L-17 42","9bb69b",2.4)
		_line("M-10 -38L-14 -7L-12 12L-17 42","cdf3cc",.87)
	else:
		for i in 5:
			_open(-5.+i,-34+i*16.,.86+.065*minf(i,4-i),.91,-8.+4*i)
			var c := ["91a951","bbad53","7b9942","688d46","90ad4a"]
			_path("M-49 10Q-31 -28 6 -14Q35 -1 46 -20L42 1Q29 15 8 8Q-28 -7 -38 16Z",c[(i+k)%5],"695632",2.3)
			_line("M-47 10Q-31 -23 6 -11Q35 2 44 -16","ded59c",1.8)
			for x in range(-26,38,5):
				var y := sin(x*.065)*6.-4.
				_disk(x,y,1.95,"495d25")
				_disk(x-.9,y-1.,1.4,"cbc858")
			_close()
	if k==10:
		_open(-23,9,.55,.55)
		_canopy(2,true)
		_close()
	else:
		_open(27,-22,.29,.26)
		_roof("b07831",true)
		_close()

func _habitat(k: int) -> void:
	if k==15:
		for i in 79:
			_open(_dice.randf_range(-32.,32.),_dice.randfn(0,13.),_dice.randf_range(.15,.55),_dice.randf_range(.09,.32),-4.)
			_disk(0,0,28.,"fff4de",.038)
			_line("M-28 0H17","fff6d8",_dice.randf_range(1.,4.),.18)
			_close()
		return
	for i in 4:
		var s := .39+i*.077
		var a := float(i)*2.4
		_open(cos(a)*(33.-5.*i),sin(a)*(32.-3.*i),s,s,i*95.)
		if k==11:
			for j in 13:
				var x := _dice.randf_range(-36.,36.)
				var y := _dice.randf_range(-32.,32.)
				_disk(x+2.,y+4.,9.,"413426",.51)
				_disk(x,y,7.,"968975")
				_line("M%.1f %.1fl5 -2"%[x-5.,y-3.],"e4d4a9",2.5)
		elif k==12: _canopy(0,i%2==1)
		elif k==13: _canopy(1,i%2==1)
		else:
			_canopy(5,false)
			for j in 17:
				_open(0.,0.,.97,_dice.randf_range(.43,.98),j*139.)
				_line("M-3 -10L0 -37L4 -16","a6c4cf",3.9,.85)
				_line("M-3 -14L-1 -37","eef7f7",2.5,.9)
				_close()
			_disk(-3.,-4.,7.,"e8f4f4",.9)
		_close()

func _animal(k: int) -> void:
	if k==22:
		_line("M-6 -38Q4 -2 -5 39",INK,6.)
		for y in [-36,36]:
			_disk(-5,y,13.,"b47636",1.,3.)
			_disk(-7,y-2,9.,"e8b56e")
		_disk(0,0,22.,"a43d22",1.,3.)
		_disk(4,0,18.,"dbb251",1.,3.)
		_disk(1,-2,9.,"f8db95")
		return
	var c: String = ["9c4b26","4b3832","ae957b","b1773f","e0d4ae","545952","e99642","895033"][k-16]
	_open(4,5,1.1,1.)
	_disk(-7,1,21.,"251c18",.33)
	_disk(18,1,15.,"251c18",.33)
	_close()
	_line("M-28 0Q-42 7 -50 -3",INK,6.)
	for x in [-17,18]:
		_line("M%d -17V18"%x,INK,7.)
		_line("M%d -15V17"%x,c,3.)
	_path("M-33 -5Q-26 -21 -7 -16L24 -10Q32 0 24 11L-12 16Q-36 14 -33 -5Z",c,INK,3.)
	_line("M-25 -8Q-16 -15 10 -7",_shade(c,.46),4.)
	_path("M13 -7L25 -15L29 -8Q51 -8 49 6L34 8L24 15L13 7Z",c,INK,3.)
	_line("M44 -4V4",INK,5.)
	_line("M21 0H35",_shade(c,.72),3.)
	if k in [17,19]:
		for x in [-13,6]:
			_disk(x,0,10.,_shade(c,-.26),1.,1.)
			_disk(x-2,-3,6.,_shade(c,.22))
	if k==17:
		_box(-15,-15,22,30,"9c3520",2.)
		_line("M-5 -14L14 -9L32 -5M-5 14L14 9L32 5","eece83",2.)
		_disk(-3,0,12.,"374855",1.,3.)
		_disk(-1,0,7.,"e5c7a6")
	if k in [18,21]:
		for side in [-1,1]:
			_open(30,0,1.,side)
			var horns := "M0 5Q-8 26 -18 29L-28 21M-16 28L-9 37M-8 20L5 27" if k==18 else "M0 5Q-1 25 -15 28"
			_line(horns,INK,6.)
			_line(horns,"ebdbb3",3.1)
			_close()
	if k==23:
		for i in 6: _disk(-20.+i*4.,6.*pow(-1.,i),2.6,"e4cc97")

func _boat(k: int) -> void:
	_path("M-58 -1Q-30 -8 0 -7L51 -1Q17 5 -51 8Z","e0fff8",INK,0.,.26)
	_path("M-44 3Q-24 -20 36 -7L52 3Q28 22 -44 3Z","17322f",INK,0.,.45)
	_path("M-45 0Q-14 -25 51 0Q-26 24 -45 0Z","ab6838",INK,2.7)
	_line("M-35 0Q-7 -16 42 0","f0c484",2.)
	for i in range(-31,33,8): _line("M%d -6V6"%i,"5c3821",2.8)
	for x in [-26,23]:
		_disk(x,0,5.,"394b53",1.,1.)
		_disk(x,-1,3.8,"efce8d")
	if k==25:
		for y in [-18,18]:
			_line("M-23 %dQ0 %d 28 %d"%[y,y+1,y],INK,3.)
			_line("M-23 %dH27"%y,"ddb769",1.6)
		_line("M-14 -18V18M10 -18V18","693b21",2.5)
	if k in [26,27]:
		_open(-3,-1,.4,.32)
		_roof("bda262" if k==27 else "9b3b22",true)
		_close()
	for y in [-1,1]:
		_open(0.,0.,1.,y)
		_line("M40 6Q13 17 -45 20","e5fff9",1.9,.63)
		_line("M-8 12Q-21 17 -55 14","e5fff9",2.,.57)
		_close()

func _flight(k: int) -> void:
	if k==30:
		for i in 18: _disk(0,0,47-i*2.3,"fff5df",.075)
	elif k==31:
		for i in 9: _disk(0,0,54-i*4.8,"fc8626",.22)
		_disk(-2,-3,16.,"fff3bc")
	else:
		var color := "353024" if k==28 else "efecdc"
		for y in [-1,1]:
			_open(0.,0.,1.,y)
			_path("M-5 3Q0 21 -20 53Q-9 52 14 31Q22 23 10 4Z",color,INK,2.)
			_line("M-13 47L3 39M-7 38L11 31","654e3a",2.)
			_close()
		_path("M-30 -12L-17 0L-30 12L-5 6Q20 11 25 0Q20 -11 -5 -6Z",color,INK,2.)
		_disk(17,-2,3.,"eab647")
