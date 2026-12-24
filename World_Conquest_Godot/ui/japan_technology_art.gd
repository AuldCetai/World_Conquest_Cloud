extends RefCounted
## Two lazily loaded sheets serve all 40 paintings and 80 related innovations.
## Period-neutral scenes span military, agriculture, industry, economy and administration.
const Style = preload("res://ui/economy_style.gd")
const COLUMNS := ["MIL","AGR","IND","ECO","ADM"]
const SHEETS := ["res://Assets/backgrounds/global_research_1_v281.png","res://Assets/backgrounds/global_research_2_v281.png"]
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
	# A period-neutral atlas fallback; no old Japanese woodcut scene.
	var atlas := _sheet(0)
	if atlas == null: return null
	var index: int = ["military", "agriculture", "industry", "economy", "administration"].find(category)
	index = maxi(0, index)
	var painting := AtlasTexture.new()
	painting.atlas = atlas
	painting.region = Rect2(index * atlas.get_width() / 5.0, 0, atlas.get_width() / 5.0, atlas.get_height() / 4.0).grow(-INSET)
	painting.filter_clip = true
	return painting
