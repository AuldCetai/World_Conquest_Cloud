extends SceneTree
const Flags=preload("res://ui/flag_art.gd")
var checks:=0
var failures:=0
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",message)
func _initialize() -> void:run.call_deferred()
func run() -> void:
	DirAccess.make_dir_recursive_absolute("res://reports/command_v259")
	var index: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://assets/flags/vector/index.json"))
	var japan:=0
	for file: String in index.flags:
		var path:="res://assets/flags/countries/"+file
		var row: Dictionary=index.flags[file]
		check(FileAccess.get_sha256(path)==row.source_sha256,"Original identity/art unchanged: "+file)
		var texture:=Flags.texture(path)
		check(texture!=null and texture.get_meta("vector_master",false),"Load actual vector art: "+file)
		if texture!=null:check(texture.get_width()<=256 and texture.get_height()<=171,"Bounded flag upload: "+file)
		if row.japanese_mon:japan+=1
	check(japan==34,"All 34 raster Japanese mon have vector masters")
	check(Flags.cache.size()<=32,"Shared flag cache remains bounded")
	check(Flags.texture("res://assets/flags/countries/JASH.png")==Flags.texture("res://assets/flags/countries/JASH.png"),"Repeated draw reuses the same uploaded texture")
	var frame:=Control.new();frame.size=Vector2(1000,500);root.add_child(frame)
	for i in 4:
		var id: String=["JASH","JHOS","JUES","AUST"][i]
		for version in 2:
			var image:=TextureRect.new();frame.add_child(image);image.position=Vector2(20+i*245,30+version*230);image.size=Vector2(220,147)
			image.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;image.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			image.texture=load("res://assets/flags/countries/"+id+".png") if version==0 else Flags.texture("res://assets/flags/countries/"+id+".png")
			var label:=Label.new();frame.add_child(label);label.text=id+(" before" if version==0 else " after");label.position=image.position+Vector2(0,155)
	for i in 6:await process_frame
	if DisplayServer.get_name()!="headless":
		await RenderingServer.frame_post_draw;root.get_texture().get_image().save_png("res://reports/command_v259/flags_before_after.png")
	print("PASS %d flag checks; %d failures; %d cached textures" % [checks,failures,Flags.cache.size()]);quit(1 if failures else 0)
