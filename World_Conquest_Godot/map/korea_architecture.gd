extends Node2D
var motion_enabled := true
## Joseon towns, workshops, gates and harbor roofs. All construction follows
## the public campaign snapshot, and all geometry is in fixed map coordinates.
## Near-view batches are retained in independent cells: moving the camera does
## not rebuild a city. There are no per-frame callbacks or per-house nodes.
const LIFE = preload("res://map/korea_architecture_life.gdshader")
const FOLDER := "res://data/regions/korea/"
const MODES := ["Political","Terrain","Provinces","Ownership (polygons)"]
const FILES := ["architecture_towns.bin","monuments_courts.bin","buildings_joseon.bin","architecture_forts.bin","buildings_neighborhoods.bin"]
const CELL := 170.
const GROW := [0,1,2,3,6,8,9,10,11,12,13,14,32]

var harbors
var _data
var _towns := {}
var _forts := {}
var _ports := {}
var _mines := {}
var _tiles := {}
var _shown := {}
var _window := Rect2i()
var _info := {}
var _kinds := {}
var _landmarks := {}
var _headings := {}
var _designs := {}
var _districts := {}
var _layouts: Array = []
var _textures := {}
var _smoke := ShaderMaterial.new()
var _levels := {}
var _dev := {}
var _observer := ""
var _ready_state := false
var _zoom := 1.
var mesh_builds := 0

class Brush:
	var pts := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()

	func tile(cell: int, columns: int, rows: int, frame: Transform2D) -> void:
		var first := pts.size()
		var base := Vector2(cell % columns, floorf(float(cell)/columns))
		for p: Vector2 in [Vector2.ZERO,Vector2.RIGHT,Vector2.DOWN,Vector2.ONE]:
			pts.append(frame*(p-Vector2(.5,.5)))
			uvs.append((base+p)/Vector2(columns,rows))
		for k in [0,1,2,2,1,3]: indices.append(first+k)

	func lane(path: PackedVector2Array, width: float, stone: bool) -> void:
		if path.size()<2: return
		var pigments := [Color("#59422f00"),Color("#806144"),Color("#deb879"),Color("#cba36c"),Color("#59422f00")]
		if stone: pigments = [Color("#604d3900"),Color("#736854"),Color("#d6ceb2"),Color("#bcb08c"),Color("#604d3900")]
		var across := [-1.,-.66,-.32,.56,1.]
		for i in path.size():
			var v := path[maxi(0,i-1)].direction_to(path[mini(i+1,path.size()-1)]).orthogonal()*width
			for j in 5:
				var k := pts.size()
				pts.append(path[i]+v*float(across[j]))
				colors.append(pigments[j])
				if i>0 and j>0:
					for n in [k-6,k-5,k-1,k-1,k-5,k]: indices.append(n)

	func finish(target: Node2D, art: Texture2D = null) -> void:
		if indices.is_empty(): return
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		if not colors.is_empty(): arrays[Mesh.ARRAY_COLOR] = colors
		if not uvs.is_empty(): arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_INDEX] = indices
		var shape := ArrayMesh.new()
		shape.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		var batch := MeshInstance2D.new()
		batch.mesh = shape
		batch.texture = art
		target.add_child(batch)

class Block extends Node2D:
	var ids: Array[String] = []
	var revisions := {}
	var dirty := true
	var activity: MultiMeshInstance2D

	func fade(z: float) -> void:
		if activity != null:
			activity.visible = z>9. and get_parent().motion_enabled
			activity.modulate.a = smoothstep(9.,15.,z)

func setup(data) -> void:
	name = "Joseon"
	_data = data
	visible = false
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var routes := {}
	for region: Dictionary in data.modules:
		if region.id!="korea": continue
		_towns = region.get("towns",{})
		_mines = region.get("mines",{})
		routes = region.get("road_paths",{})
		for port: Dictionary in region.get("harbors",[]): _ports[port.province] = port
	if _towns.is_empty(): return
	_info = data._read_json(FOLDER+"architecture.json")
	_layouts = _info.district_layouts
	_forts = data._read_json(FOLDER+"fort_sites.json")
	for i in _info.lots.size(): _kinds[_info.lots[i]] = i
	for id: String in _towns:
		if not data.provinces.has(id): continue
		var place := str(data.provinces[id].get("name",""))
		var monument := int(_info.monuments.find(place))
		var seed_value := _seed(id)
		_districts[id] = _info.districts.get(place,[seed_value%_layouts.size(),1,0])
		if monument>=0: _landmarks[id] = monument
		else:
			_designs[id] = int(_info.town_choices.get(place,seed_value%_info.town_names.size()))
			_headings[id] = _entrance(_towns[id].site,routes.get(id,[]),seed_value)
		var key := Vector2i((_xy(_towns[id].site)/CELL).floor())
		if not _tiles.has(key):
			var block := Block.new()
			block.hide()
			_tiles[key] = block
			add_child(block)
		_tiles[key].ids.append(id)
	_smoke.shader = LIFE

static func _seed(id: String) -> int:
	# Consecutive IDs must not produce consecutive angles and near-identical villages.
	var n := id.to_int()
	return posmod(n*15179+n*n*1321,150287)

static func _entrance(site: Array, ways: Array, seed_value: int) -> float:
	var center := _xy(site)
	var reach := float(site[2])*.825
	for i in ways.size():
		var line: Array = ways[(seed_value+i)%ways.size()]
		if line.size()<2: continue
		var reverse := _xy(line[0]).distance_squared_to(center)>.001
		if reverse and _xy(line[-1]).distance_squared_to(center)>.001: continue
		var previous := Vector2.ZERO
		for j in range(1,line.size()):
			var point := _xy(line[-1-j if reverse else j])-center
			if point.length()>=reach:
				var k := Geometry2D.segment_intersects_circle(previous,point,Vector2.ZERO,reach)
				if k<0.: k = inverse_lerp(previous.length(),point.length(),reach)
				return Vector2.DOWN.angle_to(previous.lerp(point,k))
			previous = point
	return float(seed_value%360)*PI/180.

func apply_snapshot(state: Dictionary, development: Dictionary, patch: Dictionary = {}) -> void:
	if _towns.is_empty(): return
	var owner := str(state.get("player_tag",_observer))
	# WorldMap only passes patches when sight, ownership and development
	# have stayed unchanged. Full snapshots still check every block.
	var local := _ready_state and owner == _observer and not patch.is_empty()
	_levels = state.get("settlement_buildings",_levels if owner==_observer else {})
	_observer = owner
	_dev = development
	_ready_state = true
	var affected := {}
	if local:
		for id: String in patch:
			if not _towns.has(id): continue
			var key := Vector2i((_xy(_towns[id].site)/CELL).floor())
			if _tiles.has(key): affected[key] = _tiles[key]
	# No unseen enemy town, dock, fires or fort remain after a sight change.
	for block: Block in affected.values() if local else _tiles.values():
		var changes := {}
		for id: String in block.ids:
			if int(_data.visibility.get(id,0))!=2: continue
			var value := int(_dev.get(id,0))
			var tier := int(value>=3)+int(value>=6)+int(value>=10)
			changes[id] = [tier,_levels.get(id,{})]
		if changes==block.revisions: continue
		block.revisions = changes
		block.dirty = true
		if visible and block.visible: _build(block)

func set_camera(z: float, shift: Vector2, viewport: Vector2, mode: String) -> void:
	var same_zoom := _zoom == z
	_zoom = z
	visible = not _tiles.is_empty() and z>1.3 and mode in MODES
	if not visible:
		_window = Rect2i()
		return
	var area := Rect2(-shift/z,viewport/z).grow(36.)
	var lo := Vector2i((area.position/CELL).floor())
	var hi := Vector2i((area.end/CELL).floor())
	var window := Rect2i(lo,hi-lo+Vector2i.ONE)
	# Visible dirty blocks are built by apply_snapshot. Re-entering the
	# layer after a mode change always checks deferred builds.
	if window == _window and same_zoom: return
	_window = window
	modulate.a = smoothstep(1.3,3.8,z)
	var next := {}
	for y in range(lo.y,hi.y+1):
		for x in range(lo.x,hi.x+1):
			var key := Vector2i(x,y)
			if not _tiles.has(key): continue
			var block: Block = _tiles[key]
			if block.dirty and _ready_state: _build(block)
			else: block.fade(z)
			block.show()
			next[key] = true
	for key: Vector2i in _shown:
		if not next.has(key): _tiles[key].hide()
	_shown = next

func _atlas(index: int) -> Texture2D:
	if _textures.has(index): return _textures[index]
	var stream := FileAccess.open(FOLDER+FILES[index],FileAccess.READ)
	if not stream or stream.get_length()<24:
		push_error("Missing Joseon atlas "+FILES[index])
		return null
	# The offline generator supplies the complete RGBA8 mip chain. Avoid PNG
	# decoding and filtering on the first frame that approaches the peninsula.
	var w := stream.get_32()
	var h := stream.get_32()
	var pixels := stream.get_buffer(stream.get_length()-8)
	var img := Image.create_from_data(w,h,true,Image.FORMAT_RGBA8,pixels)
	var art := ImageTexture.create_from_image(img)
	_textures[index] = art
	return art

static func _xy(p: Array) -> Vector2:
	return Vector2(p[0],p[1])

static func _frame(center: Vector2, span: float, angle: float) -> Transform2D:
	return Transform2D(angle,Vector2.ONE*span,0.,center)

func _build(block: Block) -> void:
	for child in block.get_children():
		block.remove_child(child)
		child.queue_free()
	block.activity = null
	block.dirty = false
	if block.revisions.is_empty(): return
	var brushes := [Brush.new(),Brush.new(),Brush.new(),Brush.new()]
	var yards := Brush.new()
	var streets := Brush.new()
	var sprites := []
	for id: String in block.revisions:
		var state: Array = block.revisions[id]
		var tier: int = state[0]
		var built: Dictionary = state[1]
		var town: Dictionary = _towns[id]
		var center := _xy(town.site)
		var radius := float(town.site[2])
		var seed_value := _seed(id)
		var angle := (float(id.hash()%101)-50.)*.0062
		var span := 2.*radius
		if _landmarks.has(id):
			span *= .88+.04*tier
			brushes[1].tile(_landmarks[id],4,2,_frame(center,span,angle))
		else:
			var kind := int(_designs[id])
			angle = _headings[id]
			var mirror := -1. if seed_value%2 else 1.
			var plan := Transform2D(angle,Vector2(span*mirror,span),0.,center)
			brushes[0].tile(kind*4+tier,8,5,plan)
			if radius>=1.8:
				var chimney := _xy(_info.town_smoke[kind])/320.
				sprites.append([plan*chimney,.135*span,0.])
		if radius>=2.:
			var walk := center+Vector2(0.,.32).rotated(angle)*span
			sprites.append([walk,.16*span,1.,angle])
		if int(built.get("Fort",0))>0 and _forts.has(id):
			var pad: Dictionary = _forts[id]
			brushes[3].tile(tier,4,1,_frame(_xy(pad.point),2.*float(pad.radius),float(pad.angle)))
		if _ports.has(id) and harbors!=null and int(built.get("Harbor",0))>0:
			_docks(_ports[id],built,brushes[2])
		_district(id,town,built,tier,streets,yards,brushes[2],sprites)
	yards.finish(block,_atlas(4))
	streets.finish(block)
	for i in brushes.size():
		if not brushes[i].pts.is_empty(): brushes[i].finish(block,_atlas(i))
	if not sprites.is_empty(): _life(block,sprites)
	block.fade(_zoom)
	mesh_builds += 1

func _district(id: String, town: Dictionary, built: Dictionary, tier: int,
		streets: Brush, yards: Brush, tiles: Brush, sprites: Array) -> void:
	var district: Array = town.district
	var center := _xy(district)
	var radius := float(district[2])
	var direction := center-_xy(town.entry)
	var angle := direction.angle()
	var design: Array = _districts[id]
	var number := int(design[0])
	var variant := int(design[2])
	var slots: Array = _info.plot_orders[number][variant]
	var layout: Dictionary = _layouts[number]
	# Reflect *across* the approach. The main lane still starts at the same
	# surveyed gate, and every plot follows the same transform as its lane.
	var frame := Transform2D(angle,Vector2(radius,radius*float(design[1])),0.,center)
	yards.tile(number,4,3,frame*Transform2D(0.,Vector2(2.,2.),0.,Vector2.ZERO))
	# One permanent plot for every type, then a smaller number of duplicate
	# structures at 4/10/20 levels. Never shuffle old buildings on upgrades.
	for kind: String in built:
		if not _kinds.has(kind) or (kind=="Mine" and _mines.has(id)): continue
		var amount := int(built[kind])
		var cell: int = _kinds[kind]
		var order := GROW.find(cell)
		for stage in 4:
			if stage>0 and kind in ["Mine","Harbor"]: break
			if amount<int(_info.lot_thresholds[stage]) or (stage>0 and order<0): break
			var index := cell if stage==0 else 33+(stage-1)*GROW.size()+order
			var slot := int(slots[index])
			var lot: Array = layout.lots[slot]
			var at := frame*_xy(lot)
			var width := float(lot[2])*radius
			var picture := cell
			if cell<2:
				var local_style := (number+variant+stage*3+cell)%5
				if local_style>0: picture = 40+cell*4+local_style-1
			var lot_plan := Transform2D(float(lot[3]),Vector2.ONE*float(lot[2]),0.,_xy(lot))
			tiles.tile(picture,8,6,frame*lot_plan)
			if stage==0 and kind in ["Smithy","Gunsmith","Porcelain Kiln","Cannon Foundry"] and width>.35:
				sprites.append([at,width*1.12,0.])
	var approach := PackedVector2Array()
	for pair: Array in town.path: approach.append(_xy(pair))
	# Cover the anti-aliased end of both strips inside the district gate.
	approach.append(_xy(town.entry)+direction.normalized()*minf(.15,.06*radius))
	var paved := tier>=2
	streets.lane(approach,minf(.129,.06*radius),paved)
	if not paved: return
	for i in layout.lanes.size():
		var path := PackedVector2Array()
		var points: Array = layout.lanes[i]
		var count := points.size()
		for j in count:
			if j%2==0 or j+1==count: path.append(frame*_xy(points[j]))
		streets.lane(path,minf(.125,.025*radius),paved)

func _docks(row: Dictionary, built: Dictionary, tiles: Brush) -> void:
	# The harbor layer owns slipways, cargo, boats and clearance. Snap our
	# roof plans to those same warehouse rectangles, even on a narrow pier.
	var level := clampi(int(built.get("Harbor",0)),1,10)
	var island := int(built.get("Artificial Island",0))>0
	var scale_factor := float(row.scale)
	var frame := _frame(_xy(row.point),scale_factor,float(row.angle))
	var covers: Array[Rect2] = []
	if row.narrow:
		if island: return
		if level>=3: covers.append(Rect2(-1.585,.32,1.23,.66))
		if level>=6: covers.append(Rect2(.47,.32,1.3,.66))
	elif row.get("public_road",false):
		covers = harbors._quay_stores(row,level,island)
	else:
		if level>=2: covers.append(Rect2(-1.90,-1.225,1.36,.79))
		if level>=4: covers.append(Rect2(.51,-1.385,1.58,.95))
		if level>=7: covers.append(Rect2(-.415,-1.53,.71,.60))
	if not island and level>=8: covers.append(Rect2(1.455,.685,.71,.65))
	if not island and level>=10: covers.append(Rect2(-.39,3.68,.78,.62))
	for i in covers.size():
		var rect := covers[i]
		var kind := 39 if level<4 else (38 if level>=7 or i%2==1 else 37)
		tiles.tile(kind,8,6,frame*Transform2D(0.,rect.size*1.12,0.,rect.get_center()))

func _life(block: Block, sprites: Array) -> void:
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.mesh = QuadMesh.new()
	batch.use_custom_data = true
	batch.instance_count = sprites.size()
	for i in sprites.size():
		var row: Array = sprites[i]
		var point: Vector2 = row[0]
		var angle := float(row[3]) if row.size()>3 else 0.
		var size := clampf(float(row[1]),.5,2.4)
		batch.set_instance_transform_2d(i,_frame(point,size,angle))
		batch.set_instance_custom_data(i,Color(row[2],fposmod(point.dot(Vector2(.037,.193)),1.),0.,0.))
	var effect := MultiMeshInstance2D.new()
	effect.multimesh = batch
	effect.material = _smoke
	block.activity = effect
	block.add_child(effect)

func set_motion_enabled(enabled: bool) -> void:
	if motion_enabled == enabled: return
	motion_enabled = enabled
	_window = Rect2i()
	if not enabled:
		for block in _tiles.values():
			if is_instance_valid(block.activity): block.activity.hide()
