extends RefCounted
static var tiles: Dictionary={}
static func icon(kind: String) -> Texture2D:
	if kind not in ["imperial","mandate"]:return null
	if not tiles.has(kind):tiles[kind]=load("res://Assets/ui/governing/"+("imperial_court" if kind=="imperial" else "mandate_heaven")+".png") as Texture2D
	return tiles[kind]
