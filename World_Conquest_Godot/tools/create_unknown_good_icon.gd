extends SceneTree
## Extend the existing simple outlined goods icon family; no AI bitmap generation.
func _initialize() -> void:
	var image:=Image.new()
	var svg:="<svg xmlns='http://www.w3.org/2000/svg' width='64' height='64' viewBox='0 0 64 64'><rect x='3' y='3' width='58' height='58' rx='11' fill='#172c36' stroke='#e8dfca' stroke-width='2'/><path d='M21 21 Q21 11 32 11 Q44 11 44 22 Q44 29 35 33 Q31 35 31 41' fill='none' stroke='#f4ead1' stroke-width='5' stroke-linecap='round'/><circle cx='31' cy='51' r='3' fill='#f4ead1'/></svg>"
	if image.load_svg_from_string(svg,2.0)!=OK:quit(1);return
	quit(0 if image.save_png("res://Assets/ui/goods/unknown.png")==OK else 1)
