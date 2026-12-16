extends RefCounted
## Cache full-resolution, lossless flag sources with mipmaps for small badges.
static var cache: Dictionary = {}
static func texture(path: String) -> Texture2D:
	if cache.has(path):return cache[path]
	var surface: Image
	if ResourceLoader.exists(path):
		var source=load(path)
		if source is Texture2D:surface=source.get_image()
	if surface==null and FileAccess.file_exists(path):surface=Image.load_from_file(path)
	if surface==null or surface.is_empty():return null
	if surface.is_compressed():surface.decompress()
	surface.generate_mipmaps()
	if cache.size()>=64:cache.erase(cache.keys()[0])
	cache[path]=ImageTexture.create_from_image(surface)
	cache[path].set_meta("historical_flag",true)
	return cache[path]
