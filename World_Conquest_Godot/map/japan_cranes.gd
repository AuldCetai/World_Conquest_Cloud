extends RefCounted
## Low passes over northern marshes, southern wintering grounds and rice flats.
## Entries use the same world coordinates and flight clock as passage.gd.
const FLIGHTS := [
	[Vector2(2440,395),.18,3.55,14.,3,84.,7.14,"crane"],
	[Vector2(2659,480),2.72,3.84,8.,4,78.,1.45,"crane"],
	[Vector2(2116,752),-.46,3.35,32.,2,80.,3.4,"crane"],
	[Vector2(2063,1101),.23,3.83,39.,3,98.,1.26,"crane"],
	[Vector2(1236,1589),2.90,3.51,13.,3,88.,3.1,"crane"],
	[Vector2(701,1579),-.11,3.57,26.,2,87.,6.7,"crane"],
	[Vector2(316,2018),.29,3.76,19.,4,71.,.14,"crane"],
	[Vector2(340,1923),2.81,3.60,55.,3,82.,3.47,"crane"]
]

# Broad white primaries, charcoal secondaries and two trailing legs.
const ART := """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="320" viewBox="-50 -100 100 200">
<defs><g id="wing">
 <path fill="#202c39" d="M10 3 Q21 19 14 49 Q21 80 13 95 L10 82 7 97 4 84 1 98 -3 83 -7 94 -9 79 -15 86 -15 73 -21 77 -20 65 -26 69 -23 56 -29 56 Q-27 21 -20 6Z"/>
 <path fill="#bcc5c4" d="M8 3Q19 11 14 50 Q20 73 13 94L10 78 7 96 4 79 1 96 -2 79 -7 92 -8 75 -14 84 -12 70 -19 74 -14 62 -22 66 -16 53 -10 42 -11 20Z"/>
 <path fill="#fffbed" d="M9 2Q19 18 13 49Q17 66 13 87L9 68 6 91 5 71 1 88 0 67 -6 83 -4 64 -11 75 -8 56 -17 64 -3 40 -7 22 -13 9Z"/>
 <path fill="#d0d5cf" d="M-7 12L4 25 4 58 2 44 -10 54 -4 39Z"/>
</g></defs>
<use href="#wing"/><use href="#wing" transform="scale(1 -1)"/>
<path stroke="#283339" stroke-width="2.2" d="M-48 -3L-10 -1M-48 3L-10 1"/>
<path fill="#1c2530" d="M-35-5 Q-11-17 8-7 L33-4Q42-5 41 2L38 4 15 5 Q-11 13-35 5Z"/>
<path fill="#fff9e6" d="M-29 0L-18-6 Q0-14 14-4 L31-2 28 1 12 4Q-4 12-29 0Z"/>
<path fill="#dbba7c" d="M38-2L50 0 38 2Z"/>
<ellipse cx="35" cy="0" rx="4" ry="3" fill="#ca3e24"/>
</svg>"""
static var _texture: ImageTexture

static func plumage() -> ImageTexture:
	if _texture == null:
		var art := Image.new()
		if art.load_svg_from_string(ART)!=OK: return null
		art.fix_alpha_edges()
		art.generate_mipmaps()
		_texture = ImageTexture.create_from_image(art)
	return _texture
