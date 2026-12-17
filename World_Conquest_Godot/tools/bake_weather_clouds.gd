extends SceneTree
## Offline cloud lighting atlas. Bake once with the graphical Godot executable.
## Stores transmittance, scattered light and cloud height, including mipmaps.
const CURRENTS = preload("res://assets/terrain/sea_sky_noise.png")
const VOLUME = preload("res://map/weather_clouds.gdshader")

func _initialize() -> void:
	render.call_deferred()

func render() -> void:
	var atlas := await bake_billows()
	var raw := atlas.get_data()
	var blob := raw.compress(FileAccess.COMPRESSION_DEFLATE)
	var file := FileAccess.open("res://map/weather_clouds.bin",FileAccess.WRITE)
	if not file or blob.is_empty() or not atlas.has_mipmaps():
		quit(1)
		return
	file.store_32(atlas.get_width())
	file.store_32(raw.size())
	file.store_buffer(blob)
	file.close()
	print("Cloud lighting atlas ",atlas.get_size()," ",blob.size()," bytes")
	quit()

func lattice() -> Texture2D:
	var values := PackedByteArray()
	values.resize(256*256*2)
	var rng := RandomNumberGenerator.new()
	rng.seed = 140061
	for i in 65536: values[2*i] = rng.randi() & 255
	for i in 65536:
		var j := ((i+37)&255) + ((i+(113<<8))&65280)
		values[2*i+1] = values[2*j]
	return ImageTexture.create_from_image(Image.create_from_data(256,256,false,Image.FORMAT_RG8,values))

func bake_billows() -> Image:
	var target := SubViewport.new()
	target.size = Vector2i(1536,1536)
	target.disable_3d = true
	target.render_target_update_mode = SubViewport.UPDATE_ONCE
	var rect := ColorRect.new()
	rect.size = Vector2(target.size)
	var volume := ShaderMaterial.new()
	volume.shader = VOLUME
	volume.set_shader_parameter("random_lattice",lattice())
	volume.set_shader_parameter("currents",CURRENTS)
	rect.material = volume
	target.add_child(rect)
	root.add_child(target)
	await RenderingServer.frame_post_draw
	var optical := target.get_texture().get_image()
	optical.convert(Image.FORMAT_RGB8)
	optical.generate_mipmaps()
	target.queue_free()
	return optical
