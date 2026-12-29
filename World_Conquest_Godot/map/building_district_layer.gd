extends MeshInstance2D
## Completed construction, grouped into world-space atlas meshes.
## Every type keeps its own reserved plots as other industries grow or close.
const ATLAS := "res://Assets/graphics_lab/building_objects.png"
const THRESHOLDS := [1, 4, 10, 20]
const RoadState = preload("res://map/road_development.gd")
# Summit and projected snow apron in Japan's world coordinates.
const FUJI := Vector2(1724.0,1555.91)
const FUJI_RADII := Vector2(10.0,10.0/1.24)
const ENTRY_OFFSET := .975
# A single retained batch for completed Japanese schools. Coordinates
# follow each street's rotation and stay inside its reserved 40 x 40 lot.
class AcademyBatch extends MeshInstance2D:
	var vertices := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var site := Transform2D.IDENTITY
	var coverage_uv := PackedVector2Array()

	func _face(points: PackedVector2Array, tint: Color, coverage:=PackedVector2Array()) -> void:
		var start := vertices.size()
		if coverage.is_empty(): coverage.resize(points.size())
		coverage_uv.append_array(coverage)
		for p: Vector2 in points:
			vertices.append(site * (p - Vector2(20,20)))
			colors.append(tint)
		for index in range(2,points.size()):
			indices.append_array(PackedInt32Array([start,start+index-1,start+index]))

	func _slab(x: float, y: float, w: float, h: float, tint: Color) -> void:
		# Filter the little roof ridges and posts in screen space, using the
		# same retained coverage pass as the Japanese harbors and bridges.
		var half_size:=Vector2(w,h)*.5
		var center:=Vector2(x,y)+half_size
		var span:=half_size+Vector2.ONE*(.045/site.x.length())
		var mask:=span/half_size
		var flip:=Vector2(1,-1)
		_face(PackedVector2Array([center-span,center+span*flip,center+span,center-span*flip]),tint,
			PackedVector2Array([-mask,mask*flip,mask,-mask*flip]))

	func _hall() -> void:
		_slab(2,3,37,35,Color("#3823198e"))
		_slab(1,2,37,34,Color("#634b39"))
		_slab(2,3,35,32,Color("#baa27b"))
		_slab(17.5,16,6,24,Color("#998565"))
		for i in 6:
			_slab(18,22+i*3,5,2.4,Color("#d7c299"))
		for x: int in [13,26]:
			_slab(x,23,2,2,Color("#6c543c"))
			_slab(x,22,2,2,Color("#e2ca84"))
			_slab(x,29,2,2,Color("#6c543c"))
			_slab(x,28,2,2,Color("#e2ca84"))
		# Paired tile-roofed galleries flanking the open courtyard.
		for x: int in [3,29]:
			_slab(x,11,9,21,Color("#604132"))
			_slab(x,11,4,19,Color("#5a726e"))
			_slab(x+4,11,4,19,Color("#384547"))
			for y in range(18,30,2):
				_slab(x,y,8,.5,Color("#293336"))
			_slab(x+3,11,1.3,20,Color("#aab298"))
		# Main hall with four pitched planes, gold ridge and dark eaves.
		_slab(3,4,35,15,Color("#492c26"))
		_face(PackedVector2Array([Vector2(2,2),Vector2(38,2),Vector2(30,9),Vector2(10,9)]),Color("#799487"))
		_face(PackedVector2Array([Vector2(2,2),Vector2(10,9),Vector2(2,17)]),Color("#4e726e"))
		_face(PackedVector2Array([Vector2(38,2),Vector2(38,17),Vector2(30,9)]),Color("#243b3d"))
		_face(PackedVector2Array([Vector2(2,17),Vector2(10,9),Vector2(30,9),Vector2(38,17)]),Color("#385760"))
		_slab(1,1,38,1.3,Color("#384847"))
		for x in range(4,38,2):
			_slab(x,2,.48,15,Color("#1c2a3355"))
		_slab(7,8,26,2.5,Color("#5e422c"))
		_slab(7,8,26,1.5,Color("#edc677"))
		_slab(7,7,2.2,3,Color("#f8d993"))
		_slab(30,7,2.2,3,Color("#f8d993"))
		_slab(14,17,12,3,Color("#8e4328"))
		_slab(16,19,8,1,Color("#f5d69f"))
		_slab(16,20.5,8,1,Color("#e6bc8c"))
		_slab(12,32,16,5,Color("#64291c"))
		_slab(10,32,20,2,Color("#c56839"))
		_slab(16,34,8,1,Color("#f6cb75"))

	func rebuild(sites: Array[Dictionary]) -> void:
		mesh = null
		vertices.clear()
		colors.clear()
		coverage_uv.clear()
		indices.clear()
		for plot: Dictionary in sites:
			site = Transform2D(plot.angle,plot.point).scaled_local(Vector2.ONE * float(plot.width) * .79 / 40.0)
			_hall()
		if vertices.is_empty(): return
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_TEX_UV] = coverage_uv
		arrays[Mesh.ARRAY_INDEX] = indices
		var batch := ArrayMesh.new()
		batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		mesh = batch

# New Japanese lots share one mipmapped sheet, rasterized on first use. Each
# miniature is strictly overhead. Roof planes, yards, gates and work areas are
# in plot coordinates, so the complete buildings follow the street angle.
class QuarterAtlas:
	const TYPES := [
		"Fishery", "Lumber Camp", "Warehouse", "Caravan Station", "Trade Center",
		"Barracks", "Training Ground", "Stable", "Archery School", "Yari School",
		"Military Academy", "Gunsmith", "Cannon Foundry", "Temple School", "Library",
		"Printing House", "Tax Office", "Granary", "Post Station"
	]
	const TILE := ["#898b82","#464e54","#303b44","#6b7376","#bec1af"]
	const STRAW := ["#cca46e","#997341","#745133","#b98e56","#e7c295"]
	const JADE := ["#82a099","#456d70","#2d4549","#578080","#eac277"]
	const RUSSET := ["#bc7152","#934e3a","#6f362e","#96513f","#dfac7a"]
	const STALL := '<path d="M1 1H19V12H1Z" fill="#392923"/><path d="M0 0H18V10H0Z" fill="#e1c49b"/><path d="M1 0H4V10H1ZM7 0H10V10H7ZM13 0H16V10H13Z" fill="#ab5440"/>'
	const PALLET := '<path d="M1 1H13V12H1Z" fill="#583c2e"/><path d="M0 0H11V10H0Z" fill="#c49358"/><path d="M2 0V10M8 0V10M0 4H11" stroke="#67472f" stroke-width="1.2"/>'
	const TUB := '<circle r="5" cx="1" cy="1" fill="#48352a"/><circle r="4.3" stroke="#77482e" fill="#d4ab73"/><circle r="2.7" fill="#865435"/>'
	const GATE := '<path d="M-10 0H10V5H-10Z" fill="#512b1f"/><path d="M-12 -1H12V2H-12Z" fill="#bc5637"/><path d="M-8 -1H-5V2H-8ZM5 -1H8V2H5Z" fill="#f3c06b"/>'
	static var _texture: Texture2D

	static func _place(shape: String, x: int, y: int, angle := 0) -> String:
		return '<g transform="translate(%d %d) rotate(%d)">%s</g>' % [x,y,angle,shape]

	static func _roof(x: int, y: int, width: int, height: int, tones: Array, angle := 0) -> String:
		# Centred hipped roof, eave shadow and fine parallel tile seams.
		var planes := '<path d="M-19 -9H22V12H-19Z" fill="#34251d" opacity=".8"/>'
		planes += '<path d="M-20 -10H20L11 0H-11Z" fill="%s"/><path d="M-20 10H20L11 0H-11Z" fill="%s"/><path d="M20 10L11 0L20 -10Z" fill="%s"/><path d="M-20 10L-11 0L-20 -10Z" fill="%s"/>' % tones.slice(0,4)
		planes += '<path d="M-20 -10H20V10H-20ZM-20 -10L-11 0L-20 10M20 -10L11 0L20 10" stroke="#382f26" stroke-width="1.3" fill="none"/>'
		planes += '<path d="M-16 -9V9M-12 -9V9M-8 -9V9M-4 -9V9M0 -9V9M4 -9V9M8 -9V9M12 -9V9M16 -9V9" stroke="#141819" opacity=".32"/>'
		planes += '<path d="M-13 1H13" stroke="#3b2b1f" stroke-width="3"/><path d="M-13 0H13" stroke="%s" stroke-width="2"/>' % tones[4]
		return _place('<g transform="scale(%f %f)">%s</g>' % [width/40.,height/20.,planes],x,y,angle)

	static func _model(kind: String) -> String:
		var s := '<path d="M12 7L53 8L58 21L56 52L46 58L10 56L6 42L7 16Z" fill="#3c2a22" opacity=".26"/>'
		s += '<path d="M10 6L52 7L56 20L54 50L44 56L9 54L5 41L6 15Z" fill="#aa936d" opacity=".82"/>'
		s += '<path d="M10 10L49 11L52 48L42 53L12 50L8 16Z" fill="#b59d76" opacity=".74"/>'
		match kind:
			"Fishery":
				s += _roof(29,15,43,17,STRAW,-4)
				s += '<path fill="#465954" stroke="#75553c" stroke-width="2" d="M9 29H28V50H9ZM34 27H49V47H34Z"/><path stroke="#bce0c7" stroke-width="1.2" fill="none" d="M11 32L25 46M11 44L24 31M37 33H47M37 39H47M13 38H24"/>'
				s += _place(TUB,50,51)
			"Lumber Camp":
				s += _roof(18,23,35,17,STRAW,83)
				s += '<path d="M30 13H52L51 44H30Z" fill="#62432d"/><path stroke="#d4a266" stroke-width="4" d="M32 10V42M38 14V45M44 11V40M50 16V44"/><path stroke="#745438" stroke-width="2" d="M30 18H52M30 36H52"/>'
				s += _place(TUB,15,48) + _place(TUB,25,48)
			"Warehouse":
				s += _roof(29,16,45,19,TILE)
				s += _roof(18,39,23,18,TILE,90)
				for x in [30,43]:
					for y in [29,41]: s += _place(PALLET,x,y)
			"Caravan Station":
				s += _roof(31,13,44,13,STRAW)
				s += _roof(13,36,31,11,RUSSET,90)
				s += '<path d="M28 22V54M44 22V54" stroke="#907452" stroke-width="2"/><path d="M29 25H43V46H29Z" fill="#68513a"/><path d="M31 25H41V43H31Z" fill="#ede0bb"/><path stroke="#ac8b5a" stroke-width="2" d="M30 30H42M30 38H42"/>'
				s += _place(TUB,50,47)
			"Trade Center":
				s += _roof(33,16,47,19,JADE)
				s += _roof(46,39,22,14,TILE,90)
				s += _place(STALL,11,30) + _place(STALL,10,43) + _place(TUB,34,41)
			"Barracks":
				for y in [14,29,44]: s += _roof(30,y,42,12,TILE)
				s += _place(GATE,30,53)
			"Training Ground":
				s += _roof(17,21,30,14,STRAW,90)
				s += '<path fill="none" stroke="#997a50" stroke-width="3" d="M29 14L47 13L48 46L17 48"/><path stroke="#934530" stroke-width="4" d="M31 19V24M42 19V24M31 34V39M42 34V39"/>'
				s += _place(GATE,30,53)
			"Stable":
				s += _roof(30,15,45,17,STRAW)
				s += '<path fill="#90774d" stroke="#674929" stroke-width="2" d="M11 26H51V49H11Z"/><path stroke="#efcb94" stroke-width="2" d="M21 25V50M31 25V50M41 25V50M11 31H51"/><path stroke="#543527" stroke-width="5" stroke-linecap="round" d="M16 37V43M26 33V40M46 35V42"/>'
			"Archery School":
				s += _roof(16,30,44,16,JADE,90)
				for y in [14,30,46]:
					s += _place('<circle r="5.7" stroke="#70402d" fill="#f3ddb5"/><circle r="3" fill="#a44032"/>',46,y)
				s += _place(GATE,31,54)
			"Yari School":
				s += _roof(32,16,44,18,TILE)
				s += '<path stroke="#725438" stroke-width="2" d="M10 28H50M10 46H50"/><path stroke="#d7bb79" stroke-width="3" d="M15 26V50M21 26V50M27 26V50M37 26V50M43 26V50M49 26V50"/>'
				s += _place(GATE,31,53)
			"Military Academy":
				for x in [14,48]: s += _roof(x,34,32,12,TILE,90)
				s += _roof(31,16,46,19,RUSSET)
				s += '<path fill="#a04430" d="M31 26L39 35L31 44L23 35Z"/><circle cx="31" cy="35" r="4" fill="#eac67e"/>'
				s += _place(GATE,31,52)
			"Gunsmith":
				s += _roof(18,29,42,16,TILE,90)
				s += _roof(39,16,26,16,RUSSET)
				s += _place(TUB,36,32) + _place(TUB,47,33) + _place(PALLET,32,42)
				s += '<path fill="#312e2b" stroke="#8b6444" stroke-width="2" d="M33 11H43V21H33Z"/>'
			"Cannon Foundry":
				s += _roof(27,14,39,14,RUSSET)
				s += '<circle cx="35" cy="36" r="16" fill="#746254" stroke="#543526" stroke-width="2"/><circle cx="35" cy="36" r="11" fill="#3e342c"/><circle cx="35" cy="36" r="7" fill="#ba5129"/><circle cx="35" cy="36" r="4" fill="#f5a647"/>'
				s += _place(TUB,13,29) + _place(TUB,13,42)
			"Temple School":
				s += _roof(31,21,46,24,JADE)
				s += _roof(31,21,27,15,RUSSET)
				s += '<path stroke="#f1d8ac" stroke-width="3" d="M24 37H38M24 42H38M24 47H38"/>'
				s += _place(GATE,31,52)
			"Library":
				s += _roof(17,29,40,17,JADE,90)
				s += _roof(42,29,40,17,JADE,90)
				s += _roof(30,27,22,15,TILE)
			"Printing House":
				s += _roof(29,16,44,17,TILE)
				s += _roof(44,40,25,14,STRAW,90)
				s += '<path fill="#704b34" d="M10 28H33V50H10Z"/><path fill="#f3e5c4" d="M12 30H20V38H12ZM23 30H31V38H23ZM12 41H20V48H12ZM23 41H31V48H23Z"/>'
			"Tax Office":
				s += _roof(31,17,42,18,RUSSET)
				s += _roof(19,38,19,16,TILE)
				s += _place(PALLET,36,30) + _place(PALLET,40,42) + _place(GATE,30,52)
			"Granary":
				for x in [18,43]:
					for y in [19,42]:
						s += _place('<circle cx="1" cy="2" r="11" fill="#805737"/><circle r="10" stroke="#8f623b" fill="#cd9b52"/><path d="M-10 0H10M0 -10V10M-7 -7L7 7M7 -7L-7 7" stroke="#f0c77c" stroke-width="1.5"/><circle r="3" fill="#8f623b"/>',x,y)
			"Post Station":
				s += _roof(20,25,33,18,RUSSET,90)
				s += _roof(42,39,22,16,STRAW)
				s += _place(GATE,31,52) + _place(PALLET,37,13)
		return '<g transform="translate(2 2) scale(.93)">' + s + '</g>'

	static func sheet() -> Texture2D:
		if _texture != null: return _texture
		# Identical dimensions to the shared atlas. Empty margins keep paint
		# clear of adjacent plots under filtering and oblique street rotation.
		var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="384" height="768" viewBox="0 0 256 512">'
		for i in TYPES.size():
			svg += _place(_model(TYPES[i]), (i % 4) * 64, floori(i / 4.0) * 64)
		var surface := Image.new()
		if surface.load_svg_from_string(svg + "</svg>") != OK:
			push_error("Cannot draw the Japanese district atlas")
			return null
		surface.generate_mipmaps()
		_texture = ImageTexture.create_from_image(surface)
		return _texture

# Additional homes occupy the free lots beside completed workshops. The
# baked footprints already clear the street, other buildings and water.
class ResidentialBatch extends MeshInstance2D:
	const Preview = preload("res://map/japan_closeup.gd")
	const BLUE = ["#92a7a5","#304353","#223239","#56717a","#e8ddba"]
	const REED = ["#efc47c","#8e5c34","#624229","#bc8546","#ffe29b"]
	const CLAY = ["#da8561","#873b28","#5b2820","#aa5234","#f6d69d"]
	const TILE = ["#969886","#52483f","#393330","#837262","#f6dfae"]
	const WELL = '<circle cx="45" cy="45" r="8" fill="#60422e"/><circle cx="44" cy="43" r="6" fill="#447481" stroke="#e0c89b" stroke-width="2"/>'
	const YARD = '<path d="M7 14L21 6L53 11L58 29L54 53L32 58L9 53L5 38Z" fill="#644833" opacity=".58"/><path d="M8 12L19 6L53 9L55 24L52 50L32 55L10 51L4 33Z" fill="#c6a575" opacity=".88"/>'
	const DUST = '<path fill="#60422e" opacity=".10" d="M5 19Q1 8 21 5T58 14L62 44Q56 60 41 59L17 61Q3 55 5 19Z"/><path fill="#54341e" opacity=".14" d="M12 14L36 8Q53 6 55 23L52 48L42 56L14 54L8 34Z"/><path fill="#dfb677" opacity=".16" d="M16 17L45 13L52 41L36 52L13 47Z"/>'
	const WALK = '<path d="M2 32 Q19 21 34 31T62 32" stroke="#63371e" stroke-width="29" opacity=".34" fill="none"/><path d="M2 32 Q19 21 34 31T62 32" stroke="#daba8b" stroke-width="18" opacity=".78" fill="none"/>'
	static var _sheet: Texture2D
	var districts: Array[Dictionary] = []
	var _quad_indices := PackedInt32Array()
	var dirty := true

	static func _tree(blossom: bool) -> String:
		var colors := ["#965851","#cd8681","#f5aba0","#ffdbbf"] if blossom else ["#283623","#415627","#648038","#9baf58"]
		return '<circle r="11" cx="2" cy="3" fill="#2a271e" opacity=".55"/><circle r="10" fill="%s"/><circle cx="5" cy="-1" r="6" fill="%s"/><circle cx="-4" cy="3" r="6" fill="%s"/><circle cx="-2" cy="-5" r="6" fill="%s"/>' % colors

	static func _tile(i: int) -> String:
		if i == 15: return WALK
		if i == 14: return DUST
		var art := YARD
		if i < 8:
			var tones: Array = [BLUE,REED,TILE,BLUE,REED,CLAY,TILE,BLUE][i]
			art += QuarterAtlas._roof(30,23,49,26,tones)
			match i % 4:
				0: art += QuarterAtlas._place(QuarterAtlas.PALLET,10,40) + WELL
				1: art += QuarterAtlas._roof(20,40,26,19,TILE,87) + QuarterAtlas._place(_tree(false),47,46)
				2: art += QuarterAtlas._place(_tree(i == 6),16,45) + QuarterAtlas._roof(42,46,26,14,BLUE)
				3: art += QuarterAtlas._place(QuarterAtlas.STALL,9,38) + QuarterAtlas._place(QuarterAtlas.STALL,32,39)
		elif i < 11:
			art += QuarterAtlas._roof(32,32,53,35,[BLUE,REED,TILE][i-8])
			art += QuarterAtlas._place(_tree(false),11,51)
		elif i == 11:
			art += QuarterAtlas._roof(32,22,47,24,BLUE) + QuarterAtlas._roof(32,21,29,14,CLAY)
			art += '<path d="M32 36V55" stroke="#efdcb9" stroke-width="9"/>'
			art += QuarterAtlas._place(QuarterAtlas.GATE,32,47) + QuarterAtlas._place(_tree(true),13,42)
		elif i == 12:
			art += QuarterAtlas._roof(17,26,40,20,REED,90) + QuarterAtlas._roof(43,38,34,19,BLUE,87)
		else:
			art += QuarterAtlas._roof(18,23,31,20,TILE,90) + WELL
			art += QuarterAtlas._place(_tree(false),17,47) + QuarterAtlas._place(_tree(true),44,17)
		return art

	static func _atlas() -> Texture2D:
		if _sheet != null: return _sheet
		var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="384" height="384" viewBox="0 0 256 256">'
		for i in 16:
			svg += QuarterAtlas._place(_tile(i), (i % 4) * 64, floori(i / 4.0) * 64)
		var surface := Image.new()
		if surface.load_svg_from_string(svg + "</svg>") != OK:
			push_error("Cannot draw the Japanese residential atlas")
			return null
		surface.generate_mipmaps()
		_sheet = ImageTexture.create_from_image(surface)
		return _sheet

	static func _quad(vertices: PackedVector2Array, uv: PackedVector2Array, center: Vector2, axis: Vector2, across: Vector2, tile: int) -> void:
		vertices.append(center - axis - across)
		vertices.append(center + axis - across)
		vertices.append(center - axis + across)
		vertices.append(center + axis + across)
		var origin := Vector2(tile % 4, floori(tile / 4.)) * .25
		uv.append(origin + Vector2(.004,.004))
		uv.append(origin + Vector2(.246,.004))
		uv.append(origin + Vector2(.004,.246))
		uv.append(origin + Vector2(.246,.246))

	static func _lots(district: Dictionary) -> void:
		var plan: Dictionary = district.plan
		if plan.get("resident_mask") == district.used: return
		var vertices := PackedVector2Array()
		var uv := PackedVector2Array()
		var walks := PackedVector2Array()
		var walk_uv := PackedVector2Array()
		var shrine := false
		var radius: float = district.radius
		for i in mini(plan.points.size(), 17 + 3 * int(district.count)):
			if int(district.used) & (1 << i): continue
			var address: Vector2 = plan.addresses[i]
			var lane: int = int(address.x)
			var last: int = district.ends[lane]
			if last == 0 or int(address.y) > last + 1: continue
			var point: Vector2 = plan.points[i]
			var street: Vector2 = plan.lanes[lane][mini(last,int(address.y))]
			var towards := street - point
			if towards.length_squared() > radius * radius * .22: continue
			var width: float = plan.widths[i]
			var angle: float = plan.angles[i]
			# Face the nearest lane without rotating a house out of its plot.
			angle += roundf((towards.angle() - PI/2. - angle)/(PI/2.)) * (PI/2.)
			var axis := Vector2.from_angle(angle) * width * .5
			var tile := posmod(hash(point),13)
			if not shrine and width > .145 * radius and district.count >= 5:
				tile = 11
				shrine = true
			elif tile >= 11:
				tile += 1
			var side := -axis.orthogonal()
			_quad(walks,walk_uv,point,axis*1.55,side*1.55,14)
			if width > 1.22 and tile != 11:
				# Large plains parcels carry a row of smaller roofs around a common yard.
				_quad(vertices,uv,point - axis*.48 - side*.46,axis*.52,side*.52,tile)
				_quad(vertices,uv,point + axis*.51 - side*.43,axis*.48,side*.48,(tile+5)%11)
				_quad(vertices,uv,point - axis*.43 + side*.53,axis*.49,side*.49,(tile+9)%11)
				if width > 1.86:
					_quad(vertices,uv,point + axis*.52 + side*.51,axis*.47,side*.47,13)
			else:
				_quad(vertices,uv,point,axis,side,tile)
			if towards.length_squared() < radius * radius * .093:
				_quad(walks,walk_uv,point + towards*.5,towards*.5,towards.normalized().orthogonal()*radius*.029,15)
		walks.append_array(vertices)
		walk_uv.append_array(uv)
		plan.resident_mask = district.used
		plan.homes = walks
		plan.home_uv = walk_uv

	func set_zoom(zoom: float) -> void:
		var opacity := smoothstep(7.,11.,Preview.visual_zoom(zoom)) if Preview.enabled else 0.
		visible = opacity > .001
		if not visible: return
		self_modulate = Color(.97,.98,.98,opacity*.93)
		if not dirty: return
		dirty = false
		var vertices := PackedVector2Array()
		var uv := PackedVector2Array()
		for district: Dictionary in districts:
			_lots(district)
			vertices.append_array(district.plan.homes)
			uv.append_array(district.plan.home_uv)
		# Homes and paths share the same quad topology across districts.
		# Keep its largest prefix instead of allocating an array per roof.
		var count := (vertices.size() / 4) * 6
		for start in range(_quad_indices.size() / 6 * 4,vertices.size(),4):
			_quad_indices.append_array(PackedInt32Array([start,start+1,start+2,start+2,start+1,start+3]))
		var indices := _quad_indices if _quad_indices.size() == count else _quad_indices.slice(0,count)
		if not vertices.is_empty() and texture == null: texture = _atlas()
		var layer := get_parent()
		if layer is ResidentialBatch: layer = layer.get_parent()
		mesh = layer._sprite_mesh(vertices,uv,indices)

var _residential: ResidentialBatch
var _annexes: MeshInstance2D
var _academies: AcademyBatch
var placed_counts: Dictionary = {}
var mesh_builds := 0
var placements: Dictionary:
	get:
		var result := {}
		for id: String in placed_counts:
			result[id] = _objects(id, placed_counts[id])
		return result
var _data
var _levels := {}
var _districts := {}
var _approaches := {}
var _island_towns := {}
var _island_mines := {}
var _sites_loaded := false
var _kinds: Array = []
var _layouts: Array = []
var local_lane_count := 0
var cottage_count := 0
var _plans := {}
var _town_batches := {}
# Live campaigns stream small patches. Keep each group in world coordinates
# so the renderer can cull it without involving the camera or rebuilding it.
const PAGE_SIZE := 320.0
class Page:
	var ids := {}
	var batch: TownBatch
	var houses := ResidentialBatch.new()
	var lanes := MeshInstance2D.new()
	var shops := MeshInstance2D.new()
	var annexes := MeshInstance2D.new()

	func dispose() -> void:
		for node: MeshInstance2D in [houses, lanes, shops, annexes]:
			node.get_parent().remove_child(node)
			node.queue_free()

var _pages := {}
var _pending_pages := {}
var _page_window := Rect2i()
var _smoke_sources: Array[Dictionary] = []
var _school_sites: Array[Dictionary] = []
var _seed := 0
var _japan := false
var _road_state
var _atlas_texel := Vector2.ZERO
var _lane_layer: MeshInstance2D
var _smoke: MeshInstance2D
var _smoke_zoom := 1.0
var motion_enabled := true
const FIRES := ["Smithy", "Porcelain Kiln", "Glassworks", "Gunsmith", "Cannon Foundry"]
var local_lanes: Array[Dictionary] = []

func configure(value) -> void:
	_page_window = Rect2i()
	_clear_pages()
	_data = value
	_levels = {}
	_districts = {}
	_approaches = {}
	_island_towns = {}
	_island_mines = {}
	_sites_loaded = false
	_plans.clear()
	_town_batches.clear()
	_smoke_sources = []
	_school_sites = []
	placed_counts = {}
	_seed = 0
	mesh_builds = 0
	local_lane_count = 0
	mesh = null
	texture = null
	_japan = _data.scenario.get("id", "") == "japan_1400"
	_road_state=null
	local_lanes.clear()
	if is_instance_valid(_residential):
		remove_child(_residential)
		_residential.queue_free()
	_residential = null
	if is_instance_valid(_lane_layer):
		remove_child(_lane_layer)
		_lane_layer.queue_free()
	_lane_layer=null
	if is_instance_valid(_smoke):
		remove_child(_smoke)
		_smoke.queue_free()
	_smoke = null
	if is_instance_valid(_academies):
		remove_child(_academies)
		_academies.queue_free()
	_academies = null
	if is_instance_valid(_annexes):
		remove_child(_annexes)
		_annexes.queue_free()
	_annexes = null
	if _japan:
		for region: Dictionary in _data.modules:
			if region.id != "ryukyu": continue
			_island_towns = region.get("towns", {})
			_island_mines = region.get("mines", {})
		_residential = ResidentialBatch.new()
		_residential.name = "ResidentialCourts"
		_residential.show_behind_parent = true
		_residential.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		add_child(_residential)
		_annexes = MeshInstance2D.new()
		_annexes.name = "JapaneseDistricts"
		_annexes.self_modulate = Color(.96,.96,.96,.91)
		_annexes.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		add_child(_annexes)
		_academies = AcademyBatch.new()
		_academies.name = "Academies"
		var edge_shader:=ShaderMaterial.new()
		edge_shader.shader=preload("res://map/japan_plan_coverage.gdshader")
		_academies.material=edge_shader
		_academies.self_modulate = Color(1,1,1,.88)
		add_child(_academies)
		_road_state=RoadState.new()
		_road_state.configure(_data,_data.province_ids)
		_lane_layer=MeshInstance2D.new()
		_lane_layer.name="LocalRoadSurface"
		_lane_layer.show_behind_parent=true
		var road_material:=ShaderMaterial.new()
		road_material.shader=preload("res://map/road_surface.gdshader")
		road_material.set_shader_parameter("province_state",_road_state.texture)
		road_material.set_shader_parameter("province_count",float(_road_state.width))
		road_material.set_shader_parameter("base_color", Color(.71,.65,.53,.80))
		_lane_layer.material=road_material
		add_child(_lane_layer)
		_smoke = MeshInstance2D.new()
		_smoke.name = "WorkshopSmoke"
		_smoke.texture = _data.load_texture("res://Assets/terrain/sea_sky_noise.png")
		_smoke.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		var smoke_material := ShaderMaterial.new()
		smoke_material.shader = preload("res://map/workshop_smoke.gdshader")
		_smoke.material = smoke_material
		add_child(_smoke)
		set_smoke_zoom(_smoke_zoom)
	_kinds = _data._read_json("res://data/content/trade_type_1.json").get("buildings", {}).keys()
	_kinds.sort()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func set_display(show_locations: bool, _mode: String) -> void:
	visible = show_locations

func apply_snapshot(state: Dictionary, visibility_changed: bool, changes: Dictionary = {}) -> void:
	var levels: Dictionary = state.get("settlement_buildings", _levels)
	var seed_value := int(state.get("settlement_layout_seed", _seed))
	var new_seed := seed_value != _seed
	var partial := not new_seed and not visibility_changed and not changes.is_empty()
	# WorldMap only passes patches after checking observer, development and
	# sight. Comparing 6,000 unrelated road or building rows here defeats that.
	if _road_state != null and not partial:
		_road_state.apply_snapshot(state,visibility_changed)
	if not partial and not new_seed and not visibility_changed and levels == _levels: return
	var stream := _japan and (partial or (state.has("map_frame") and (not _sites_loaded or not visibility_changed)))
	_levels = levels
	_seed = seed_value
	if new_seed:
		_plans.clear()
		_town_batches.clear()
	var counts := placed_counts.duplicate() if partial else {}
	for id: String in changes if partial else levels:
		if partial and not levels.has(id):
			counts.erase(id)
			continue
		if int(_data.visibility.get(id, 0)) != 2: continue
		if _data.provinces[id].get("region_pack","") in ["korea","ming","frontier","southern"]: continue
		var province := {}
		for kind: String in levels[id]:
			if _japan and kind=="Fort" and preload("res://map/japan_terrain_clearance.gd").fort_sites.has(id):
				continue
			if _japan and kind=="Mine" and (_island_mines.has(id) or preload("res://map/japan_terrain_clearance.gd").mine_sites.has(id)):
				continue
			if _japan and kind == "Academy" and int(levels[id][kind]) > 0:
				province[kind] = 1
				continue
			if kind not in _kinds and not (_japan and kind in QuarterAtlas.TYPES): continue
			var level := int(levels[id][kind])
			var count := 0
			for threshold: int in THRESHOLDS:
				if level >= threshold: count += 1
			if kind in ["Mine","Harbor"]: count = mini(count,1)
			if count: province[kind] = count
		if not province.is_empty(): counts[id] = province
		elif partial: counts.erase(id)
	# The market path remains usable even with no industrial lots occupied.
	for pid: String in _island_towns:
		if int(_data.visibility.get(pid,0)) == 2 and not counts.has(pid): counts[pid] = {}
	var edited := {}
	if partial:
		for id: String in changes:
			if counts.get(id) != placed_counts.get(id): edited[id] = true
		if edited.is_empty(): return
	elif not new_seed and counts == placed_counts: return
	if not _sites_loaded and not counts.is_empty():
		_sites_loaded = true
		var id := str(_data.scenario.get("id", ""))
		var path := "res://data/scenarios/%s/building_districts.json" % id
		if FileAccess.file_exists(path): _districts = _data._read_json(path)
		if _japan: _approaches = _data._read_json("res://data/scenarios/japan_1400/district_approaches.json")
		# The two pads sit on different branches of the same public network.
		# Point the growing industrial quarter at its own surveyed junction.
		for pid: String in _island_towns:
			_districts[pid] = _island_towns[pid].district
			_approaches[pid] = _island_towns[pid].entry
	if texture == null and not counts.is_empty():
		texture = _data.load_texture(ATLAS)
		_atlas_texel = Vector2.ONE / texture.get_size() if texture != null else Vector2.ZERO
		if _layouts.is_empty(): _layouts = _data._read_json("res://data/content/town_quarters.json").get("layouts", [])
	placed_counts = counts
	if stream and (not _pages.is_empty() or counts.size() >= 64):
		_rebuild_pages(edited)
	else:
		_rebuild_mesh()

func _plan(id: String) -> Dictionary:
	if _plans.has(id): return _plans[id]
	var site: Array = _districts.get(id, [])
	if site.is_empty() and _data.centers.has(id):
		site = _edited_site(id)
		_districts[id] = site
	if site.size() != 5: return {}
	var town := Vector2(site[0], site[1])
	var center := Vector2(site[2], site[3])
	var radius := float(site[4])
	if _japan and _approaches.has(id) and center.distance_to(FUJI) < radius + FUJI_RADII.x:
		# Fit the whole quarter on the town side of a tangent to the snow line.
		# Scaling about the entrance keeps the intercity road attached and the
		# new footprint inside the disk already reserved against trees and dams.
		var inward := town.direction_to(center) * ENTRY_OFFSET
		var entry := center - inward * radius
		var normal := FUJI.direction_to(entry)
		var space := (entry - FUJI).dot(normal) - (normal * FUJI_RADII).length()
		if space <= 0.: return {}
		radius = minf(radius, space / (1.0 - inward.dot(normal)))
		center = entry + inward * radius
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([id, _seed, "building plots"])
	if _layouts.is_empty(): return {}
	var layout: Dictionary = _layouts[rng.randi_range(0, _layouts.size()-1)]
	var heading := (center-town).angle() if center.distance_squared_to(town) > .01 else rng.randf_range(-PI,PI)
	var mirror := Vector2(1.0, -1.0 if rng.randf() < .5 else 1.0)
	var lanes: Array[PackedVector2Array] = []
	for path: Array in layout.lanes:
		var points := PackedVector2Array()
		for coord: Array in path:
			var local := Vector2(coord[0],coord[1]) * mirror
			points.append(center + local.rotated(heading) * radius)
		lanes.append(points)
	# Attach the street at the exact intercity terminal. The lane coordinates
	# and addresses in a quarter template start at its outskirts.
	var approach_count := 0
	if _approaches.has(id):
		var entry: Array = _approaches[id]
		var front: PackedVector2Array = lanes[0]
		if front[0].distance_squared_to(Vector2(entry[0],entry[1])) < .0001:
			front.insert(0, town)
			lanes[0] = front
			approach_count = 1
	var junction := lanes[0].find(lanes[1][0])
	var junction_station := 0.0
	for i in range(1, junction + 1):
		junction_station += lanes[0][i-1].distance_to(lanes[0][i])
	var plots := PackedVector2Array()
	var angles := PackedFloat32Array()
	var widths := PackedFloat32Array()
	var addresses := PackedVector2Array()
	var cottages: Array = []
	# Reserve the mature compound before assigning any lots. Every layout
	# offers 72 candidates for the 56 streetside addresses, so houses and
	# workshops can share one deterministic plan at all development levels.
	const Landmarks = preload("res://map/japan_landmarks.gd")
	var court := .365 * float(Landmarks.WIDTH.get(id,0.)) if _japan else 0.
	for lot_index in layout.lots.size():
		var lot: Array = layout.lots[lot_index]
		var local := Vector2(lot[0],lot[1]) * mirror
		var point := center + local.rotated(heading) * radius
		# Keep the front door open where the original town meets its quarter.
		if point.distance_to(town) < minf(3.2, radius * .32): continue
		if court>0. and point.distance_to(town)<court+.51*float(lot[2])*radius: continue
		plots.append(point)
		angles.append(heading + float(lot[3]) * mirror.y)
		widths.append(float(lot[2]) * radius)
		var street := int(lot[4])
		addresses.append(Vector2(street, int(lot[5]) + (approach_count if street == 0 else 0)))
		var additions: Array = []
		if _japan:
			for unit: Array in layout.cottages[lot_index]:
				var pos := center + (Vector2(unit[0],unit[1])*mirror).rotated(heading)*radius
				if pos.distance_to(town) < minf(3.2,radius*.32): continue
				if court>0. and pos.distance_to(town)<court+.51*float(unit[2])*radius: continue
				additions.append({"point":pos, "width":float(unit[2])*radius, "angle":heading+float(unit[3])*mirror.y,
						"cell":Vector2(2+int(unit[4]),7)})
		cottages.append(additions)
		if plots.size() == _kinds.size() * THRESHOLDS.size(): break
	var plan := {"points":plots, "angles":angles, "widths":widths, "addresses":addresses, "radius":radius,
			"lanes":lanes, "junction":junction, "junction_station":junction_station,
			"cottages":cottages, "first":rng.randi_range(0, _kinds.size()-1)}
	if _japan:
		# Keep earlier streets intact. Choose a broad lot for the academy,
		# then reserve one fixed primary plot for every other new structure.
		var slots: Array[int] = []
		for kind: String in ["Fort","Courthouse"]:
			var column := _kinds.find(kind)
			for tier in range(1,THRESHOLDS.size()):
				var slot := tier*_kinds.size()+posmod(column+int(plan.first)+tier*5,_kinds.size())
				if slot < widths.size(): slots.append(slot)
		slots.sort_custom(func(a: int,b: int): return widths[a] > widths[b])
		# Interleave both sides of the town, keeping early farms and
		# smithies on their original streets even at maximum expansion.
		for column in _kinds.size():
			if _kinds[column] in ["Fort","Courthouse","Farm","Smithy"]: continue
			for tier in range(THRESHOLDS.size()-1,0,-1):
				var i := tier*_kinds.size()+posmod(column+int(plan.first)+tier*5,_kinds.size())
				if i < widths.size(): slots.append(i)
		plan.sites = {}
		if not slots.is_empty(): plan.sites.Academy = slots.pop_front()
		for i in QuarterAtlas.TYPES.size():
			if i >= slots.size(): break
			var index := posmod(i + int(plan.first), mini(slots.size(),QuarterAtlas.TYPES.size()))
			plan.sites[QuarterAtlas.TYPES[i]] = slots[index]
	_plans[id] = plan
	return plan

func _edited_site(id: String) -> Array:
	# New editor provinces have no baked entry. Locate a safe interior once,
	# using horizontal spans through the true outline and exact edge distance.
	var town: Vector2 = _data.centers[id]
	var best := Vector2.ZERO
	var best_radius := 0.0
	var rings: Array = _data.outlines.get(id, []).duplicate()
	if rings.is_empty():
		for raw: PackedFloat64Array in _data.precise_outlines.get(id, []):
			var ring := PackedVector2Array()
			for i in range(0, raw.size(), 2): ring.append(Vector2(raw[i], raw[i+1]))
			rings.append(ring)
	for ring: PackedVector2Array in rings:
		if ring.size() < 3: continue
		var bounds := Rect2(ring[0], Vector2.ZERO)
		for p in ring: bounds = bounds.expand(p)
		var points: Array[Vector2] = [town]
		for frac: float in [.25,.5,.75]:
			var y := bounds.position.y + frac*bounds.size.y
			var xs := PackedFloat32Array()
			for i in ring.size():
				var a := ring[i-1]
				var b := ring[i]
				if (a.y > y) != (b.y > y): xs.append(lerpf(a.x, b.x, (y-a.y)/(b.y-a.y)))
			xs.sort()
			for i in range(0, xs.size()-1, 2): points.append(Vector2((xs[i]+xs[i+1])*.5,y))
		for p in points:
			if not Geometry2D.is_point_in_polygon(p, ring): continue
			var radius := 24.0
			for i in ring.size():
				radius = minf(radius, p.distance_to(Geometry2D.get_closest_point_to_segment(p,ring[i-1],ring[i])))
			if radius > best_radius:
				best_radius = radius
				best = p
	return [town.x,town.y,best.x,best.y,best_radius-.002] if best_radius > .003 else []

func _objects(id: String, counts: Dictionary) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var plan := _plan(id)
	if plan.is_empty(): return result
	# All 34 inland types have unique first addresses. Later levels add
	# secondary lots up to the original 56-plot limit. A new type takes
	# precedence over overflow annexes, never over another type's main lot.
	var kinds: Array = counts.keys()
	kinds.sort()
	var used := {}
	for tier in THRESHOLDS.size():
		for kind: String in kinds:
			if tier>0 and kind in ["Mine","Harbor"]: continue
			if int(counts[kind]) <= tier: continue
			if result.size() == plan.points.size(): return result
			var column := _kinds.find(kind)
			var slot: int
			if column < 0:
				if not _japan or not plan.sites.has(kind): continue
				slot = posmod(int(plan.sites[kind]) + tier*17,plan.points.size())
			else:
				slot = tier*_kinds.size()+posmod(column+int(plan.first)+tier*5,_kinds.size())
			if slot >= plan.points.size(): continue
			while used.has(slot): slot = (slot+1) % plan.points.size()
			used[slot] = true
			result.append({"kind":kind, "tile":column, "point":plan.points[slot],
				"angle":plan.angles[slot], "width":plan.widths[slot], "address":plan.addresses[slot], "slot":slot,
				"primary":tier == 0})
	return result

func _add_lane(lane: PackedVector2Array, last: int, half_width: float, vertices: PackedVector2Array, uv: PackedVector2Array, indices: PackedInt32Array) -> void:
	var start := vertices.size()
	for i in range(last + 1):
		var tangent := lane[mini(i+1, lane.size()-1)] - lane[maxi(0, i-1)]
		var normal := tangent.normalized().orthogonal() * half_width
		var fade := minf(1.0, .35 + float(last-i)*.37)
		vertices.append(lane[i]-normal*fade)
		vertices.append(lane[i]+normal*fade)
		# A constant longitudinal sample prevents the packed atlas from
		# bleeding neighbouring transparent tiles into the lane at close zoom.
		uv.append(Vector2(2.50, 3.11) / Vector2(4,8))
		uv.append(Vector2(2.50, 3.89) / Vector2(4,8))
		if i == 0: continue
		var j := start + 2*i
		indices.append_array(PackedInt32Array([j-2,j,j-1,j-1,j,j+1]))

func _add_sprite(object: Dictionary, cell: Vector2, vertices: PackedVector2Array, uv: PackedVector2Array, indices: PackedInt32Array) -> void:
	var start := vertices.size()
	for corner: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE]:
		var offset: Vector2 = (corner - Vector2(.5,.5)) * object.width
		vertices.append(object.point + offset.rotated(object.angle))
		# Sample between outer texel centres so the next atlas cell cannot
		# leak a different roof or lane into the rotated sprite perimeter.
		var inset := (Vector2(.5,.5) - corner) * _atlas_texel
		uv.append((cell + corner) / Vector2(4,8) + inset)
	for index: int in [0,1,2,2,1,3]: indices.append(start + index)

func is_lane_paved(id: String) -> bool:
	return _road_state!=null and _road_state.paved(id)

func _add_live_lane(id: String, lane: PackedVector2Array, last: int, half_width: float,
		station: float, junction: int, vertices: PackedVector2Array, uv: PackedVector2Array,
		colors: PackedColorArray, indices: PackedInt32Array, streets: Array[Dictionary]) -> void:
	var start := vertices.size()
	var color: Color = _road_state.encoded(id)
	var end := mini(last, lane.size()-1)
	var joins_island_road := _island_towns.has(id) and station == 0.
	for i in range(end+1):
		if i > 0:
			station += lane[i-1].distance_to(lane[i])
		var tangent := lane[mini(i+1,end)] - lane[maxi(0,i-1)]
		var normal := tangent.normalized().orthogonal() * half_width
		var center := lane[i]
		if i == 0 and joins_island_road:
			# Retain the true hub for picking. Hide the few pixels of alley
			# that would otherwise paint over the middle of a paved trunk.
			center = center.move_toward(lane[1],minf(.128,center.distance_to(lane[1])*.8))
		# Keep the entire connecting path full width. Only free ends taper.
		var fade := 1.0 if i <= junction else minf(1., .50 + float(end-i)*.30)
		vertices.append(center - normal * fade)
		vertices.append(center + normal * fade)
		uv.append(Vector2(-1,station))
		uv.append(Vector2(1,station))
		colors.append(color)
		colors.append(color)
		if i > 0:
			var j := start + 2*i
			indices.append_array(PackedInt32Array([j-2,j,j-1,j-1,j,j+1]))
	streets.append({"province":id,"points":lane.slice(0,end+1),"width_map_units":half_width*2})

func set_smoke_zoom(zoom: float) -> void:
	_smoke_zoom = zoom
	if is_instance_valid(_residential):
		_residential.set_zoom(zoom)
		for page: Page in _pages.values(): page.houses.set_zoom(zoom)
	if not is_instance_valid(_smoke):
		return
	var detail_zoom := preload("res://map/japan_closeup.gd").visual_zoom(zoom) if _japan else zoom
	var opacity := smoothstep(7.5, 12.5, detail_zoom)
	_smoke.visible = motion_enabled and opacity > .001 and _smoke.mesh != null
	_smoke.self_modulate = Color(1,1,1,opacity)

func _chimneys(sources: Array[Dictionary]) -> void:
	if not is_instance_valid(_smoke):
		return
	_smoke.mesh = null
	if not sources.is_empty():
		var vertices := PackedVector2Array()
		var uv := PackedVector2Array()
		var tint := PackedColorArray()
		var indices := PackedInt32Array()
		for object: Dictionary in sources:
			var start := vertices.size()
			var roof: Vector2 = object.point + Vector2(.1,-.08).rotated(object.angle) * object.width
			var length := clampf(object.width * 2.3, 1.0, 3.2)
			var seed := float(hash(roof) & 255) / 255.
			for corner in [Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE]:
				var offset := Vector2(corner.x, (corner.y - .5) * .63)
				vertices.append(roof + offset.rotated(-.24 + seed * .12) * length)
				tint.append(Color(seed, 1, 1, 1))
				uv.append(corner)
			for index in [0,1,2,2,1,3]:
				indices.append(start + index)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_TEX_UV] = uv
		arrays[Mesh.ARRAY_COLOR] = tint
		arrays[Mesh.ARRAY_INDEX] = indices
		var batch := ArrayMesh.new()
		batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		_smoke.mesh = batch
	set_smoke_zoom(_smoke_zoom)

# One draw per material in each group. Individual towns keep their authored
# plot choices and geometry when another town in the same group changes.
class TownBatch:
	var counts := {}
	var streets: Array[Dictionary] = []
	var residents: Array[Dictionary] = []
	var cottage_count := 0
	var local_lane_count := 0
	var _base := 0
	var _lane_base := 0
	var _annex_base := 0
	var chimneys: Array[Dictionary] = []
	var schools: Array[Dictionary] = []
	var annex_vertices := PackedVector2Array()
	var annex_uv := PackedVector2Array()
	var annex_indices := PackedInt32Array()
	var vertices := PackedVector2Array()
	var uv := PackedVector2Array()
	var indices := PackedInt32Array()
	var lane_vertices:=PackedVector2Array()
	var lane_uv:=PackedVector2Array()
	var lane_colors:=PackedColorArray()
	var lane_indices:=PackedInt32Array()

	static func _shift(values: PackedInt32Array, difference: int) -> void:
		if difference == 0: return
		for i in values.size(): values[i] += difference

	func append(town: TownBatch) -> void:
		# When a neighbour appears or disappears, adjust just the indices
		# whose base moved. The rest are packed-array copies.
		_shift(town.indices, vertices.size() - town._base)
		_shift(town.lane_indices, lane_vertices.size() - town._lane_base)
		_shift(town.annex_indices, annex_vertices.size() - town._annex_base)
		town._base = vertices.size()
		town._lane_base = lane_vertices.size()
		town._annex_base = annex_vertices.size()
		chimneys.append_array(town.chimneys)
		schools.append_array(town.schools)
		annex_vertices.append_array(town.annex_vertices)
		annex_uv.append_array(town.annex_uv)
		annex_indices.append_array(town.annex_indices)
		vertices.append_array(town.vertices)
		uv.append_array(town.uv)
		indices.append_array(town.indices)
		lane_vertices.append_array(town.lane_vertices)
		lane_uv.append_array(town.lane_uv)
		lane_colors.append_array(town.lane_colors)
		lane_indices.append_array(town.lane_indices)
		cottage_count += town.cottage_count
		local_lane_count += town.local_lane_count
		streets.append_array(town.streets)
		residents.append_array(town.residents)

func _append_town(id: String, batch: TownBatch) -> void:
	if _island_towns.has(id):
		var spur := PackedVector2Array()
		for xy: Array in _island_towns[id].spur:
			spur.append(Vector2(xy[0], xy[1]))
		_add_live_lane(id, spur, spur.size()-1, .083, 0., -1, batch.lane_vertices,
			batch.lane_uv, batch.lane_colors, batch.lane_indices, batch.streets)
		batch.local_lane_count += 1
	var objects := _objects(id, placed_counts[id])
	if objects.is_empty(): return
	var plan := _plan(id)
	var radius := float(plan.radius)
	var ends := PackedInt32Array([0,0])
	var occupied := 0
	for object: Dictionary in objects:
		occupied |= 1 << int(object.slot)
		var address: Vector2 = object.address
		ends[int(address.x)] = maxi(ends[int(address.x)], int(address.y))
	# On the Japanese road network, the first occupied lot needs its
	# street too. Only draw a branch when a building actually uses it.
	if _japan or objects.size() >= 3:
		var junction := int(plan.junction) if ends[1] > 0 else -1
		ends[0] = maxi(junction, ends[0])
		for i in (2 if _japan or objects.size() >= 12 else 1):
			var end := ends[i]
			if end < 1: continue
			var lane: PackedVector2Array = plan.lanes[i]
			if _japan:
				var station := 0.0 if i == 0 else float(plan.junction_station)
				_add_live_lane(id, lane, end, radius * (.014 if i == 0 else .010),
						station, junction if i == 0 else -1, batch.lane_vertices, batch.lane_uv, batch.lane_colors, batch.lane_indices, batch.streets)
			else:
				_add_lane(lane,end,radius*(.014 if i==0 else .010),batch.vertices,batch.uv,batch.indices)
			batch.local_lane_count += 1
	if _residential != null:
		batch.residents.append({"plan":plan,"used":occupied,"radius":radius,"ends":ends,"count":objects.size()})
	var fires := 0
	for object: Dictionary in objects:
		if object.kind == "Academy":
			batch.schools.append(object)
			continue
		# One chimney per trade, at most two per visible town.
		if _japan and fires < 2 and object.kind in FIRES and object.primary:
			batch.chimneys.append(object)
			fires += 1
		var tile: int = object.tile
		if tile < 0:
			var index := QuarterAtlas.TYPES.find(object.kind)
			_add_sprite(object,Vector2(index % 4,floori(index / 4.0)),batch.annex_vertices,batch.annex_uv,batch.annex_indices)
		else:
			var cell := Vector2(tile % 4, floori(tile / 4.0) + (4 if _japan else 0))
			_add_sprite(object, cell, batch.vertices, batch.uv, batch.indices)
		if not _japan or objects.size() < 3: continue
		var limit := 1 if objects.size() < 10 or object.kind in ["Farm","Wineyard","Mine"] else 3
		var neighbours: Array = plan.cottages[object.slot]
		for i in mini(limit,neighbours.size()):
			var home: Dictionary = neighbours[i]
			_add_sprite(home, home.cell, batch.vertices, batch.uv, batch.indices)
			batch.cottage_count += 1

func _town(id: String) -> TownBatch:
	var town: TownBatch = _town_batches.get(id)
	if town == null or town.counts != placed_counts[id]:
		town = TownBatch.new()
		town.counts = placed_counts[id]
		_append_town(id,town)
		_town_batches[id] = town
	return town

func _clear_pages() -> void:
	_pending_pages.clear()
	for page: Page in _pages.values(): page.dispose()
	_pages.clear()

func _page(key: Vector2i) -> Page:
	if _pages.has(key): return _pages[key]
	var page := Page.new()
	_pages[key] = page
	# Keep all homes and streets behind all roofs, with academy and smoke
	# passes above. Use the same materials, filters and transforms as before.
	_residential.add_child(page.houses)
	_lane_layer.add_child(page.lanes)
	page.lanes.use_parent_material = true
	page.shops.texture = texture
	add_child(page.shops)
	move_child(page.shops, _annexes.get_index())
	_annexes.add_child(page.annexes)
	page.annexes.self_modulate = _annexes.self_modulate
	return page

func _rebuild_pages(edited: Dictionary) -> void:
	var reset := edited.is_empty() or _pages.is_empty()
	if reset:
		_clear_pages()
		mesh = null
		_lane_layer.mesh = null
		_annexes.mesh = null
		_residential.districts = []
		_residential.mesh = null
		_residential.dirty = false
		for id: String in _town_batches.keys():
			if not placed_counts.has(id): _town_batches.erase(id)
	var dirty := {}
	for id: String in placed_counts if reset else edited:
		var center: Vector2 = _data.centers.get(id,Vector2.ZERO)
		var key := Vector2i((center / PAGE_SIZE).floor())
		if placed_counts.has(id):
			_page(key).ids[id] = true
		elif _pages.has(key):
			_pages[key].ids.erase(id)
			_town_batches.erase(id)
		else:
			continue
		dirty[key] = true
	# Logical levels are already current. Coalesce remote visual changes
	# until the camera approaches their page. Full resets remain synchronous
	# so switching observers cannot retain anything the player may not see.
	if not reset and _page_window.has_area():
		for key: Vector2i in dirty.keys():
			if not _page_window.has_point(key):
				_pending_pages[key] = true
				dirty.erase(key)
	if not dirty.is_empty(): _upload_pages(dirty)

func set_camera(zoom: float, shift: Vector2, viewport: Vector2) -> void:
	if not _japan or zoom <= 0. or not viewport.x or not viewport.y: return
	# Include a margin for districts and approach roads crossing page edges.
	var bounds := Rect2(-shift / zoom, viewport / zoom).grow(128.)
	var first := Vector2i((bounds.position / PAGE_SIZE).floor())
	var last := Vector2i((bounds.end / PAGE_SIZE).floor())
	var window := Rect2i(first, last - first + Vector2i.ONE)
	if window == _page_window: return
	_page_window = window
	if _pending_pages.is_empty(): return
	var entering := {}
	for key: Vector2i in _pending_pages:
		if window.has_point(key): entering[key] = true
	if not entering.is_empty(): _upload_pages(entering)

func _upload_pages(dirty: Dictionary) -> void:
	for key: Vector2i in dirty:
		_pending_pages.erase(key)
		var page: Page = _pages[key]
		if page.ids.is_empty():
			page.dispose()
			_pages.erase(key)
			continue
		var batch := TownBatch.new()
		for id: String in page.ids: batch.append(_town(id))
		_upload(batch, page.shops, page.houses, page.lanes, page.annexes)
		page.batch = batch
	# Keep campaign-wide lane queries, chimney caps and schools in sync.
	# Neither smoke nor academy geometry changes with ordinary construction.
	var summary := TownBatch.new()
	for page: Page in _pages.values():
		var batch := page.batch
		if batch == null: continue # Newly chartered, outside the camera window.
		summary.chimneys.append_array(batch.chimneys)
		summary.schools.append_array(batch.schools)
		summary.streets.append_array(batch.streets)
		summary.cottage_count += batch.cottage_count
		summary.local_lane_count += batch.local_lane_count
	_publish(summary)

func _rebuild_mesh() -> void:
	# Editor/full replacement snapshots also expose one contiguous lane mesh.
	_clear_pages()
	var batch := TownBatch.new()
	if _japan:
		for id: String in _town_batches.keys():
			if not placed_counts.has(id): _town_batches.erase(id)
		for id: String in placed_counts: batch.append(_town(id))
	else:
		for id: String in placed_counts: _append_town(id,batch)
	_upload(batch, self, _residential, _lane_layer, _annexes)
	_publish(batch)

func _publish(batch: TownBatch) -> void:
	local_lanes = batch.streets
	local_lane_count = batch.local_lane_count
	cottage_count = batch.cottage_count
	if _academies != null and _school_sites != batch.schools:
		_school_sites = batch.schools
		_academies.rebuild(batch.schools)
	if _smoke_sources != batch.chimneys:
		_smoke_sources = batch.chimneys
		_chimneys(batch.chimneys)
	mesh_builds += 1

func _upload(batch: TownBatch, shops: MeshInstance2D, homes: ResidentialBatch, roads: MeshInstance2D, annexes: MeshInstance2D) -> void:
	if homes != null:
		homes.districts = batch.residents
		homes.dirty = true
		homes.set_zoom(_smoke_zoom)
	if annexes != null:
		if not batch.annex_vertices.is_empty() and annexes.texture == null:
			annexes.texture = QuarterAtlas.sheet()
		annexes.mesh = _sprite_mesh(batch.annex_vertices,batch.annex_uv,batch.annex_indices)
	if roads != null:
		if batch.lane_vertices.is_empty():
			roads.mesh = null
		else:
			var lanes := []
			lanes.resize(Mesh.ARRAY_MAX)
			lanes[Mesh.ARRAY_VERTEX] = batch.lane_vertices
			lanes[Mesh.ARRAY_TEX_UV] = batch.lane_uv
			lanes[Mesh.ARRAY_COLOR] = batch.lane_colors
			lanes[Mesh.ARRAY_INDEX] = batch.lane_indices
			var lane_mesh := ArrayMesh.new()
			lane_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,lanes,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
			roads.mesh = lane_mesh
	shops.mesh = _sprite_mesh(batch.vertices,batch.uv,batch.indices)

func _sprite_mesh(vertices: PackedVector2Array, uv: PackedVector2Array, indices: PackedInt32Array) -> ArrayMesh:
	if vertices.is_empty(): return null
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = indices
	var batch := ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	return batch

func set_motion_enabled(enabled: bool) -> void:
	if motion_enabled == enabled: return
	motion_enabled = enabled
	set_smoke_zoom(_smoke_zoom)
