extends Node2D
## Retained regional topography. The base mesh uses the same triangles as
## political fills, picking and fog. Shared material per survey sheet.
const ROOT := "res://data/regions/frontier/"
const ART := "res://Assets/terrain/frontier_sources/"
const GROUND = preload("res://map/frontier_relief.gdshader")
const WATER = preload("res://map/frontier_water.gdshader")
const NOISE = preload("res://Assets/terrain/sea_sky_noise.png")
var _river_vertices := PackedVector2Array()
var _river_uv := PackedVector2Array()
var _river_colors := PackedColorArray()
var _river_indices := PackedInt32Array()
var _seasons: Array[ShaderMaterial] = []
var _shore: ShaderMaterial
var _wave_motion := true
var _month := -1
var sheets := 0
var channels := 0

func configure(data) -> void:
	name = "FrontierRelief"
	_coast()
	var materials := {}
	var branches := Image.load_from_file(ProjectSettings.globalize_path(ART+"larch.png"))
	branches.generate_mipmaps()
	var larch := ImageTexture.create_from_image(branches)
	var ranges := Image.load_from_file(ProjectSettings.globalize_path(ART+"glades.png"))
	ranges.convert(Image.FORMAT_R8)
	var clearings := ImageTexture.create_from_image(ranges)
	var buckets := {}
	for pack: Dictionary in data.scenario.region_modules:
		if pack.id != "frontier": continue
		for sheet: Dictionary in pack.charts:
			var id: String = sheet.id
			var mat := ShaderMaterial.new()
			mat.shader = GROUND
			var bitmap := Image.load_from_file(ProjectSettings.globalize_path(ART+id+"_relief.png"))
			if bitmap == null or bitmap.is_empty():
				push_error("Missing topography for " + id)
				continue
			bitmap.generate_mipmaps()
			mat.set_shader_parameter("relief",ImageTexture.create_from_image(bitmap))
			mat.set_shader_parameter("paper",NOISE)
			mat.set_shader_parameter("branches",larch)
			mat.set_shader_parameter("glades",clearings)
			_seasons.append(mat)
			mat.set_shader_parameter("canopy",preload("res://Assets/terrain/forest_topdown_tile.png"))
			mat.set_shader_parameter("fields",preload("res://Assets/terrain/fields_topdown_tile.png"))
			mat.set_shader_parameter("origin",Vector2(sheet.focus[0],sheet.focus[1]))
			mat.set_shader_parameter("span",4.5 if id=="north" else 1.5)
			mat.set_shader_parameter("northern",id=="north")
			materials[id] = mat
			buckets[id] = {}
			sheets += 1
	for id: String in data.province_ids:
		var sheet: String = data.provinces[id].get("frontier_chart","")
		if not materials.has(sheet): continue
		var cell := Vector2i((Vector2(data.centers[id])/640.).floor())
		if not buckets[sheet].has(cell): buckets[sheet][cell] = PackedVector2Array()
		buckets[sheet][cell].append_array(data.packed_triangles[id])
	for id: String in buckets:
		for points: PackedVector2Array in buckets[id].values():
			_batch(points,materials[id])
	_blend_banks(materials)
	var water: Dictionary = data._read_json(ROOT+"water.json")
	for lake: Dictionary in water.lakes:
		for xy: Array in lake.triangles:
			_river_indices.append(_river_vertices.size())
			_river_vertices.append(Vector2(xy[0],xy[1]))
			_river_uv.append(Vector2.ZERO)
			_river_colors.append(Color.WHITE)
	for river: Dictionary in water.rivers:
		_ribbon(river.points,river.width)
		channels += 1
	var water_mat := ShaderMaterial.new()
	water_mat.shader = WATER
	_seasons.append(water_mat)
	water_mat.set_shader_parameter("pattern",NOISE)
	_batch(_river_vertices,water_mat,true)
	_river_vertices.clear()
	_river_uv.clear()
	_river_colors.clear()
	_river_indices.clear()

# Retained strips soften the inland edge of the height survey. They use
# the same world coordinates and seasonal materials as the surrounding land.
func _blend_banks(materials: Dictionary) -> void:
	var file := FileAccess.open(ROOT+"border_soil.bin",FileAccess.READ)
	if not file or file.get_buffer(4).get_string_from_ascii()!="SOIL": return
	for chart in ["north","vietnam"]:
		var n := file.get_32()
		if n<=0 or n%3!=0 or n>300000 or file.get_position()+12*n>file.get_length(): return
		var rows := file.get_buffer(12*n).to_float32_array()
		if not materials.has(chart): continue
		var vertices := PackedVector2Array()
		var colors := PackedColorArray()
		vertices.resize(n)
		colors.resize(n)
		for i in n:
			vertices[i] = Vector2(rows[3*i],rows[3*i+1])
			colors[i] = Color(1.,1.,1.,rows[3*i+2])
		_batch(vertices,materials[chart],false,colors)

func _batch(points: PackedVector2Array, ink: Material, water := false, colors := PackedColorArray()) -> void:
	if points.size()<3: return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	if not colors.is_empty(): arrays[Mesh.ARRAY_COLOR] = colors
	if water:
		arrays[Mesh.ARRAY_COLOR] = _river_colors
		arrays[Mesh.ARRAY_TEX_UV] = _river_uv
		arrays[Mesh.ARRAY_INDEX] = _river_indices
	var surface := ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var item := MeshInstance2D.new()
	item.mesh = surface
	item.material = ink
	add_child(item)

func _ribbon(raw: Array, width: float) -> void:
	var points := PackedVector2Array()
	for xy: Array in raw:
		var p := Vector2(xy[0],xy[1])
		if points.is_empty() or p.distance_squared_to(points[-1])>.001: points.append(p)
	if points.size()<2: return
	# Round just the tips of polyline bends, keeping the channel within
	# its surveyed banks and preserving the bridge crossing coordinates.
	var rounded := PackedVector2Array([points[0]])
	for i in range(1,points.size()-1):
		var limit := minf(1.25,width*.45)
		var prev := points[i].lerp(points[i-1],minf(.28,limit/points[i].distance_to(points[i-1])))
		var next := points[i].lerp(points[i+1],minf(.28,limit/points[i].distance_to(points[i+1])))
		rounded.append(prev)
		rounded.append(prev*.25+points[i]*.5+next*.25)
		rounded.append(next)
	rounded.append(points[-1])
	points = rounded
	var length := 0.
	for i in points.size():
		var a := points[maxi(0,i-1)]
		var b := points[mini(points.size()-1,i+1)]
		var n := (b-a).normalized().orthogonal()*width*.87
		var start := _river_vertices.size()
		length += points[i].distance_to(a)
		for side: int in [-1,1]:
			_river_vertices.append(points[i]+n*side)
			_river_uv.append(Vector2(length,side))
			_river_colors.append(Color.BLACK)
		if i>0:
			_river_indices.append_array(PackedInt32Array([start-2,start-1,start,start,start-1,start+1]))

# Coastal strips share three one-channel pages. Each strip has a one-texel
# gutter so bilinear filtering cannot bleed between unrelated bays.
func _coast() -> void:
	var file := FileAccess.open(ROOT+"shoals.bin",FileAccess.READ)
	if not file or file.get_buffer(4).get_string_from_ascii()!="SHL1":
		push_error("Missing shore survey")
		return
	var side := file.get_32()
	var count := file.get_32()
	if side!=192 or count>4096: return
	var step := side+2
	_shore = ShaderMaterial.new()
	_shore.shader = preload("res://map/frontier_coast.gdshader")
	_shore.set_shader_parameter("pattern",NOISE)
	_seasons.append(_shore)
	for base in range(0,count,192):
		var n := mini(192,count-base)
		var page := Image.create_empty(16*step,ceili(n/16.)*step,false,Image.FORMAT_R8)
		var coords := PackedVector2Array()
		var uv := PackedVector2Array()
		var extent := Vector2(page.get_size())
		for j in n:
			var origin := file.get_buffer(8).to_int32_array()
			var corner := Vector2(origin[0],origin[1])
			var pixels := file.get_buffer(file.get_32()).decompress(step*step,FileAccess.COMPRESSION_DEFLATE)
			if pixels.size()!=step*step:
				push_error("Damaged coastline tile")
				return
			var tile := Image.create_from_data(step,step,false,Image.FORMAT_R8,pixels)
			var at := Vector2i(j%16,j/16)*step
			page.blit_rect(tile,Rect2i(Vector2i.ZERO,tile.get_size()),at)
			for k: Vector2 in [Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.ZERO,Vector2.ONE,Vector2.DOWN]:
				coords.append(corner+k*side)
				uv.append((Vector2(at)+Vector2.ONE+k*side)/extent)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = coords
		arrays[Mesh.ARRAY_TEX_UV] = uv
		var surface := ArrayMesh.new()
		surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		var item := MeshInstance2D.new()
		item.mesh = surface
		item.texture = ImageTexture.create_from_image(page)
		item.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		item.material = _shore
		add_child(item)

func set_zoom(value: float) -> void:
	if _shore != null: _shore.set_shader_parameter("view_zoom",value)

func set_month(month: int) -> void:
	if month == _month: return
	_month = clampi(month,1,12)
	var winter: float = [1.,1.,.95,.78,.54,.32,.23,.27,.54,.78,.92,1.][_month-1]
	for ink: ShaderMaterial in _seasons: ink.set_shader_parameter("winter",winter)


func set_motion_enabled(enabled: bool) -> void:
	if _wave_motion == enabled or _shore == null: return
	_wave_motion = enabled
	_shore.set_shader_parameter("wave_motion", enabled)
