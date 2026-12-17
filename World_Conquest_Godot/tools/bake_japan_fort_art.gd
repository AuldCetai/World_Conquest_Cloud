extends SceneTree
## --headless --script res://tools/bake_japan_fort_art.gd
const Art = preload("res://map/japan_fort_art.gd")

func _initialize() -> void:
	var image := Art.build()
	if not image or not image.has_mipmaps():
		quit(1)
		return
	for y in Art.HEIGHT:
		for x in Art.WIDTH:
			if image.get_pixel(x,y).a <= .005: continue
			var offset := Vector2(x%Art.TILE,y%Art.TILE) + Vector2(.5,.5) - Vector2.ONE*Art.TILE*.5
			if offset.length() >= .5*Art.TILE:
				push_error("Fort exceeds pad at %s" % Vector2i(x,y))
				quit(1)
				return
	var encoded := image.get_data().compress(FileAccess.COMPRESSION_DEFLATE)
	var file := FileAccess.open(Art.CACHE,FileAccess.WRITE)
	if not file or encoded.is_empty():
		quit(1)
		return
	file.store_buffer(encoded)
	file.close()
	print("Top-down forts ",encoded.size()," bytes")
	quit()
