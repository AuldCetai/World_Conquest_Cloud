extends Node2D
## Visual ocean life. Each four-byte survey record is a track, never a unit.
## World-space poses are evaluated on the GPU. Panning only replaces batches
## after crossing a cell edge. Neither game days nor fog write to these records.

const Detail := preload("res://map/japan_closeup.gd")
const Humpback := preload("res://map/japan_whales.gd")
const Passage := preload("res://map/passage.gd")
const Motion := preload("res://map/ocean_life.gdshader")
const PATH := "res://data/regions/bluewater/ocean_life.bin"
const ORIGIN := Vector2(-7600,-5580)
const SPAN := Vector2(21600,25600)
const SIZES := [472,181,74]
const THRESHOLDS := [.23,.88,2.55]
# A fixed flight limit drops whole rows at the bottom of wide views.
# Grow only a full batch, then keep those slots for subsequent pans.
const INITIAL_SLOTS := 96
const MAX_MEMBERS := [2,3,10,6]
const VIEW_MARGIN := 74.0
const ORCA := """<defs>
<linearGradient id="spine" x1="0%" y1="0%" x2="0%" y2="100%"><stop offset="0" stop-color="#08161e"/><stop offset=".17" stop-color="#304859"/><stop offset=".36" stop-color="#476173"/><stop offset=".69" stop-color="#162833"/><stop offset="1" stop-color="#071620"/></linearGradient>
<g id="broad">
<path d="M25 -30C4 -56 7 -85 -32 -90C-61 -93 -69 -84 -61 -67Q-58 -58 5 -34Z" fill="#192d3c" stroke="#092433" stroke-width="5"/>
<path d="M6 -56Q-20 -97 -58 -80Q-21 -87 6 -51Z" fill="#64818a"/>
<path d="M-159 0C-175 -36 -192 -69 -239 -89Q-211 -55 -224 -35Q-233 -17 -210 -4L-200 0Z" fill="#152938" stroke="#081e2b" stroke-width="4"/>
<path d="M-178 -22Q-198 -65 -228 -80Q-202 -56 -202 -23Z" fill="#4a6672"/>
</g></defs>
<use href="#broad"/><use href="#broad" transform="scale(1 -1)"/>
<path d="M-204 0Q-183 -14 -146 -12C-51 -19 -1 -64 128 -58Q239 -47 243 0Q240 47 128 58C-1 64 -51 19 -146 12Q-183 14 -204 0Z" fill="url(#spine)" stroke="#071a2a" stroke-width="4"/>
<path d="M143 -47C173 -41 177 -22 152 -22Q132 -24 121 -40ZM143 47C173 41 177 22 152 22Q132 24 121 40Z" fill="#e1e9de"/>
<path d="M-87 -4Q-83 -29 -55 -35Q-38 -37 -24 -20Q-86 -19 -53 25Q-69 27 -79 12Z" fill="#abc2c4"/>
<path d="M-45 0Q-43 -14 -30 -18L14 -4L34 5Q-13 8 -45 0" fill="#0c1e28"/>
<path d="M-45 -3Q-42 -16 -29 -13L13 -3Z" fill="#557482"/>
<path d="M-12 -40Q55 -65 126 -52L69 -48Z" fill="#9ab2b8"/>
<path d="M188 -29Q229 -21 229 8L223 -6Z" fill="#60768a"/>
<path d="M120 -8Q94 -3 106 -18L108 -13ZM120 8Q94 3 106 18L108 13Z" fill="#051c28"/>"""

var _on := true
var _ready_chart := false
var _camera := Rect2()
var _scale := -1.
var _painted_scale := -1.
var _unavailable := {}
var _rows: Array[PackedByteArray] = []
var _windows: Array[Rect2i] = []
var _batches: Dictionary = {}
var _used := PackedInt32Array([0,0,0,0])
var _groups := PackedInt32Array([0,0,0,0])
var rebuilds := 0

func configure(data) -> void:
	name = "OceanLife"
	hide()
	_ready_chart = false
	_unavailable.clear()
	_used.fill(0)
	_groups.fill(0)
	_rows.clear()
	_windows.clear()
	_scale = -1.
	_painted_scale = -1.
	if data == null or data.scenario.get("ocean_expansion_version",0) != 1: return
	if data.world_rect != Rect2(ORIGIN,SPAN): return
	var file := FileAccess.open(PATH,FileAccess.READ)
	if not file or file.get_buffer(8).get_string_from_ascii() != "WCLIFE01": return
	for pitch: int in SIZES:
		var dims := Vector2i((SPAN/pitch).ceil())
		if file.get_32() != pitch or file.get_32() != dims.x or file.get_32() != dims.y: return
		var bytes := file.get_buffer(4*dims.x*dims.y)
		if bytes.size() != 4*dims.x*dims.y: return
		_rows.append(bytes)
		_windows.append(Rect2i())
	_ready_chart = file.get_position() == file.get_length()

func set_motion_enabled(enabled: bool) -> void:
	if _on == enabled: return
	_on = enabled
	if not enabled: hide()
	elif _scale > 0.: update_camera(_camera,_scale)

func update_camera(view: Rect2, zoom: float) -> void:
	# Keep the latest camera even while motion is disabled. Resuming at
	# another zoom must never revive the last visible patch for one frame.
	_camera = view
	_scale = zoom
	if not _ready_chart or not _on or not Detail.enabled or zoom <= THRESHOLDS[0] or not view.has_area():
		hide()
		return
	var changed := false
	var rim := view.grow(VIEW_MARGIN)
	for i in SIZES.size():
		var window := Rect2i()
		if zoom > THRESHOLDS[i]:
			var pitch: int = SIZES[i]
			var low := Vector2i(((rim.position-ORIGIN)/pitch).floor())
			var high := Vector2i(((rim.end-ORIGIN)/pitch).floor())
			var bounds := Rect2i(Vector2i.ZERO,Vector2i((SPAN/pitch).ceil()))
			window = Rect2i(low,high-low+Vector2i.ONE).intersection(bounds)
		if _windows[i] != window:
			changed = true
			_windows[i] = window
	if changed:
		# On the first visit to a dense setting the initial pass also counts
		# every group that would have fallen outside the buffer. A second
		# pass is only needed if at least one species actually ran out.
		for _attempt in 2:
			_used.fill(0)
			_groups.fill(0)
			for i in SIZES.size():
				_gather(i)
			var resized := false
			for family: int in _batches:
				var mesh: MultiMesh = _batches[family].multimesh
				if _groups[family] > mesh.instance_count:
					mesh.visible_instance_count = 0
					mesh.instance_count = nearest_po2(_groups[family])
					resized = true
			if not resized: break
		for family: int in _batches:
			_batches[family].visible = _used[family] > 0
			_batches[family].multimesh.visible_instance_count = _groups[family]
		rebuilds += 1
	if changed or _painted_scale != zoom:
		for batch: MultiMeshInstance2D in _batches.values():
			batch.material.set_shader_parameter("zoom",zoom)
	_painted_scale = zoom
	visible = _used[0]+_used[1]+_used[2]+_used[3] > 0

func _gather(tier: int) -> void:
	var pitch: int = SIZES[tier]
	var cols := ceili(SPAN.x / pitch)
	var region := _windows[tier]
	var row := _rows[tier]
	for y in range(region.position.y,region.end.y):
		var idx := (y*cols+region.position.x)*4
		for x in range(region.position.x,region.end.x):
			var kind := row[idx+2]
			if kind > 0 and kind <= 6:
				var seed_num := row[idx+3]
				var pos := ORIGIN + (Vector2(x,y)+Vector2(row[idx],row[idx+1])/255.)*pitch
				# The ice shader has isolated leading floes before the main
				# pack. Keep the southernmost tracks in the air. Stagger the
				# transition by site so it does not draw a line of latitude.
				var south := pos.y*(16.1/2400.) - 45.8
				if kind <= 3 and south > 52.75+.60*((seed_num%8)/7.): kind = 6
				var family := 0 if kind <= 2 else mini(kind-2,3)
				var count := 1
				match kind:
					2: count = 2
					3: count = 2 + seed_num%2
					4: count = 6 + seed_num%5
					5: count = 3 + seed_num%4
					6: count = 2 + seed_num%3
				if not _batches.has(family) and not _unavailable.has(family): _prepare(family)
				if _batches.has(family):
					var mesh: MultiMesh = _batches[family].multimesh
					var slot := _groups[family]
					_groups[family] += 1
					_used[family] += count
					if slot < mesh.instance_count:
						var anchor := Transform2D(fposmod(2.399963*seed_num,TAU),pos)
						mesh.set_instance_transform_2d(slot,anchor)
						mesh.set_instance_custom_data(slot,Color(seed_num/255.,count/10.,tier*.5,1. if kind == 6 else 0.))
			idx += 4

func _illustration(family: int) -> Texture2D:
	if family == 3: return Passage.gull_art()
	if family == 2: return null
	var art: String = ORCA if family == 1 else Humpback.FIN + '<g transform="scale(1 -1)">' + Humpback.FIN + '</g>' + Humpback.BACK
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="224" viewBox="-500 -350 1000 700">'+art+'</svg>'
	var im := Image.new()
	if im.load_svg_from_string(svg) != OK: return null
	im.fix_alpha_edges()
	im.generate_mipmaps()
	return ImageTexture.create_from_image(im)

# One instanced transform per pod, flock or shoal. Encode the member index
# outside the texture's V range. The shader folds spare quads to a point.
func _group_mesh(members: int) -> ArrayMesh:
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	for i in members:
		for corner: Vector2 in [Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.DOWN]:
			vertices.append(corner-Vector2(.5,.5))
			uvs.append(corner+Vector2(0.,2.*i))
		for q: int in [0,1,2,2,3,0]: indices.append(i*4+q)
	var geometry := []
	geometry.resize(Mesh.ARRAY_MAX)
	geometry[Mesh.ARRAY_VERTEX] = vertices
	geometry[Mesh.ARRAY_TEX_UV] = uvs
	geometry[Mesh.ARRAY_INDEX] = indices
	var shape := ArrayMesh.new()
	shape.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,geometry,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	return shape

func _prepare(family: int) -> void:
	var art := _illustration(family)
	# Fish are shaded entirely from geometry. Missing painted species should
	# leave open water, never a white rectangle.
	if family != 2 and art == null:
		_unavailable[family] = true
		push_warning("Ocean life texture unavailable for family %d" % family)
		return
	var mesh := MultiMesh.new()
	mesh.transform_format = MultiMesh.TRANSFORM_2D
	mesh.use_custom_data = true
	mesh.mesh = _group_mesh(MAX_MEMBERS[family])
	mesh.instance_count = INITIAL_SLOTS
	mesh.visible_instance_count = 0
	mesh.custom_aabb = AABB(Vector3(ORIGIN.x-VIEW_MARGIN,ORIGIN.y-VIEW_MARGIN,-1.),Vector3(SPAN.x+2.*VIEW_MARGIN,SPAN.y+2.*VIEW_MARGIN,2.))
	var batch := MultiMeshInstance2D.new()
	batch.name = ["Humpbacks","Orcas","FlyingFish","Seabirds"][family]
	batch.texture = art
	batch.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	batch.multimesh = mesh
	var brush := ShaderMaterial.new()
	brush.shader = Motion
	brush.set_shader_parameter("family",family)
	brush.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
	batch.material = brush
	_batches[family] = batch
	add_child(batch)
