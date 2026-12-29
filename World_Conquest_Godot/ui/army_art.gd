extends RefCounted
const Native = preload("res://ui/native_campaign.gd")
static var catalog := {}
static var sheets := {}
static var tiles := {}
static func painting(year: int, region: String, culture: String = "") -> Texture2D:
	if catalog.is_empty(): catalog = Native.read_json("res://data/content/army_art.json")
	var era := "early" if year < 1480 else "middle" if year <= 1560 else "late"
	var northern: Dictionary=catalog.get("northern",{})
	if northern.get("regions",{}).has(region):
		return _tile(northern,str(northern.regions[region]),era,"north:")
	var style: String = str(catalog.get("regions", {}).get(region, ""))
	if style == "siberian": style = str(catalog.get("culture_overrides", {}).get(culture, style))
	return _tile(catalog,style,era,"")

static func _tile(book: Dictionary,style: String,era: String,prefix: String) -> Texture2D:
	var index: int = book.get("styles", []).find(style)
	if index < 0: return null
	var key := prefix + era + ":" + style
	if tiles.has(key): return tiles[key]
	var sheet_key:=prefix+era
	if not sheets.has(sheet_key):
		var path: String = str(book.get("sheets", {}).get(era, ""))
		if path.is_empty() or not ResourceLoader.exists(path): return null
		sheets[sheet_key] = load(path) as Texture2D
	var sheet: Texture2D = sheets[sheet_key]
	var columns := int(book.get("columns", 3))
	var rows := int(book.get("rows", 3))
	var x0 := floorf(sheet.get_width() * float(index % columns) / columns)
	var y0 := floorf(sheet.get_height() * float(floori(float(index) / columns)) / rows)
	var x1 := floorf(sheet.get_width() * float(index % columns + 1) / columns)
	var y1 := floorf(sheet.get_height() * float(floori(float(index) / columns) + 1) / rows)
	var tile := AtlasTexture.new()
	tile.atlas = sheet
	tile.region = Rect2(x0, y0, x1 - x0, y1 - y0).grow(-2)
	tile.filter_clip = true
	tiles[key] = tile
	return tile
