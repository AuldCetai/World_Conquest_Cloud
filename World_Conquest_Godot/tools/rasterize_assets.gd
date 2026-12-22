extends SceneTree
## Explicit offline conversion. Runtime never rasterizes SVGs.
func _initialize() -> void:
	var inputs: Array[String]=[]
	scan("res://assets",inputs)
	for path: String in inputs:
		var source:=FileAccess.get_file_as_string(path)
		var image:=Image.new()
		if image.load_svg_from_string(source,4.)!=OK:
			printerr("FAIL SVG ",path);quit(1);return
		var longest:=maxi(image.get_width(),image.get_height())
		if longest<256: image.resize(maxi(1,image.get_width()*256/longest),maxi(1,image.get_height()*256/longest),Image.INTERPOLATE_LANCZOS)
		if image.save_png(path.trim_suffix(".svg")+".png")!=OK:
			printerr("FAIL PNG ",path);quit(1);return
	print("PASS rasterized ",inputs.size()," assets at 4x / minimum 256 pixels")
	quit(0)
func scan(path: String, result: Array[String]) -> void:
	var dir:=DirAccess.open(path)
	for name: String in dir.get_directories():scan(path.path_join(name),result)
	for name: String in dir.get_files():
		if name.ends_with(".svg"):result.append(path.path_join(name))
