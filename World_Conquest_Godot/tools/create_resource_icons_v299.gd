extends SceneTree
## Extend the existing outlined icon family; rasterize assets once, offline.
func _initialize() -> void:
	var horse:="<path d='M18 53V36L9 31L15 17L29 10L32 3L39 13Q56 24 48 53Z' fill='#b98a53' stroke='#2a201b' stroke-width='3'/><path d='M31 13Q46 20 41 52' fill='none' stroke='#573b2c' stroke-width='7'/><circle cx='24' cy='23' r='2' fill='#111'/><path d='M14 30L23 34' stroke='#efe0b3' stroke-width='2'/>"
	var shapes:={
		"goods/coal":"<g stroke='#c6cbd0' stroke-width='2'><path d='M7 39L14 22L30 19L36 42L20 53Z' fill='#303a44'/><path d='M29 36L40 13L55 24L58 43L41 54Z' fill='#4a5560'/><path d='M23 52L31 34L43 39L48 55Z' fill='#202830'/></g>",
		"goods/horses":horse,
		"buildings/nitrary":"<path d='M8 53V26L32 10L56 26V53Z' fill='#71503b' stroke='#ead5a5' stroke-width='2'/><path d='M4 27L32 6L60 27' fill='none' stroke='#d0a259' stroke-width='5'/><path d='M13 48L23 29L32 43L42 25L54 49Z' fill='#e9e5c7' stroke='#a9b5b4' stroke-width='2'/><path d='M9 49H56V57H9Z' fill='#967047' stroke='#e5c583' stroke-width='2'/>",
		"buildings/pasture":"<path d='M4 51Q31 38 60 51V60H4Z' fill='#5c8545'/><g transform='translate(12 0) scale(.7)'>"+horse+"</g><path d='M7 42V59M31 44V60M56 42V59M5 47H59M5 54H59' stroke='#eed99d' stroke-width='3'/>"
	}
	for key:String in shapes:
		var svg:String="<svg xmlns='http://www.w3.org/2000/svg' width='64' height='64' viewBox='0 0 64 64'><rect x='2' y='2' width='60' height='60' rx='8' fill='#172c36' stroke='#d3b77b' stroke-width='2'/>"+shapes[key]+"</svg>"
		var image:=Image.new()
		if image.load_svg_from_string(svg,2.)!=OK:quit(1);return
		if image.save_png("res://Assets/ui/"+key+".png")!=OK:quit(1);return
	quit(0)
