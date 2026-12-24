extends SceneTree
## Developer-only second stage. The game reads the resulting indexed tile pack.
const WIDTH := 400
const MAGIC := "JPM1"
const BYTES := WIDTH * WIDTH * 16
const TARGET := "res://data/scenarios/japan_1400/mountains.bin"

func _initialize() -> void:
	bake.call_deferred()

func bake() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty() or DisplayServer.get_name() == "headless":
		print("Supply the raw terrain file after -- and use the GL renderer.")
		quit(1)
		return
	var f := FileAccess.open(args[-1],FileAccess.READ)
	if not f or f.get_length() == 0 or f.get_length() % (BYTES*2+8) != 0:
		quit(2)
		return
	var viewport := SubViewport.new()
	viewport.size = Vector2i(WIDTH, WIDTH)
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(viewport)
	var surface := ColorRect.new()
	surface.size = Vector2(viewport.size)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://tools/bake_japan_mountains.gdshader")
	mat.set_shader_parameter("grit", load("res://Assets/terrain/ground_micro_detail.png"))
	mat.set_shader_parameter("noise_tex", load("res://Assets/terrain/sea_sky_noise.png"))
	mat.set_shader_parameter("land_coverage", load("res://Assets/terrain/japan_1400_land_coverage.png"))
	mat.set_shader_parameter("biome", load("res://Assets/terrain/japan_1400_landscape_mask.png"))
	surface.material = mat
	viewport.add_child(surface)
	await process_frame
	var pack := FileAccess.open(TARGET + ".tmp",FileAccess.WRITE)
	if not pack:
		quit(3)
		return
	pack.store_buffer(MAGIC.to_ascii_buffer())
	pack.store_32(0)
	var index := StreamPeerBuffer.new()
	var count := 0
	var form := ImageTexture.new()
	var grades := ImageTexture.new()
	var tiles := 0
	while f.get_position() < f.get_length():
		var origin := Vector2i(f.get_32(), f.get_32())
		mat.set_shader_parameter("origin",Vector2(origin))
		for tex: ImageTexture in [form,grades]:
			var raw := Image.create_from_data(WIDTH, WIDTH, false, Image.FORMAT_RGBAF, f.get_buffer(BYTES))
			if tiles == 0: tex.set_image(raw)
			else: tex.update(raw)
		if tiles == 0:
			mat.set_shader_parameter("form",form)
			mat.set_shader_parameter("grades",grades)
		tiles += 1
		await RenderingServer.frame_post_draw
		var art := viewport.get_texture().get_image()
		if art.get_used_rect().size == Vector2i.ZERO: continue
		art.fix_alpha_edges()
		art.generate_mipmaps()
		if art.compress(Image.COMPRESS_S3TC) != OK or art.get_format() != Image.FORMAT_DXT5:
			printerr("DXT5 compression unavailable ", art.get_format())
			quit(4)
			return
		var raw := art.get_data()
		var encoded := raw.compress(FileAccess.COMPRESSION_ZSTD)
		index.put_u16(origin.x / 16)
		index.put_u16(origin.y / 16)
		index.put_u32(encoded.size())
		pack.store_buffer(encoded)
		count += 1
		if tiles % 100 == 0: print(tiles," processed, ",pack.get_position()," bytes")
	if count == 0:
		quit(5)
		return
	var length := pack.get_position()
	pack.store_buffer(index.data_array)
	pack.seek(4)
	pack.store_32(count)
	pack.close()
	print(count," mountain tiles, ",length," bytes")
	quit(DirAccess.rename_absolute(TARGET+".tmp",TARGET))
