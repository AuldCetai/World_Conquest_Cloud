extends RefCounted

static var sheets: Dictionary = {}
static var tiles: Dictionary = {}

static func tile(sheet: String, slot: int, columns: int = 4, rows: int = 4) -> Texture2D:
	var key := "%s/%d" % [sheet,slot]
	if tiles.has(key): return tiles[key]
	if not sheets.has(sheet):
		var path := "res://assets/backgrounds/japan_"+sheet+".png"
		var texture: Texture2D
		if ResourceLoader.exists(path): texture = load(path) as Texture2D
		if texture == null and FileAccess.file_exists(path):
			var source := Image.load_from_file(ProjectSettings.globalize_path(path))
			if source != null: texture = ImageTexture.create_from_image(source)
		if texture == null: return null
		sheets[sheet] = texture
	var picture := AtlasTexture.new()
	picture.atlas = sheets[sheet]
	var cell := picture.atlas.get_size()/Vector2(columns,rows)
	var origin := Vector2(slot%columns,floori(float(slot)/columns))*cell
	picture.region = Rect2(origin.round(),cell.floor()).grow(-4)
	picture.filter_clip = true
	tiles[key] = picture
	return picture

static func portrait(person: Dictionary) -> Texture2D:
	if person.is_empty(): return null
	var age := int(person.get("age",30))
	var female: bool = person.get("sex","male")=="female"
	var roles: Array = person.get("roles",[])
	var slot := absi(str(person.get("id",person.get("name",""))).hash())%4
	if age<16:
		return tile("household",(4 if female else 0)+clampi(floori(age/4.0),0,3))
	if "general" in roles or "admiral" in roles: return tile("household",8+slot)
	if "advisor" in roles:
		return tile("household",14 if female else 12+[0,1,3][slot%3])
	var tier := 0 if age<26 else 1 if age<40 else 2 if age<56 else 3
	return tile("ladies" if female else "lords",tier*4+slot)

static func scene(slot: int) -> Texture2D:
	return tile("dynasties",clampi(slot,0,7),2,4)
