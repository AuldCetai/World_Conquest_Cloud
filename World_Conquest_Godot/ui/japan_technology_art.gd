extends RefCounted
## Two lazily loaded sheets serve all 40 paintings and 80 related innovations.
## The original branch woodcuts also serve the army inspector and fallback art.
const Style = preload("res://ui/economy_style.gd")
const COLUMNS := ["MIL","AGR","IND","ECO","ADM"]
const SHEETS := ["res://assets/backgrounds/japan_research_1.png","res://assets/backgrounds/japan_research_2.png"]
const X_EDGES := [[0,308,615,922,1229,1536],[0,307,615,922,1229,1536]]
const INSET := 4
static var _sheets: Dictionary = {}
static var _paintings: Dictionary = {}

static func _sheet(index: int) -> Texture2D:
	if _sheets.has(index): return _sheets[index]
	var path: String = SHEETS[index]
	var texture: Texture2D
	if ResourceLoader.exists(path):
		texture = load(path) as Texture2D
	if texture == null and FileAccess.file_exists(path):
		# Direct source launches can precede the editor's import pass.
		var image := Image.load_from_file(ProjectSettings.globalize_path(path))
		if image != null and not image.is_empty(): texture = ImageTexture.create_from_image(image)
	_sheets[index] = texture
	return texture

static func research(entry: Dictionary) -> Texture2D:
	var key := str(entry.get("parent_technology_id","") if entry.get("type") == "innovation" else entry.get("id",""))
	if _paintings.has(key): return _paintings[key]
	var category := str(entry.get("category",""))
	var parts := key.split("_")
	if parts.size() != 3 or parts[0] != "JP" or parts[2].length() != 2 or not parts[2].is_valid_int():
		return scene(category)
	var col := COLUMNS.find(parts[1])
	# IDs run 01 through 08 in each branch. Tiers and unlock years repeat.
	var slot := int(parts[2]) - 1
	if col < 0 or slot < 0 or slot >= 8: return scene(category)
	var index := slot >> 2
	var atlas := _sheet(index)
	if atlas == null: return scene(category)
	var left := int(X_EDGES[index][col])
	var width := int(X_EDGES[index][col+1]) - left
	var cut := Rect2(left, (slot % 4) * 256, width, 256).grow(-INSET)
	var scale := atlas.get_size() / Vector2(1536,1024)
	var painting := AtlasTexture.new()
	painting.atlas = atlas
	painting.region = Rect2(cut.position * scale, cut.size * scale)
	painting.filter_clip = true
	_paintings[key] = painting
	return painting

static func symbol(key: String, px: int) -> Texture2D:
	if key not in ["wheat","anvil"]: return Style._icon_texture(key,px)
	var path := "M7 56L50 13M21 42Q5 40 14 25Q23 30 21 42M27 36Q39 33 42 43Q29 50 27 36M34 29Q20 23 28 11Q36 17 34 29M39 24Q52 20 55 30Q41 35 39 24M43 20Q42 8 57 5Q57 19 43 20Z"
	if key == "anvil": path = "M3 16H57V27L44 31L38 39L43 47H51V54H15V47H22L28 38L22 30Q8 29 3 16ZM25 10H59V14H25Z"
	return Style._svg_texture("jp-tech-"+key+str(px),'<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 64 64"><path fill="#f3c568" stroke="#dcaa55" stroke-width="2" d="%s"/></svg>'%[px,px,path])

static func scene(category: String) -> Texture2D:
	var key := "woodcut-" + category
	if Style._icons.has(key): return Style._icons[key]
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="544" height="452" viewBox="0 0 272 226"><rect width="272" height="226" fill="#e9dbb9"/><circle cx="92" cy="58" r="31" fill="#bb6651"/>'
	svg += '<g stroke="#66523e" stroke-width="1" fill="#b9ac8a"><path d="M-5 84L29 69 44 75 110 29 120 33 131 29 146 40 151 42 188 68 216 55 284 92V119H-5Z"/><path fill="#f4e9ce" d="M68 58L110 29 120 33 131 29 150 42 170 56 135 41 143 53 130 44 128 56 119 43 109 54 110 42 91 56 97 46Z"/></g>'
	var rng := RandomNumberGenerator.new()
	rng.seed = 1400
	for i in 55:
		var x := rng.randi_range(0,272)
		var y := rng.randi_range(5,85)
		svg += '<path stroke="#917c59" stroke-width=".6" opacity=".55" d="M%d %dh%d"/>'%[x,y,rng.randi_range(4,39)]
	svg += '<path fill="#948868" d="M0 94L30 77 65 93 86 83 126 95 183 74 203 86 272 55V154H0Z"/><path fill="#ddcda3" d="M0 104Q121 127 272 98V226H0Z"/><path fill="#655c44" d="M0 160Q80 136 120 121L153 103 240 102 272 95V139L175 124 146 128 128 148Z"/>'
	for i in 31:
		var x := rng.randi_range(0,270)
		var y := rng.randi_range(131,220)
		svg += '<path stroke="#846c4d" stroke-width=".7" d="M%d %dh%d"/>'%[x,y,rng.randi_range(3,41)]
	svg += '<g stroke="#403727" stroke-width="1.5"><path fill="#a89673" d="M140 112L147 86H210L224 111Z"/>'
	for i in 3:
		var y := 85-i*15
		var r := 35-i*7
		svg += '<g transform="translate(178 %d)"><rect x="%d" y="-12" width="%d" height="15" fill="#f8eaca"/><path fill="#51452f" d="M-%d -15 Q-16 -12 0 -26 Q15 -12 %d -15 L%d -10 H-%dZ"/>'%[y,-r+6,2*r-12,r,r,r-6,r-6]
		for j in range(10-r,r-7,7): svg += '<path d="M%d -9v10"/>'%j
		svg += '</g>'
	svg += '<path d="M178 30V20M14 215Q88 177 160 185T273 151" fill="none"/></g>'
	for i in 18:
		var x := rng.randi_range(191,278)
		var y := rng.randi_range(103,125)
		svg += '<path fill="#524b33" transform="translate(%d %d)" d="M-3 0L-1 -13H-8L-4 -23H-6L0 -37L7 -23H4L9 -13H1L3 0Z"/>'%[x,y]
	match category:
		"military":
			for i in range(8):
				svg += '<g transform="translate(%d %d) rotate(13)"><path stroke="#352f26" stroke-width="3" d="M0 0V94"/><path fill="#262b29" d="M0 -16L3 0H-3Z"/><path fill="#494639" stroke="#332e25" d="M-12 64L-18 83H18L12 64Z"/><path fill="#2f2c23" d="M-19 64Q0 41 19 64Z"/></g>'%[67+i*29,122+rng.randi_range(-12,10)]
			svg += '<g transform="translate(54 32) rotate(6)"><path stroke="#312b21" stroke-width="3" d="M0 0V188M-8 9H55"/><path fill="#ece0bc" stroke="#322c21" stroke-width="2" d="M5 10H49V116L23 111 5 114Z"/><circle cx="27" cy="47" r="16" stroke="#473c2b" stroke-width="2" fill="none"/><path d="M14 43H40V51H14Z" fill="#473c2b"/></g>'
		"agriculture":
			for i in 7: svg += '<path fill="none" stroke="#76613e" stroke-width="2" d="M0 %dQ110 %d 285 %d"/>'%[136+i*13,130+i*19,121+i*10]
			for i in range(26,220,9): svg += '<path transform="translate(%d 200)" stroke="#473c28" stroke-width="2" d="M-8 -23L0 0V-29M0 0L8 -14"/>'%i
		"economy":
			svg += '<path fill="#534534" d="M24 147H177L151 174H66Z"/><path stroke="#443921" stroke-width="4" d="M87 52V146"/><path fill="#f6e8cb" stroke="#5d4834" d="M93 60Q140 67 142 134L93 127ZM79 79Q46 83 41 132L79 128Z"/><circle cx="111" cy="102" r="10" fill="#9d503c"/>'
		_:
			svg += '<g stroke="#382d21" stroke-width="3"><path fill="#efe1bf" d="M23 126H141V194H23Z"/><path fill="#64523e" d="M4 136L41 95H108L159 136Z"/><path fill="#473826" d="M61 194V146H95V194ZM37 153H49V169H37ZM110 153H125V169H110Z"/><path d="M30 135V193M135 135V193M17 186H147"/></g>'
			if category == "industry": svg += '<path d="M45 98L45 68H61L61 98Z" fill="#5c4d32"/><path stroke="#78694b" stroke-width="9" fill="none" opacity=".65" d="M52 65Q71 57 49 49T23 27"/>'
			else: svg += '<path stroke="#8c402d" stroke-width="6" fill="none" d="M108 127Q173 135 226 127M132 202V130M207 202V130M117 147H222"/>'
	return Style._svg_texture(key,svg+'<rect x="3" y="3" width="266" height="220" stroke="#594d38" stroke-width="2" fill="none"/></svg>')
