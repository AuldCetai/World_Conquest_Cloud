extends Node2D
## Ocean around the old sheet, plus sparse coast and relief tiles. Keep the
## original world coordinates even for islands west of the old map origin.
const Detail = preload("res://map/japan_closeup.gd")
const Ground = preload("res://map/region_ground.gdshader")
var _ocean: ShaderMaterial
var _wave_motion := true
var _terrain: ShaderMaterial
var _materials: Array[ShaderMaterial] = []
var _margins: Array[Rect2] = []
var tile_count := 0

# The pack is premade from coast geometry. Keep it independent of the
# animated actors, selection, visibility and the simulation's save format.
const SHELF_PATH := "res://data/regions/bluewater/continental_shelf.bin"

func _load_shelf(path: String) -> void:
	var file := FileAccess.open(path,FileAccess.READ)
	if file == null or file.get_length() < 100 or file.get_length() > 22 * 1024 * 1024: return
	if file.get_buffer(4).get_string_from_ascii() != "SHF2": return
	var cols := file.get_32()
	var rows := file.get_32()
	var side := file.get_32()
	var pitch := file.get_32()
	var page := file.get_32()
	var crystals := file.get_32()
	var start := file.get_buffer(8)
	file.seek(100) # Skip the two source hashes used by the offline regression.
	if cols < 1 or rows < 1 or cols > 1024 or rows > 1024 or side < 1 or side > 4096: return
	if pitch < 1 or pitch > 64 or page != 32 or crystals != 512: return
	var end_lookup := 2*cols*rows
	var end_depth := end_lookup+side*side
	var size := end_depth+2*crystals*crystals
	var blob := file.get_buffer(file.get_length()-file.get_position()).decompress(size,FileAccess.COMPRESSION_DEFLATE)
	if blob.size()!=size: return
	var lookup := Image.create_from_data(cols,rows,false,Image.FORMAT_RG8,blob.slice(0,end_lookup))
	var depth := Image.create_from_data(side,side,false,Image.FORMAT_R8,blob.slice(end_lookup,end_depth))
	var floes := Image.create_from_data(crystals,crystals,false,Image.FORMAT_RG8,blob.slice(end_depth))
	floes.generate_mipmaps()
	_ocean.set_shader_parameter("shelf_index", ImageTexture.create_from_image(lookup))
	_ocean.set_shader_parameter("shelf_depth", ImageTexture.create_from_image(depth))
	_ocean.set_shader_parameter("ice_plates", ImageTexture.create_from_image(floes))
	_ocean.set_shader_parameter("shelf_info", Vector4(start.decode_s32(0),start.decode_s32(4),pitch*page,page))
	_ocean.set_shader_parameter("southern_chart",true)

func configure(data) -> void:
	name = "IslandLandscape"
	var sheet := Rect2(Vector2.ZERO,data.map_size)
	var extent: Rect2 = data.world_rect
	# Overscan the unplayable ocean. A widescreen view centred on the
	# peninsula can see west of the last cell, especially in the atlas.
	if data.modules.any(func(pack: Dictionary): return pack.id=="korea"):
		extent = extent.grow(8192.)
	_margins = [
		Rect2(extent.position,Vector2(extent.size.x,-extent.position.y)),
		Rect2(extent.position.x,0,-extent.position.x,sheet.size.y),
		Rect2(sheet.end.x,0,extent.end.x-sheet.end.x,sheet.size.y),
		Rect2(extent.position.x,sheet.end.y,extent.size.x,extent.end.y-sheet.end.y)]
	_ocean = ShaderMaterial.new()
	_ocean.shader = Ground
	_ocean.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
	_ocean.set_shader_parameter("sheet",data.background)
	_ocean.set_shader_parameter("ambient_clouds",data.scenario.get("id","")!="japan_1400")
	_ocean.set_shader_parameter("sheet_size",sheet.size)
	material = _ocean
	_terrain = _ocean.duplicate()
	if data.scenario.get("ocean_expansion_version",0) == 1 and data.modules.any(func(m: Dictionary):return m.id=="bluewater"):
		_load_shelf(SHELF_PATH)
	_terrain.set_shader_parameter("relief_tile",true)
	_terrain.set_shader_parameter("groves",preload("res://Assets/terrain/forest_topdown_tile.png"))
	_terrain.set_shader_parameter("cropland",preload("res://Assets/terrain/fields_topdown_tile.png"))
	_materials = [_ocean,_terrain]
	for region: Dictionary in data.modules:
		var plan: Dictionary = region.get("land_tiles",{})
		if plan.is_empty(): continue
		var ground := _terrain
		if region.id == "korea":
			ground = ShaderMaterial.new()
			ground.shader = preload("res://map/korea_relief.gdshader")
			for key: String in ["pattern","groves","cropland"]:
				ground.set_shader_parameter(key,_terrain.get_shader_parameter(key))
			_materials.append(ground)
		var size := int(plan.pixels)
		var file := FileAccess.open(str(plan.path),FileAccess.READ)
		if not file or size < 4 or size > 1024:
			push_error("Missing or invalid relief for " + str(region.id))
			continue
		var source := Rect2(1,1,size-2,size-2)
		for tile: Array in plan.tiles:
			file.seek(int(tile[2]))
			var pixels := file.get_buffer(int(tile[3])).decompress(size*size*4,FileAccess.COMPRESSION_DEFLATE)
			if pixels.size() != size*size*4:
				push_error("Incomplete relief tile in " + str(region.id))
				continue
			var field := Image.create_from_data(size,size,false,Image.FORMAT_RGBA8,pixels)
			field.generate_mipmaps()
			var block := Tile.new()
			block.texture = ImageTexture.create_from_image(field)
			block.uv = source
			block.bounds = Rect2(tile[0],tile[1],plan.cell,plan.cell)
			block.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			block.material = ground
			add_child(block)
			tile_count += 1
	queue_redraw()

func set_motion_enabled(enabled: bool) -> void:
	if _wave_motion == enabled: return
	_wave_motion = enabled
	for shader: ShaderMaterial in _materials:
		shader.set_shader_parameter("wave_motion",enabled)
		shader.set_shader_parameter("wave_detail",Detail.enabled and enabled)

func set_view(zoom: float, mode: String) -> void:
	var detailed := Detail.enabled and mode in ["Political","Terrain","Provinces"]
	for shader: ShaderMaterial in _materials:
		shader.set_shader_parameter("view_zoom",Detail.visual_zoom(zoom))
		shader.set_shader_parameter("camera_zoom",zoom)
		shader.set_shader_parameter("wave_detail",Detail.enabled and _wave_motion)
		shader.set_shader_parameter("detailed",detailed)

func _draw() -> void:
	for strip in _margins:
		if strip.has_area(): draw_rect(strip,Color.WHITE)

# Individual CanvasItems let the engine reject off-screen tiles when zoomed
# in, without GDScript updates while dragging the camera.
class Tile extends Node2D:
	var texture: Texture2D
	var uv: Rect2
	var bounds: Rect2
	func _draw() -> void:
		# Allow linear filtering to sample the matching one-texel halo.
		draw_texture_rect_region(texture,bounds,uv,Color.WHITE,false,false)
