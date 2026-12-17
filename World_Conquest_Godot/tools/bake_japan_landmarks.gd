extends SceneTree
## Regenerate the landmark cache with --headless --script res://tools/bake_japan_landmarks.gd
const Landmarks = preload("res://map/japan_landmarks.gd")

func _initialize() -> void:
	var image := Landmarks.build()
	if not image or image.get_width()!=Landmarks.SIDE or image.get_height()!=Landmarks.SIDE or not image.has_mipmaps():
		quit(1)
		return
	var encoded := image.get_data().compress(FileAccess.COMPRESSION_DEFLATE)
	var file := FileAccess.open(Landmarks.CACHE,FileAccess.WRITE)
	if not file or encoded.is_empty():
		quit(1)
		return
	file.store_buffer(encoded)
	file.close()
	print("Top-down settlements ",encoded.size()," bytes")
	quit()
