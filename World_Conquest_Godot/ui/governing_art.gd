extends RefCounted
const PATH := "res://Assets/ui/army_actions/governing_emblems_v292.png"
static var sheet: Texture2D
static var tiles: Dictionary = {}
static func icon(kind: String) -> Texture2D:
	if kind not in ["imperial", "mandate"]:return null
	if tiles.has(kind):return tiles[kind]
	if sheet==null:sheet=load(PATH) as Texture2D
	if sheet==null:return null
	var tile:=AtlasTexture.new()
	var side:=float(sheet.get_height())
	tile.atlas=sheet
	tile.region=Rect2(0 if kind=="imperial" else side,0,side,side)
	tile.filter_clip=true
	tiles[kind]=tile
	return tile
