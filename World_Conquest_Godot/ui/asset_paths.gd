extends RefCounted
## Presentation compatibility for existing saved texture URLs; never rewrite IDs/saves.
static func canonical(path: String) -> String:
	if path.begins_with("res://assets/"): path = "res://Assets/" + path.trim_prefix("res://assets/")
	if path.begins_with("assets/"): path = "Assets/" + path.trim_prefix("assets/")
	if path.begins_with("res://Assets/flags/") and path.ends_with(".svg") and not FileAccess.file_exists(path):
		var png := path.get_basename() + ".png"
		if FileAccess.file_exists(png): return png
	return path
