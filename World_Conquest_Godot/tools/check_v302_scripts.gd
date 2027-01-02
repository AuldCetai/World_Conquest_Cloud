extends SceneTree
func _initialize() -> void:
	var failed:=false
	for file: String in ["army_inspector","building_button","japan_road_builder","japan_diplomacy","peace_panel","ronin_origins","main"]:
		var script=load("res://ui/"+file+".gd")
		if script==null or not script.can_instantiate():failed=true
	print("V302 script load failures: ",failed)
	quit(1 if failed else 0)
