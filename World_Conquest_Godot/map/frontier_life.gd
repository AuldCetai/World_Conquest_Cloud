extends Node2D
## Surveyed details, traffic and wildlife. The disk index is the only full
## lookup at startup. Camera motion just reuses the visible MultiMeshes.
const INK := preload("res://map/frontier_life.gdshader")
const MODES := ["Political","Terrain","Provinces","Ownership (polygons)"]
const SITE_FILE := "res://map/frontier_life_sites.bin"
const PLATE_FILE := "res://map/frontier_life_plates.bin"
const KEEP := 96
const RECORD := 32
var _source: FileAccess
var _data
var _book: Texture2D
var _quad := QuadMesh.new()
var _index := {}
var _entries := {}
var _shown := {}
var _window := Rect2i()
var _size := 0
var _epoch := 0
var _dev := {}
var _observer := ""
var mesh_builds := 0

func configure(data) -> void:
	name = "FrontierLife"
	hide()
	_data = data
	_window = Rect2i()
	_index.clear()
	_entries.clear()
	_shown.clear()
	_book = null
	_source = null
	_dev = {}
	_observer = ""
	_epoch = 0
	mesh_builds = 0
	queue_redraw()
	if data==null or not data.modules.any(func(m: Dictionary):return m.get("id","")=="frontier"): return
	var source := FileAccess.open(SITE_FILE,FileAccess.READ)
	if not source or source.get_buffer(8).get_string_from_ascii()!="FRLIFE01":
		push_error("Missing or damaged frontier life survey")
		return
	_size = source.get_32()
	var count := source.get_32()
	var base := 16+count*12
	if _size<1 or base>source.get_length():
		push_error("Invalid frontier life index")
		return
	var coords := source.get_buffer(count*12).to_int32_array()
	for k in range(0,coords.size(),3):
		_index[Vector2i(coords[k],coords[k+1])] = Vector2i(base,coords[k+2])
		base += coords[k+2]*RECORD
	if base!=source.get_length():
		push_error("Incomplete frontier life index")
		_index.clear()
		return
	_source = source
	var ink := ShaderMaterial.new()
	ink.shader = INK
	material = ink
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func _read_atlas() -> void:
	var file := FileAccess.open(PLATE_FILE,FileAccess.READ)
	if not file or file.get_length()!=2796204:
		push_error("Missing or damaged frontier life plates")
		return
	var image := Image.create_from_data(1024,512,true,Image.FORMAT_RGBA8,file.get_buffer(file.get_length()))
	_book = ImageTexture.create_from_image(image)

func apply_snapshot(state: Dictionary, development: Dictionary, patch: Dictionary={}) -> void:
	if _source==null: return
	var tag := str(state.get("player_tag",_observer))
	_dev = development
	# Local building-only patches affect houses in FrontierHamlets. Wildlife
	# does not depend on them, and sight is constant on that path.
	if _epoch>0 and tag==_observer and not patch.is_empty(): return
	_observer = tag
	_epoch += 1
	var changed := false
	for key: Vector2i in _shown:
		if _sync(key): changed = true
	if changed: queue_redraw()

func set_camera(zoom: float,offset: Vector2,viewport: Vector2,mode: String) -> void:
	if _source==null: return
	if zoom<3.5 or mode not in MODES:
		hide()
		_shown.clear()
		_window = Rect2i()
		return
	modulate.a = smoothstep(3.5,7.5,zoom)
	var view := Rect2(-offset/zoom,viewport/zoom).grow(15.)
	var low := Vector2i((view.position/_size).floor())
	var last := Vector2i((view.end/_size).floor())
	var window := Rect2i(low,last-low+Vector2i.ONE)
	if window==_window: return
	_window = window
	_shown.clear()
	for y in range(low.y,last.y+1):
		for x in range(low.x,last.x+1):
			var key := Vector2i(x,y)
			if not _index.has(key): continue
			_shown[key] = true
			_sync(key)
			var batch: Dictionary = _entries[key]
			_entries.erase(key)
			_entries[key] = batch
	if _entries.size()>KEEP:
		for key: Vector2i in _entries.keys():
			if _entries.size()<=KEEP: break
			if not _shown.has(key): _entries.erase(key)
	visible = not _shown.is_empty()
	if visible and _book==null: _read_atlas()
	queue_redraw()

func _read(key: Vector2i) -> Dictionary:
	var where: Vector2i = _index[key]
	_source.seek(where.x)
	var bytes := _source.get_buffer(where.y*RECORD)
	var ids := bytes.to_int32_array()
	var grouped := {}
	for j in range(0,ids.size(),8):
		var id := "JPN-%06d"%ids[j]
		if not grouped.has(id): grouped[id] = []
		grouped[id].append(j)
	return {"epoch":-1,"groups":grouped,"values":bytes.to_float32_array(),
		"slots":ids,"revision":{},"instances":null}

func _sync(key: Vector2i) -> bool:
	if not _entries.has(key): _entries[key] = _read(key)
	var batch: Dictionary = _entries[key]
	if batch.epoch==_epoch: return false
	batch.epoch = _epoch
	var next := {}
	var count := 0
	for id: String in batch.groups:
		if int(_data.visibility.get(id,0))!=2: continue
		# People at work come slightly more into focus in developed settlements.
		next[id] = mini(3,maxi(0,floori(float(_dev.get(id,0))/3.)))
		count += batch.groups[id].size()
	if batch.revision==next: return false
	batch.revision = next
	if count==0:
		batch.instances = null
		return true
	var values: PackedFloat32Array = batch.values
	var slots: PackedInt32Array = batch.slots
	var instances := MultiMesh.new()
	instances.transform_format = MultiMesh.TRANSFORM_2D
	instances.use_custom_data = true
	instances.mesh = _quad
	instances.instance_count = count
	var n := 0
	for id: String in next:
		for j: int in batch.groups[id]:
			var width := values[j+4]
			var loc := Vector2(values[j+2],values[j+3])
			var angle := values[j+5]
			var plate := slots[j+1]
			var alpha := .76+.08*int(next[id]) if plate==22 else 1.
			instances.set_instance_transform_2d(n,Transform2D(angle,Vector2.ONE*width,0.,loc))
			instances.set_instance_custom_data(n,Color(plate,values[j+7],values[j+6]/width,alpha))
			n += 1
	# Include the maximum motion envelope even if an isolated animal's
	# static pivot sits just outside the viewport.
	var origin := Vector2(key)*_size - Vector2.ONE*15.
	instances.custom_aabb = AABB(Vector3(origin.x,origin.y,-1.),Vector3(_size+30.,_size+30.,2.))
	batch.instances = instances
	mesh_builds += 1
	return true

func _draw() -> void:
	if _book==null: return
	for key: Vector2i in _shown:
		var instances: MultiMesh = _entries[key].instances
		if instances!=null: draw_multimesh(instances,_book)
