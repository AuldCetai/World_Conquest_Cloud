extends RefCounted
## Cache full-resolution, lossless flag sources with mipmaps for small badges.
static var cache: Dictionary = {}
static var _catalog: Dictionary = {}
static var _catalog_ready := false
static var _checked: Dictionary = {}
static func _master(path: String) -> String:
	if _checked.has(path):return _checked[path]
	if not _catalog_ready:
		_catalog_ready=true
		var index_path:="res://Assets/flags/vector/index.json"
		if FileAccess.file_exists(index_path):
			var value=JSON.parse_string(FileAccess.get_file_as_string(index_path))
			if value is Dictionary:_catalog=value.get("flags",{})
	var entry: Dictionary=_catalog.get(path.get_file(),{})
	var selected:=""
	if not entry.is_empty() and FileAccess.file_exists(path) and FileAccess.get_sha256(path)==str(entry.get("source_sha256","")):
		var candidate:="res://"+str(entry.get("vector",""))
		if FileAccess.file_exists(candidate) or ResourceLoader.exists(candidate):selected=candidate
	_checked[path]=selected
	return selected
static func texture(path: String) -> Texture2D:
	path = preload("res://ui/asset_paths.gd").canonical(path)
	if cache.has(path):return cache[path]
	var surface: Image
	var master:=_master(path)
	if not master.is_empty():
		if FileAccess.file_exists(master):
			surface=Image.load_from_file(ProjectSettings.globalize_path(master))
		elif ResourceLoader.exists(master):
			var source=load(master)
			if source is Texture2D:surface=source.get_image()
		if surface!=null and not surface.is_empty():
			if surface.is_compressed():surface.decompress()
			surface.resize(256,171,Image.INTERPOLATE_LANCZOS)
	if surface==null and ResourceLoader.exists(path):
		var source=load(path)
		if source is Texture2D:surface=source.get_image()
	if surface==null and FileAccess.file_exists(path):surface=Image.load_from_file(path)
	if surface==null or surface.is_empty():return null
	if surface.is_compressed():surface.decompress()
	surface.generate_mipmaps()
	if cache.size()>=32:cache.erase(cache.keys()[0])
	cache[path]=ImageTexture.create_from_image(surface)
	cache[path].set_meta("historical_flag",true)
	cache[path].set_meta("vector_master",not master.is_empty())
	return cache[path]
