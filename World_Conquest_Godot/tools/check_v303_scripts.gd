extends SceneTree
func _initialize() -> void:
	var failed:=false
	for file: String in ["nation_picker","order_watch","revolts_panel","finance_menu","governing_art","main"]:
		var script=load("res://ui/"+file+".gd")
		if script==null or not script.can_instantiate():failed=true
	print("V303 script failures: ",failed);quit(1 if failed else 0)
